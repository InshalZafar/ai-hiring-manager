from pydantic import BaseModel, ConfigDict, Field
from typing import Optional, List, Dict, Any
from datetime import datetime


class JobCreate(BaseModel):
    title: str = Field(..., examples=["AI Engineer"])
    description: str = Field(..., examples=["Looking for an AI Engineer..."])


class JobRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title: str
    description: str
    created_at: datetime


class JobWithStats(JobRead):
    applicant_count: int
    processed_count: int
    top_score: Optional[float] = None
    top_candidates: List["CandidateSummary"] = []


class CandidateRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    file_path: str
    uploaded_at: datetime


class ScoreBreakdown(BaseModel):
    overall: float
    percent: float
    recommendation: str
    skills: float
    experience: float
    projects: float
    responsibilities: float
    education: float


class CandidateSummary(BaseModel):
    id: int
    name: str
    overall_score: float
    score_breakdown: ScoreBreakdown
    status: str


class ApplicationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    job_id: int
    candidate_id: int
    candidate_name: str
    overall_score: float
    score_breakdown: ScoreBreakdown
    status: str
    created_at: datetime
    needs_review: bool = False  # the reviewer agent questioned this score


class SkillEvidence(BaseModel):
    skill: str
    status: str  # strong | partial | missing
    evidence: str
    preferred: bool = False  # nice to have, counts half in the score


class CandidateDetail(BaseModel):
    id: int
    name: str
    file_path: str
    status: str
    overall_score: float
    score_breakdown: ScoreBreakdown
    matched_skills: List[SkillEvidence]
    missing_skills: List[SkillEvidence]
    strengths: List[str]
    gaps: List[str]
    experience: List[str]
    projects: List[str]
    education: List[str]
    evidence_notes: str
    review_warning: Optional[str] = None  # reviewer's reason, if it questioned the score


class InterviewQuestionOut(BaseModel):
    question: str
    difficulty: str  # easy | medium | hard
    category: str    # technical | project | gap | behavioral
    expected_concepts: List[str] = []
    red_flags: List[str] = []


class InterviewQuestionSet(BaseModel):
    status: str  # done | generating | failed | none
    error: Optional[str] = None
    interviewer_questions: List[InterviewQuestionOut]
    candidate_questions: List[InterviewQuestionOut]


class CandidateProgress(BaseModel):
    id: int
    name: str
    processing_status: str  # queued | processing | done | failed
    error: Optional[str] = None


class BatchStatus(BaseModel):
    job_id: int
    total: int
    processed: int
    failed: int
    done: bool
    candidates: List[CandidateProgress] = []


class DashboardStats(BaseModel):
    total_jobs: int
    total_applicants: int
    total_screened: int
    total_shortlisted: int
    jobs: List[JobWithStats]


class StatusUpdate(BaseModel):
    status: str


JobWithStats.model_rebuild()
