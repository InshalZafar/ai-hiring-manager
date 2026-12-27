 


"""LangGraph workflow: state, nodes, parallel branches, PASS/FAIL routing."""
from typing import TypedDict
from langgraph.graph import StateGraph, END
from . import agents as A
from . import utils as U


class ATSState(TypedDict, total=False):
    resume_text: str
    job_description: str   # raw JD text for this job (dynamic, per-job)
    jd: A.JDRequirements
    profile: A.CandidateProfile
    skills: A.SkillsResult
    evidence: A.EvidenceResult
    education: A.EducationResult
    scores: dict
    gaps: dict
    review: A.ReviewResult
    retry_count: int
    candidate_prep: A.CandidatePrep
    candidate_questions: A.QuestionSet
    interviewer_questions: A.QuestionSet


# ---------- Nodes ----------
def n_jd_analyzer(s: ATSState) -> ATSState:
    # Use the JD passed in for this job/run; fall back to the CLI's demo JD
    # only when nothing was supplied (keeps main.py's plain CLI working as-is).
    jd_text = s.get("job_description") or U.JOB_DESCRIPTION
    return {"jd": A.jd_analyzer(jd_text)}

def n_resume_analyzer(s: ATSState) -> ATSState:
    return {"profile": A.resume_analyzer(s["resume_text"])}

def n_skills(s: ATSState) -> ATSState:
    return {"skills": A.skills_agent(s["jd"], s["profile"])}

def n_evidence(s: ATSState) -> ATSState:
    return {"evidence": A.evidence_agent(s["jd"], s["profile"])}

def n_education(s: ATSState) -> ATSState:
    return {"education": A.education_agent(s["jd"], s["profile"])}

def n_score(s: ATSState) -> ATSState:
    skills_score = U.skills_subscore(s["skills"].items)
    scores = U.final_score(skills_score, s["evidence"].experience_score, s["evidence"].project_score,
                            s["evidence"].responsibility_score, s["education"].score)
    scores["skills"] = skills_score
    scores["experience"] = s["evidence"].experience_score
    scores["projects"] = s["evidence"].project_score
    scores["responsibilities"] = s["evidence"].responsibility_score
    scores["education"] = s["education"].score
    return {"scores": scores, "gaps": U.gap_analysis(s["skills"].items)}

def n_reviewer(s: ATSState) -> ATSState:
    review = A.reviewer_agent(s["skills"], s["evidence"], s["scores"]["overall"])
    return {"review": review, "retry_count": s.get("retry_count", 0) + 1}

def n_candidate_branch(s: ATSState) -> ATSState:
    return {"candidate_prep": A.candidate_prep_agent(s["jd"], s["skills"], s["evidence"]),
            "candidate_questions": A.candidate_questions_agent(s["profile"], s["skills"])}

def n_interviewer_branch(s: ATSState) -> ATSState:
    return {"interviewer_questions": A.interviewer_questions_agent(s["profile"], s["evidence"], s["skills"])}


def route_after_review(s: ATSState) -> list[str]:
    if s["review"].passed or s.get("retry_count", 0) >= 2:
        return ["candidate_branch", "interviewer_branch"]  # run both interview branches in parallel
    return ["score"]  # retry scoring (bounded by retry_count check above)


# ---------- Build graph ----------
def build_graph(include_questions: bool = True):
    """include_questions=False stops after the reviewer: screening and scoring
    only, without the slow prep/question branches (the web backend generates
    interview questions on demand instead)."""
    g = StateGraph(ATSState)
    g.add_node("jd_analyzer", n_jd_analyzer)
    g.add_node("resume_analyzer", n_resume_analyzer)
    g.add_node("skills", n_skills)
    g.add_node("evidence", n_evidence)
    g.add_node("education", n_education)
    g.add_node("score", n_score)
    g.add_node("reviewer", n_reviewer)
    if include_questions:
        g.add_node("candidate_branch", n_candidate_branch)
        g.add_node("interviewer_branch", n_interviewer_branch)
        g.add_edge("candidate_branch", END)
        g.add_edge("interviewer_branch", END)

    g.set_entry_point("jd_analyzer")
    g.add_edge("jd_analyzer", "resume_analyzer")
    # parallel fan-out
    g.add_edge("resume_analyzer", "skills")
    g.add_edge("resume_analyzer", "evidence")
    g.add_edge("resume_analyzer", "education")
    # fan-in
    g.add_edge("skills", "score")
    g.add_edge("evidence", "score")
    g.add_edge("education", "score")
    g.add_edge("score", "reviewer")

    def route(s: ATSState) -> list[str]:
        targets = route_after_review(s)
        return targets if include_questions or targets == ["score"] else [END]

    g.add_conditional_edges("reviewer", route)
    return g.compile()