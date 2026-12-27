"""Skills agent, LangGraph wiring and the CLI, with the LLM replaced by stubs."""
import os
import subprocess
import sys

import pytest
from langchain_core.runnables import RunnableLambda

from conftest import skill
from app.services import analysis
from multi_agent import agents as A
from multi_agent.graph import build_graph

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROFILE = A.CandidateProfile(name="Hina Khan", education=[], skills=[], experience=[], projects=[])


def jd(required, preferred=()):
    return A.JDRequirements(required_skills=list(required), preferred_skills=list(preferred),
                            responsibilities=[], experience_years="", education="")


@pytest.fixture
def skills_llm(monkeypatch):
    """Make the LLM return the given skill lists, one per call; records calls."""
    calls = []

    def install(*responses):
        remaining = iter(responses)

        class LLM:
            def with_structured_output(self, _schema):
                def answer(prompt):
                    calls.append(prompt)
                    return A.SkillsResult(items=next(remaining))
                return RunnableLambda(answer)

        monkeypatch.setattr(A, "llm_extract", LLM())
        return calls

    return install


def test_every_jd_skill_is_counted_exactly_once(skills_llm):
    calls = skills_llm(
        [skill("python"), skill("Python", "missing"), skill("Excel")],  # duplicate + not in JD; two omitted
        [skill("Lang Graph", "partial")],                               # asked again: reworded name
        [],                                                             # asked again: no answer
    )
    items = A.skills_agent(jd(["Python", "LangGraph", "RAG"], ["Python"]), PROFILE).items
    assert [(i.skill, i.status) for i in items] == [
        ("Python", "strong"), ("LangGraph", "partial"), ("RAG", "missing")]
    assert len(calls) == 3


def test_jd_without_skills_needs_no_llm_call(skills_llm):
    calls = skills_llm()
    assert A.skills_agent(jd([]), PROFILE).items == []
    assert calls == []


@pytest.fixture
def stub_agents(monkeypatch):
    """Stub every agent; returns the names of the agents that ran."""
    ran = []
    evidence = A.EvidenceResult(experience_score=5, project_score=5, responsibility_score=5,
                                strengths=[], gaps=[], evidence="")
    results = {
        "jd_analyzer": jd(["Python"], ["Docker"]),
        "resume_analyzer": PROFILE,
        "skills_agent": A.SkillsResult(items=[skill("Python"), skill("Docker", "missing")]),
        "evidence_agent": evidence,
        "education_agent": A.EducationResult(score=5, evidence=""),
        "reviewer_agent": A.ReviewResult(passed=False, reason="does not add up"),
        "candidate_prep_agent": A.CandidatePrep(high_priority=[], medium_priority=[], topics_to_revise=[]),
        "candidate_questions_agent": A.QuestionSet(questions=[]),
        "interviewer_questions_agent": A.QuestionSet(questions=[]),
    }
    for name, result in results.items():
        monkeypatch.setattr(A, name, lambda *_a, _n=name, _r=result: (ran.append(_n), _r)[1])
    return ran


def test_screening_graph_stops_after_one_review(stub_agents):
    state = build_graph(include_questions=False).invoke({"resume_text": "r", "job_description": "d"})
    assert state["scores"]["skills"] == 6.67  # the graph applies the preferred-skill weight
    assert state["review"].passed is False
    assert stub_agents.count("reviewer_agent") == 1
    assert "interviewer_questions" not in state


def test_full_graph_also_creates_questions(stub_agents):
    state = build_graph().invoke({"resume_text": "r"})
    assert {"candidate_prep", "candidate_questions", "interviewer_questions"} <= state.keys()


def test_jd_is_analyzed_once_per_job_description(stub_agents):
    for description in ("X", "X", "Y"):
        analysis.analyze_resume("resume", description)
    assert stub_agents.count("jd_analyzer") == 2
    assert stub_agents.count("resume_analyzer") == 3


@pytest.mark.parametrize("args,cwd", [(["main.py"], "multi_agent"), (["-m", "multi_agent.main"], ".")])
def test_cli_starts(args, cwd):
    run = subprocess.run([sys.executable, *args], cwd=os.path.join(ROOT, cwd), input="5\n", text=True,
                         capture_output=True, encoding="utf-8", timeout=60,
                         env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    assert run.returncode == 0, run.stderr
    assert "Paste Resume Text" in run.stdout
