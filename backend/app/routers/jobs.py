import os
import shutil
import tempfile
from typing import List, Optional, Tuple

from fastapi import APIRouter, HTTPException, Depends, UploadFile, File, BackgroundTasks
from sqlalchemy.orm import Session

from ..database import (
    SessionLocal, Job, Candidate, Application, init_db,
    CandidateStatus, ProcessingStatus,
)
from ..models import (
    JobCreate, JobRead, JobWithStats, CandidateSummary, ApplicationRead,
    CandidateDetail, SkillEvidence, InterviewQuestionSet,
    BatchStatus, CandidateProgress, DashboardStats, StatusUpdate,
)
from multi_agent import utils as U
from ..services import storage
from ..services.resume_processing import extract_text_from_file, unpack_zip
from ..services.analysis import analyze_resume
from ..services import interview_generator
from ..logging_setup import logger

router = APIRouter()
init_db()

VALID_STATUSES = [s.value for s in CandidateStatus]


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ---------------------------------------------------------------- jobs CRUD
@router.post("/jobs", response_model=JobRead)
def create_job(job: JobCreate, db: Session = Depends(get_db)):
    db_job = Job(title=job.title, description=job.description)
    db.add(db_job)
    db.commit()
    db.refresh(db_job)
    return db_job


@router.get("/jobs", response_model=List[JobWithStats])
def list_jobs(db: Session = Depends(get_db)):
    jobs = db.query(Job).order_by(Job.created_at.desc()).all()
    return [_job_with_stats(db, job) for job in jobs]


@router.get("/jobs/{job_id}", response_model=JobWithStats)
def get_job(job_id: int, db: Session = Depends(get_db)):
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return _job_with_stats(db, job)


@router.delete("/jobs/{job_id}")
def delete_job(job_id: int, db: Session = Depends(get_db)):
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    file_refs = [c.file_path for c in job.candidates]
    db.delete(job)  # cascades to candidates + applications (scores, questions)
    db.commit()
    for ref in file_refs:
        try:
            storage.delete_file(ref)
        except Exception as e:  # the job is gone either way; don't fail the request
            logger.warning(f"[job {job_id}] could not delete resume file {ref}: {type(e).__name__}: {e}")
    return {"deleted": job_id}


def _job_with_stats(db: Session, job: Job) -> JobWithStats:
    candidates = db.query(Candidate).filter(Candidate.job_id == job.id).all()
    apps = (
        db.query(Application)
        .filter(Application.job_id == job.id)
        .order_by(Application.overall_score.desc())
        .all()
    )
    top = apps[:5]
    top_summaries = [_candidate_summary(a) for a in top]
    return JobWithStats(
        id=job.id, title=job.title, description=job.description, created_at=job.created_at,
        applicant_count=len(candidates),
        processed_count=sum(1 for c in candidates if c.processing_status == ProcessingStatus.done),
        top_score=apps[0].overall_score if apps else None,
        top_candidates=top_summaries,
    )


def _candidate_summary(a: Application) -> CandidateSummary:
    return CandidateSummary(
        id=a.candidate_id, name=a.candidate.name, overall_score=a.overall_score,
        score_breakdown=a.score_breakdown, status=a.status.value if hasattr(a.status, "value") else a.status,
    )


# ------------------------------------------------------------- resume upload
@router.post("/jobs/{job_id}/resumes")
def upload_resumes(
    job_id: int, background_tasks: BackgroundTasks,
    files: List[UploadFile] = File(...), db: Session = Depends(get_db),
):
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    queued: List[Tuple[int, str]] = []  # (candidate id, stored file)

    with tempfile.TemporaryDirectory() as tmp_dir:
        for upload in files:
            filename = upload.filename or "resume"
            content = upload.file.read()

            if filename.lower().endswith(".zip"):
                logger.info(f"[job {job_id}] unpacking {filename} ({len(content)} bytes)")
                zip_path = os.path.join(tmp_dir, filename)
                with open(zip_path, "wb") as f:
                    f.write(content)
                extract_dir = os.path.join(tmp_dir, "extracted")
                extracted_paths = unpack_zip(zip_path, extract_dir)
                logger.info(f"[job {job_id}] found {len(extracted_paths)} resume file(s) in {filename}")
                for path in extracted_paths:
                    with open(path, "rb") as ef:
                        file_bytes = ef.read()
                    queued.append(_queue_candidate(db, job.id, os.path.basename(path), file_bytes))
            elif filename.lower().endswith((".pdf", ".docx", ".txt")):
                queued.append(_queue_candidate(db, job.id, filename, content))
            else:
                logger.info(f"[job {job_id}] skipping unsupported file: {filename}")

    logger.info(f"[job {job_id}] queued {len(queued)} candidate(s) for background screening")
    for cand_id, file_ref in queued:
        background_tasks.add_task(_process_candidate, cand_id, file_ref)

    return {"queued": [cand_id for cand_id, _ in queued], "count": len(queued)}


