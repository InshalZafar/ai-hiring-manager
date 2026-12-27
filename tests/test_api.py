"""The HTTP API: upload, retry, restart, delete, candidate details, questions."""
import io
import zipfile

import pytest

from conftest import analyzed
from app.database import Application, Candidate, Job
from app.main import app
from app.routers import jobs as jobs_router
from app.services import storage
from fastapi.testclient import TestClient
from multi_agent import agents as A

RESUME = "Hina Khan\nPython developer with five years of FastAPI experience in Lahore."


@pytest.fixture
def screening(monkeypatch):
    """Replace the LLM pipeline: screening(fn) sets what analyze_resume does."""
    def install(fn):
        monkeypatch.setattr(jobs_router, "analyze_resume", lambda text, *_a, **_k: fn(text))
    install(lambda text: analyzed())
    return install


def fail(_text):
    raise RuntimeError("ollama is down")


def new_job(client):
    return client.post("/jobs", json={"title": "Engineer", "description": "Python"}).json()["id"]


def upload(client, job_id, *files):
    files = files or (("cv.txt", RESUME),)
    res = client.post(f"/jobs/{job_id}/resumes", files=[("files", f) for f in files])
    assert res.status_code == 200
    return res.json()["queued"]


def status(client, job_id):
    return client.get(f"/jobs/{job_id}/status").json()


def test_upload_screens_and_uses_the_real_name(client, screening):
    job = new_job(client)
    upload(client, job, ("resume (1).txt", RESUME))
    assert status(client, job)["processed"] == 1
    assert client.get(f"/jobs/{job}/candidates").json()[0]["candidate_name"] == "Hina Khan"


def test_file_name_is_kept_when_the_extracted_name_is_invented(client, screening):
    screening(lambda text: analyzed(name="John Doe"))
    job = new_job(client)
    upload(client, job, ("my_cv.txt", RESUME))
    assert client.get(f"/jobs/{job}/candidates").json()[0]["candidate_name"] == "my cv"


def test_zip_upload_skips_junk_and_keeps_same_named_files(client, screening):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as z:
        for name in ("a/cv.txt", "b/cv.txt", "__MACOSX/cv.txt", ".hidden.txt", "photo.png"):
            z.writestr(name, RESUME)
    job = new_job(client)
    assert len(upload(client, job, ("all.zip", buffer.getvalue()))) == 2


def test_unreadable_resume_fails_with_a_reason_instead_of_a_score(client, screening):
    job = new_job(client)
    upload(client, job, ("empty.txt", "   "))
    candidate = status(client, job)["candidates"][0]
    assert candidate["processing_status"] == "failed"
    assert candidate["error"].startswith("Couldn't read any text")
    assert client.get(f"/jobs/{job}/candidates").json() == []


def test_retry_screens_only_failed_candidates(client, screening, db):
    job = new_job(client)
    upload(client, job)
    screening(fail)
    upload(client, job, ("a.txt", RESUME), ("b.txt", RESUME))
    assert status(client, job)["failed"] == 2
    screening(lambda text: analyzed())
    assert client.post(f"/jobs/{job}/retry").json()["count"] == 2
    assert status(client, job)["processed"] == 3
    assert client.post(f"/jobs/{job}/retry").json()["count"] == 0
    assert db.query(Application).count() == 3
    assert client.post("/jobs/999/retry").status_code == 404


def test_restart_marks_unfinished_candidates_as_failed(db):
    db.add(Job(id=1, title="t", description="d"))
    for state in ("queued", "processing", "done"):
        db.add(Candidate(job_id=1, name=state, file_path="gone.txt", processing_status=state))
    db.commit()
    with TestClient(app) as client:  # entering the context runs the startup code
        result = status(client, 1)
        assert (result["done"], result["failed"], result["processed"]) == (True, 2, 1)
        client.post("/jobs/1/retry")
        assert "Upload it again" in status(client, 1)["candidates"][0]["error"]


