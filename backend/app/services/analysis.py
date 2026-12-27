import os
import time
import urllib.request
from typing import Dict, Any

from pydantic import BaseModel
from multi_agent.graph import build_graph
from multi_agent.agents import JDRequirements
from ..logging_setup import logger

# Build the LangGraph application once (reuse across calls/requests)
_app = build_graph(include_questions=False)

# JD text -> extracted requirements. Saves one LLM call per resume and means
# every candidate of a job is judged against the same skill list.
_jd_cache: Dict[str, JDRequirements] = {}

OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")


def check_ollama_reachable() -> None:
    """Fail fast with a clear message instead of hanging/timing out deep
    inside a LangChain call if Ollama isn't running. Only relevant when
    LLM_PROVIDER=ollama — OpenRouter runs are checked separately since a
    network host-unreachable check isn't meaningful there."""
    if os.getenv("LLM_PROVIDER", "ollama").lower() != "ollama":
        return
    try:
        urllib.request.urlopen(f"{OLLAMA_HOST}/api/tags", timeout=3)
    except Exception as e:
        raise ConnectionError(
            f"Can't reach Ollama at {OLLAMA_HOST}. Is `ollama serve` running, "
            f"and are the models pulled (qwen2.5:7b, qwen3:8b)? ({type(e).__name__}: {e})"
        )


def _to_jsonable(v):
    if isinstance(v, BaseModel):
        return v.model_dump()
    if isinstance(v, dict):
        return {k: _to_jsonable(x) for k, x in v.items()}
    if isinstance(v, list):
        return [_to_jsonable(x) for x in v]
    return v


def analyze_resume(resume_text: str, job_description: str, label: str = "") -> Dict[str, Any]:
    """Run the full LangGraph ATS workflow ONCE for this resume against this
    job's real description, logging each node to the console as it runs so
    a long batch is visible instead of silent.
    """
    tag = f"[{label}] " if label else ""

    if os.getenv("TEST_MODE", "0") == "1":
        logger.info(f"{tag}TEST_MODE=1 — skipping LLM calls, returning dummy scores")
        dummy_scores = {
            "overall": 8.5, "percent": 85.0, "recommendation": "Strong Match",
            "skills": 9.0, "experience": 8.0, "projects": 7.5,
            "responsibilities": 8.5, "education": 9.0,
        }
        return {
            "overall_score": dummy_scores["overall"],
            "score_breakdown": dummy_scores,
            "result": {"dummy": True},
        }

    check_ollama_reachable()

    state = {"resume_text": resume_text, "job_description": job_description}
    if job_description in _jd_cache:
        state["jd"] = _jd_cache[job_description]
    logger.info(f"{tag}starting pipeline ({len(resume_text)} chars of resume text)")
    last_t = time.time()
    for step in _app.stream(state, stream_mode="updates"):
        for node_name, node_output in step.items():
            now = time.time()
            state.update(node_output)
            logger.info(f"{tag}✓ node '{node_name}' finished ({now - last_t:.1f}s)")
            last_t = now

    _jd_cache[job_description] = state["jd"]
    scores = state.get("scores", {})
    logger.info(f"{tag}pipeline complete — overall {scores.get('overall')}/10 ({scores.get('recommendation')})")

    score_breakdown = {
        "overall": scores.get("overall", 0),
        "percent": scores.get("percent", 0),
        "recommendation": scores.get("recommendation", ""),
        "skills": scores.get("skills", 0),
        "experience": scores.get("experience", 0),
        "projects": scores.get("projects", 0),
        "responsibilities": scores.get("responsibilities", 0),
        "education": scores.get("education", 0),
    }
    return {
        "overall_score": scores.get("overall", 0),
        "score_breakdown": score_breakdown,
        "result": _to_jsonable(state),
    }