def _queue_candidate(db: Session, job_id: int, filename: str, content: bytes) -> Tuple[int, str]:
    storage_ref = storage.save_file(filename, content)
    name = os.path.splitext(filename)[0].replace("_", " ").replace("-", " ").strip() or filename
    candidate = Candidate(
        job_id=job_id, name=name, file_path=storage_ref,
        processing_status=ProcessingStatus.queued,
    )
    db.add(candidate)
    db.commit()
    db.refresh(candidate)
    return candidate.id, storage_ref


def mark_interrupted_candidates():
    """Called at startup. The screening queue lives in memory, so anything still
    queued/processing from an earlier run is dead: mark it failed so the UI
    stops waiting and offers a retry."""
    with SessionLocal() as db:
        count = (
            db.query(Candidate)
            .filter(Candidate.processing_status.in_([ProcessingStatus.queued, ProcessingStatus.processing]))
            .update({"processing_status": ProcessingStatus.failed,
                     "error": "Interrupted: the backend was restarted. Retry to screen again."},
                    synchronize_session=False)
        )
        db.commit()
    if count:
        logger.info(f"{count} candidate(s) were interrupted by a restart; use Retry on the job page")


@router.post("/jobs/{job_id}/retry")
def retry_failed(job_id: int, background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
    """Queue every failed (or interrupted) candidate of this job again."""
    if not db.query(Job).filter(Job.id == job_id).first():
        raise HTTPException(status_code=404, detail="Job not found")
    failed = (
        db.query(Candidate)
        .filter(Candidate.job_id == job_id, Candidate.processing_status == ProcessingStatus.failed)
        .order_by(Candidate.id)
        .all()
    )
    for candidate in failed:
        candidate.processing_status = ProcessingStatus.queued
        candidate.error = None
    queued = [(c.id, c.file_path) for c in failed]
    db.commit()
    for cand_id, file_ref in queued:
        background_tasks.add_task(_process_candidate, cand_id, file_ref)
    return {"queued": [cand_id for cand_id, _ in queued], "count": len(queued)}


def _process_candidate(candidate_id: int, file_ref: str):
    """Runs in the background: extract text, run the LangGraph pipeline
    against this job's real JD, store the Application row. Logs progress to
    the console throughout so a batch of 20-100 isn't a silent black box.

    SQLite reuses the ids of deleted rows, so the candidate is always looked up
    by id and stored file (unique per upload). Otherwise a job deleted during
    screening could leave its result on an unrelated new candidate."""
    db = SessionLocal()

    def find_candidate():
        return db.query(Candidate).filter(Candidate.id == candidate_id, Candidate.file_path == file_ref).first()

    try:
        candidate = find_candidate()
        if not candidate:
            logger.info(f"candidate {candidate_id} was deleted before screening started")
            return
        label = f"job {candidate.job_id} · {candidate.name}"
        logger.info(f"[{label}] starting")
        candidate.processing_status = ProcessingStatus.processing
        db.commit()

        job = db.query(Job).filter(Job.id == candidate.job_id).first()

        with tempfile.TemporaryDirectory() as tmp_dir:
            local_path = storage.download_to_temp(
                candidate.file_path, tmp_dir, os.path.basename(candidate.file_path) or "resume.txt"
            )
            if not os.path.exists(local_path):
                raise U.ResumeError("The resume file no longer exists. Upload it again.")
            resume_text = extract_text_from_file(local_path)
        logger.info(f"[{label}] extracted {len(resume_text)} chars of resume text")

        analysis = analyze_resume(resume_text, job.description, label=label)

        # Screening takes minutes; the job may have been deleted meanwhile
        db.expire_all()
        if not find_candidate():
            logger.info(f"[{label}] deleted during screening, result discarded")
            return

        application = Application(
            job_id=job.id, candidate_id=candidate.id,
            overall_score=analysis["overall_score"],
            score_breakdown=analysis["score_breakdown"],
            analysis_result=analysis["result"],
            status=CandidateStatus.Applied,
        )
        db.add(application)
        # Until now the name was just the file name
        extracted_name = (analysis["result"].get("profile") or {}).get("name") or ""
        candidate.name = U.name_from_resume(extracted_name, resume_text) or candidate.name
        candidate.processing_status = ProcessingStatus.done
        candidate.error = None
        db.commit()
        logger.info(f"[{label}] done — score {analysis['overall_score']}/10")
    except Exception as e:
        db.rollback()
        logger.error(f"[candidate {candidate_id}] FAILED: {type(e).__name__}: {e}")
        candidate = find_candidate()
        if candidate:
            candidate.processing_status = ProcessingStatus.failed
            candidate.error = str(e) if isinstance(e, U.ResumeError) else f"{type(e).__name__}: {e}"
            db.commit()
    finally:
        db.close()


# ------------------------------------------------------------- diagnostics
@router.get("/health/ollama")
def health_ollama():
    from ..services.analysis import check_ollama_reachable
    import os as _os
    if _os.getenv("LLM_PROVIDER", "ollama").lower() != "ollama":
        return {"reachable": True, "detail": "LLM_PROVIDER is not 'ollama' — this check doesn't apply."}
    try:
        check_ollama_reachable()
        return {"reachable": True}
    except Exception as e:
        return {"reachable": False, "detail": str(e)}


@router.get("/jobs/{job_id}/status", response_model=BatchStatus)
def job_status(job_id: int, db: Session = Depends(get_db)):
    candidates = db.query(Candidate).filter(Candidate.job_id == job_id).all()
    if not candidates:
        return BatchStatus(job_id=job_id, total=0, processed=0, failed=0, done=True, candidates=[])
    done = sum(1 for c in candidates if c.processing_status == ProcessingStatus.done)
    failed = sum(1 for c in candidates if c.processing_status == ProcessingStatus.failed)
    total = len(candidates)
    progress = [
        CandidateProgress(
            id=c.id, name=c.name,
            processing_status=c.processing_status.value if hasattr(c.processing_status, "value") else c.processing_status,
            error=c.error,
        )
        for c in candidates
    ]
    return BatchStatus(job_id=job_id, total=total, processed=done, failed=failed, done=(done + failed) >= total, candidates=progress)


# ------------------------------------------------------------- candidates
def _review_warning(a: Application) -> Optional[str]:
    """The reviewer agent's reason when it questioned the score, else None."""
    review = (a.analysis_result or {}).get("review") or {}
    if review.get("passed", True):
        return None
    return review.get("reason") or "The reviewer gave no reason."


@router.get("/jobs/{job_id}/candidates", response_model=List[ApplicationRead])
def list_candidates(job_id: int, scope: str = "all", db: Session = Depends(get_db)):
    q = (
        db.query(Application)
        .filter(Application.job_id == job_id)
        .order_by(Application.overall_score.desc())
    )
    if scope == "top5":
        q = q.limit(5)
    elif scope == "top20":
        q = q.limit(20)
    apps = q.all()
    return [
        ApplicationRead(
            id=a.id, job_id=a.job_id, candidate_id=a.candidate_id,
            candidate_name=a.candidate.name, overall_score=a.overall_score,
            score_breakdown=a.score_breakdown,
            status=a.status.value if hasattr(a.status, "value") else a.status,
            created_at=a.created_at,
            needs_review=_review_warning(a) is not None,
        )
        for a in apps
    ]


@router.get("/candidates/{candidate_id}", response_model=CandidateDetail)
def get_candidate(candidate_id: int, db: Session = Depends(get_db)):
    candidate = db.query(Candidate).filter(Candidate.id == candidate_id).first()
    if not candidate:
        raise HTTPException(status_code=404, detail="Candidate not found")
    app_entry = db.query(Application).filter(Application.candidate_id == candidate_id).first()
    if not app_entry:
        status = candidate.processing_status.value if hasattr(candidate.processing_status, "value") else candidate.processing_status
        raise HTTPException(status_code=409, detail=f"Candidate not yet screened (status: {status})")

    result = app_entry.analysis_result or {}
    profile = result.get("profile", {})
    skills_items = result.get("skills", {}).get("items", [])
    evidence = result.get("evidence", {})
    education = result.get("education", {})

    jd = result.get("jd", {})
    preferred = U.preferred_only(jd.get("required_skills", []), jd.get("preferred_skills", []))

    def skill_evidence(item: dict) -> SkillEvidence:
        return SkillEvidence(**item, preferred=U.skill_key(item["skill"]) in preferred)

    matched = [skill_evidence(i) for i in skills_items if i.get("status") == "strong"]
    missing = [skill_evidence(i) for i in skills_items if i.get("status") in ("partial", "missing")]

    return CandidateDetail(
        id=candidate.id, name=candidate.name, file_path=candidate.file_path,
        status=app_entry.status.value if hasattr(app_entry.status, "value") else app_entry.status,
        overall_score=app_entry.overall_score, score_breakdown=app_entry.score_breakdown,
        matched_skills=matched, missing_skills=missing,
        strengths=evidence.get("strengths", []), gaps=evidence.get("gaps", []),
        experience=profile.get("experience", []), projects=profile.get("projects", []),
        education=profile.get("education", []),
        evidence_notes=evidence.get("evidence", "") + (("\n" + education.get("evidence", "")) if education.get("evidence") else ""),
        review_warning=_review_warning(app_entry),
    )


def _question_state(db: Session, candidate_id: int) -> dict:
    app_entry = db.query(Application).filter(Application.candidate_id == candidate_id).first()
    if not app_entry:
        raise HTTPException(status_code=404, detail="Application not found")
    return interview_generator.question_state(candidate_id, app_entry.analysis_result)


@router.get("/candidates/{candidate_id}/questions", response_model=InterviewQuestionSet)
def get_questions(candidate_id: int, db: Session = Depends(get_db)):
    return _question_state(db, candidate_id)


@router.post("/candidates/{candidate_id}/questions", response_model=InterviewQuestionSet)
def generate_questions(candidate_id: int, background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
    """Starts generation in the background; poll the GET endpoint for the result."""
    state = _question_state(db, candidate_id)
    if state["status"] in ("done", "generating"):
        return state
    if interview_generator.try_start(candidate_id):
        background_tasks.add_task(interview_generator.generate_and_save, candidate_id)
    return {**state, "status": "generating", "error": None}


@router.patch("/candidates/{candidate_id}/status")
def update_status(candidate_id: int, body: StatusUpdate, db: Session = Depends(get_db)):
    app_entry = db.query(Application).filter(Application.candidate_id == candidate_id).first()
    if not app_entry:
        raise HTTPException(status_code=404, detail="Application not found")
    if body.status not in VALID_STATUSES:
        raise HTTPException(status_code=400, detail=f"Invalid status. Use one of {VALID_STATUSES}")
    app_entry.status = body.status
    db.commit()
    return {"candidate_id": candidate_id, "new_status": body.status}


# ------------------------------------------------------------- dashboard
@router.get("/dashboard", response_model=DashboardStats)
def dashboard(db: Session = Depends(get_db)):
    jobs = db.query(Job).order_by(Job.created_at.desc()).all()
    jobs_with_stats = [_job_with_stats(db, j) for j in jobs]
    total_applicants = sum(j.applicant_count for j in jobs_with_stats)
    total_screened = sum(1 for j in jobs for c in j.candidates if c.processing_status == ProcessingStatus.done)
    total_shortlisted = (
        db.query(Application)
        .filter(Application.status == CandidateStatus.Shortlisted)
        .count()
    )
    return DashboardStats(
        total_jobs=len(jobs), total_applicants=total_applicants,
        total_screened=total_screened, total_shortlisted=total_shortlisted,
        jobs=jobs_with_stats,
    )
