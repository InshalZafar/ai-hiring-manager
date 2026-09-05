"""DB layer. Uses Supabase's Postgres connection string when SUPABASE_DB_URL
is set (recommended — go to your Supabase project > Settings > Database >
Connection string > "Session pooler", and put it in .env), otherwise falls
back to a local SQLite file so the app still runs with zero setup."""
import os
import datetime
import enum

from sqlalchemy import (
    create_engine, Column, Integer, String, Float, DateTime, Enum, JSON,
    ForeignKey, Text,
)
from sqlalchemy.orm import declarative_base, sessionmaker, relationship

Base = declarative_base()

DATABASE_URL = os.getenv("SUPABASE_DB_URL") or os.getenv("DATABASE_URL") or "sqlite:///./data.db"

_connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=_connect_args, pool_pre_ping=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class CandidateStatus(str, enum.Enum):
    Applied = "Applied"
    Screened = "Screened"
    Shortlisted = "Shortlisted"
    Interview = "Interview"
    Selected = "Selected"
    Rejected = "Rejected"


class ProcessingStatus(str, enum.Enum):
    queued = "queued"
    processing = "processing"
    done = "done"
    failed = "failed"


class Job(Base):
    __tablename__ = "jobs"
    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, nullable=False)
    description = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    candidates = relationship("Candidate", back_populates="job", cascade="all, delete-orphan")
    applications = relationship("Application", back_populates="job", cascade="all, delete-orphan")


class Candidate(Base):
    __tablename__ = "candidates"
    id = Column(Integer, primary_key=True, index=True)
    job_id = Column(Integer, ForeignKey("jobs.id"), nullable=False)
    name = Column(String, nullable=False)
    file_path = Column(String, nullable=False)  # local path or Supabase Storage key
    processing_status = Column(Enum(ProcessingStatus), default=ProcessingStatus.queued)
    error = Column(Text, nullable=True)
    uploaded_at = Column(DateTime, default=datetime.datetime.utcnow)

    job = relationship("Job", back_populates="candidates")
    application = relationship("Application", back_populates="candidate", uselist=False, cascade="all, delete-orphan")


class Application(Base):
    __tablename__ = "applications"
    id = Column(Integer, primary_key=True, index=True)
    job_id = Column(Integer, ForeignKey("jobs.id"), nullable=False)
    candidate_id = Column(Integer, ForeignKey("candidates.id"), nullable=False)
    overall_score = Column(Float, nullable=False)
    score_breakdown = Column(JSON, nullable=False)
    analysis_result = Column(JSON, nullable=False)
    status = Column(Enum(CandidateStatus), default=CandidateStatus.Applied)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    job = relationship("Job", back_populates="applications")
    candidate = relationship("Candidate", back_populates="application")


def init_db():
    Base.metadata.create_all(bind=engine)