def test_delete_removes_everything_of_that_job_only(client, screening, uploads, db):
    job, other = new_job(client), new_job(client)
    upload(client, job, ("a.txt", RESUME), ("b.txt", RESUME))
    upload(client, other)
    assert len(uploads()) == 3
    client.delete(f"/jobs/{job}")
    assert len(uploads()) == 1
    assert [db.query(m).count() for m in (Job, Candidate, Application)] == [1, 1, 1]
    assert client.get(f"/jobs/{other}/candidates").json()


def test_delete_during_screening_cannot_affect_a_new_candidate(client, screening, uploads, db):
    """SQLite gives the new candidate the deleted one's id."""
    job, new_ids = new_job(client), []

    def delete_and_replace(_text):
        client.delete(f"/jobs/{job}")
        screening(lambda text: analyzed(reason="new"))
        new_ids.extend(upload(client, new_job(client)))
        return analyzed(reason="old")

    screening(delete_and_replace)
    old_ids = upload(client, job, ("old1.txt", RESUME), ("old2.txt", RESUME))
    assert new_ids[0] in old_ids  # the id really was reused
    assert [a.analysis_result["review"]["reason"] for a in db.query(Application)] == ["new"]
    assert len(uploads()) == 1


def test_files_outside_the_uploads_folder_are_never_deleted(tmp_path):
    outside = tmp_path / "important.txt"
    outside.write_text("keep")
    with pytest.raises(ValueError):
        storage.delete_file(str(outside))
    assert outside.exists()


def test_candidate_details(client, screening):
    job = new_job(client)
    cid = upload(client, job)[0]
    detail = client.get(f"/candidates/{cid}").json()
    assert (detail["strengths"], detail["gaps"]) == (["Knows Python"], ["No Docker"])
    assert detail["matched_skills"][0]["preferred"] is False
    assert detail["missing_skills"][0]["preferred"] is True
    assert detail["review_warning"] is None
    assert client.get("/candidates/999").status_code == 404


def test_reviewer_warning_is_exposed(client, screening):
    screening(lambda text: analyzed(passed=False, reason="does not add up"))
    job = new_job(client)
    cid = upload(client, job)[0]
    assert client.get(f"/jobs/{job}/candidates").json()[0]["needs_review"] is True
    assert client.get(f"/candidates/{cid}").json()["review_warning"] == "does not add up"


def test_status_update_accepts_only_known_statuses(client, screening):
    cid = upload(client, new_job(client))[0]
    assert client.patch(f"/candidates/{cid}/status", json={"status": "Shortlisted"}).status_code == 200
    assert client.patch(f"/candidates/{cid}/status", json={"status": "Nope"}).status_code == 400
    assert client.get("/dashboard").json()["total_shortlisted"] == 1


def test_questions_are_generated_once_and_saved(client, screening, monkeypatch):
    calls = []
    question = A.InterviewQuestion(question="Why?", difficulty="easy", category="gap",
                                   expected_concepts=[], red_flags=[])
    monkeypatch.setattr(A, "interviewer_questions_agent",
                        lambda *_a: (calls.append(1), A.QuestionSet(questions=[question]))[1])
    url = f"/candidates/{upload(client, new_job(client))[0]}/questions"
    assert client.get(url).json()["status"] == "none"
    assert client.post(url).json()["status"] == "generating"
    saved = client.get(url).json()
    assert saved["status"] == "done" and saved["interviewer_questions"][0]["question"] == "Why?"
    assert client.post(url).json()["status"] == "done"
    assert len(calls) == 1


def test_failed_question_generation_can_be_retried(client, screening, monkeypatch):
    monkeypatch.setattr(A, "interviewer_questions_agent", lambda *_a: fail(""))
    url = f"/candidates/{upload(client, new_job(client))[0]}/questions"
    client.post(url)
    assert "ollama is down" in client.get(url).json()["error"]
    assert client.post(url).json()["status"] == "generating"
