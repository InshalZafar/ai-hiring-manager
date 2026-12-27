"""Interview questions, generated on demand.

Generation takes minutes on a local model, so it is not part of screening and
does not run inside the HTTP request either: the endpoint starts it in the
background and the frontend polls. Finished questions are saved in the
Application's analysis_result, so each candidate is only generated once.
"""
import os
import threading
from typing import Dict, List, Optional

from multi_agent import agents as A
from ..database import SessionLocal, Application
from ..logging_setup import logger
from .analysis import check_ollama_reachable

# In-memory on purpose: after a server restart nothing is running any more, so
# an interrupted candidate simply becomes available to generate again.
_lock = threading.Lock()
_running: set = set()
_errors: Dict[int, str] = {}


def cached_questions(analysis_result: Optional[dict]) -> Dict[str, List[dict]]:
    result = analysis_result or {}
    return {
        "interviewer_questions": result.get("interviewer_questions", {}).get("questions", []),
        # Only present on rows screened before questions moved out of screening.
        "candidate_questions": result.get("candidate_questions", {}).get("questions", []),
    }


def question_state(candidate_id: int, analysis_result: Optional[dict]) -> dict:
    """status is one of: done | generating | failed | none"""
    questions = cached_questions(analysis_result)
    with _lock:
        running, error = candidate_id in _running, _errors.get(candidate_id)
    if questions["interviewer_questions"]:
        status = "done"
    elif running:
        status = "generating"
    else:
        status = "failed" if error else "none"
    return {"status": status, "error": error if status == "failed" else None, **questions}


def try_start(candidate_id: int) -> bool:
    """Claim this candidate; False if generation is already running."""
    with _lock:
        if candidate_id in _running:
            return False
        _running.add(candidate_id)
        _errors.pop(candidate_id, None)
        return True


def _generate(analysis_result: dict) -> List[dict]:
    if os.getenv("TEST_MODE", "0") == "1":
        return [{"question": "Dummy question (TEST_MODE)", "difficulty": "easy", "category": "technical",
                 "expected_concepts": [], "red_flags": []}]
    check_ollama_reachable()
    result = A.interviewer_questions_agent(
        A.CandidateProfile.model_validate(analysis_result["profile"]),
        A.EvidenceResult.model_validate(analysis_result["evidence"]),
        A.SkillsResult.model_validate(analysis_result["skills"]),
    )
    return [q.model_dump() for q in result.questions]


def generate_and_save(candidate_id: int) -> None:
    """Background task. Call only after try_start() returned True."""
    error = None
    try:
        with SessionLocal() as db:
            row = db.query(Application).filter(Application.candidate_id == candidate_id).first()
            analysis_result = dict(row.analysis_result or {}) if row else None
            created_at = row.created_at if row else None
        if analysis_result is None:
            return
        logger.info(f"[candidate {candidate_id}] generating interview questions")
        questions = _generate(analysis_result)
        if not questions:
            raise ValueError("The model returned no questions")
        with SessionLocal() as db:
            row = db.query(Application).filter(Application.candidate_id == candidate_id).first()
            # May have been deleted meanwhile, and SQLite reuses ids
            if row and row.created_at == created_at:
                # Reassign: SQLAlchemy doesn't notice in-place JSON changes
                row.analysis_result = {**(row.analysis_result or {}), "interviewer_questions": {"questions": questions}}
                db.commit()
        logger.info(f"[candidate {candidate_id}] saved {len(questions)} interview question(s)")
    except Exception as e:
        error = f"{type(e).__name__}: {e}"
        logger.error(f"[candidate {candidate_id}] question generation FAILED: {error}")
    finally:
        with _lock:
            _running.discard(candidate_id)
            if error:
                _errors[candidate_id] = error
