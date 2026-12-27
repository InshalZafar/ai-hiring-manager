"""Shared test setup. Tests never call an LLM and never touch the real
database, uploads folder, or Supabase project."""
import os
import shutil
import tempfile

import pytest

# Must be set before the app is imported. load_dotenv() doesn't override
# variables that already exist, so these win over backend/.env.
_tmp = tempfile.mkdtemp(prefix="hire_loop_tests_")
os.environ.update({
    "SUPABASE_DB_URL": "", "SUPABASE_URL": "", "SUPABASE_SERVICE_KEY": "",
    "DATABASE_URL": "sqlite:///" + os.path.join(_tmp, "test.db").replace("\\", "/"),
    "LLM_PROVIDER": "ollama", "OLLAMA_NUM_CTX": "8192", "TEST_MODE": "0",
    "LANGSMITH_TRACING": "false",
})

from fastapi.testclient import TestClient  # noqa: E402

from app import database  # noqa: E402
from app.main import app  # noqa: E402
from app.services import analysis, interview_generator, storage  # noqa: E402
from multi_agent import agents  # noqa: E402

SCORES = {"overall": 5, "percent": 50, "recommendation": "Moderate Match", "skills": 5,
          "experience": 5, "projects": 5, "responsibilities": 5, "education": 5}


def pytest_unconfigure():
    database.engine.dispose()
    shutil.rmtree(_tmp, ignore_errors=True)


class _NoLLM:
    def with_structured_output(self, _schema):
        raise AssertionError("A test tried to call a real LLM")


@pytest.fixture(autouse=True)
def isolated(monkeypatch, tmp_path):
    assert database.engine.url.database.startswith(_tmp.replace("\\", "/"))
    database.Base.metadata.drop_all(database.engine)
    database.Base.metadata.create_all(database.engine)
    monkeypatch.setattr(storage, "LOCAL_UPLOAD_DIR", str(tmp_path / "uploads"))
    monkeypatch.setattr(agents, "llm_extract", _NoLLM())
    monkeypatch.setattr(agents, "llm_review", _NoLLM())
    monkeypatch.setattr(analysis, "check_ollama_reachable", lambda: None)
    monkeypatch.setattr(interview_generator, "check_ollama_reachable", lambda: None)
    analysis._jd_cache.clear()
    interview_generator._running.clear()
    interview_generator._errors.clear()


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture
def uploads(tmp_path):
    """Names of the resume files currently stored."""
    folder = tmp_path / "uploads"
    return lambda: sorted(os.listdir(folder)) if folder.exists() else []


@pytest.fixture
def db():
    with database.SessionLocal() as session:
        yield session


def skill(name, status="strong"):
    return agents.SkillItem(skill=name, status=status, evidence=f"evidence for {name}")


def analysis_result(name="Hina Khan", passed=True, reason="ok"):
    return {
        "profile": {"name": name, "education": [], "skills": [], "experience": [], "projects": []},
        "jd": {"required_skills": ["Python"], "preferred_skills": ["Docker"]},
        "skills": {"items": [skill("Python").model_dump(), skill("Docker", "missing").model_dump()]},
        "evidence": {"experience_score": 5, "project_score": 5, "responsibility_score": 5,
                     "strengths": ["Knows Python"], "gaps": ["No Docker"], "evidence": ""},
        "review": {"passed": passed, "reason": reason},
    }


def analyzed(**kwargs):
    """What analyze_resume() returns."""
    return {"overall_score": 5, "score_breakdown": SCORES, "result": analysis_result(**kwargs)}
