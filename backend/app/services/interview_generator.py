"""Interview question retrieval. Screening already runs both question-
generation branches of the LangGraph pipeline (candidate_branch,
interviewer_branch), so for the normal case this just reads the cached
result off the Application row instead of re-running any LLM calls.

Falls back to a live regeneration only if an older cached row predates this
(e.g. was produced by a previous 3-string-list version) and is missing the
data.
"""
from typing import Dict, Any, List

from multi_agent import agents as A


def questions_from_cached_result(analysis_result: dict) -> Dict[str, List[dict]]:
    interviewer_qs = analysis_result.get("interviewer_questions", {}).get("questions", [])
    candidate_qs = analysis_result.get("candidate_questions", {}).get("questions", [])
    return {"interviewer_questions": interviewer_qs, "candidate_questions": candidate_qs}


def regenerate_from_cached_result(analysis_result: dict) -> Dict[str, List[dict]]:
    """Rebuild Pydantic objects from a cached (but incomplete) state dict and
    call the question agents directly — used only as a fallback."""
    profile = A.CandidateProfile.model_validate(analysis_result["profile"])
    skills = A.SkillsResult.model_validate(analysis_result["skills"])
    evidence = A.EvidenceResult.model_validate(analysis_result["evidence"])

    interviewer_qs = A.interviewer_questions_agent(profile, evidence, skills)
    candidate_qs = A.candidate_questions_agent(profile, skills)
    return {
        "interviewer_questions": [q.model_dump() for q in interviewer_qs.questions],
        "candidate_questions": [q.model_dump() for q in candidate_qs.questions],
    }


def get_interview_questions(analysis_result: dict) -> Dict[str, List[dict]]:
    cached = questions_from_cached_result(analysis_result)
    if cached["interviewer_questions"] or cached["candidate_questions"]:
        return cached
    try:
        return regenerate_from_cached_result(analysis_result)
    except Exception:
        return {"interviewer_questions": [], "candidate_questions": []}
