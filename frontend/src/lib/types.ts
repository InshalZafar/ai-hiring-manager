export interface Job {
  id: number;
  title: string;
  description: string;
  created_at: string;
}

export interface JobCreate {
  title: string;
  description: string;
}

export type CandidateStatus =
  | "Applied"
  | "Screened"
  | "Shortlisted"
  | "Interview"
  | "Selected"
  | "Rejected";

export const CANDIDATE_STATUSES: CandidateStatus[] = [
  "Applied", "Screened", "Shortlisted", "Interview", "Selected", "Rejected",
];

export interface ScoreBreakdown {
  overall: number;
  percent: number;
  recommendation: string;
  skills: number;
  experience: number;
  projects: number;
  responsibilities: number;
  education: number;
}

export interface CandidateSummary {
  id: number;
  name: string;
  overall_score: number;
  score_breakdown: ScoreBreakdown;
  status: CandidateStatus;
}

export interface JobWithStats extends Job {
  applicant_count: number;
  processed_count: number;
  top_score: number | null;
  top_candidates: CandidateSummary[];
}

export interface ApplicationRead {
  id: number;
  job_id: number;
  candidate_id: number;
  candidate_name: string;
  needs_review: boolean;
  overall_score: number;
  score_breakdown: ScoreBreakdown;
  status: CandidateStatus;
  created_at: string;
}

export interface SkillEvidence {
  skill: string;
  status: "strong" | "partial" | "missing";
  evidence: string;
  preferred: boolean;
}

export interface CandidateDetail {
  id: number;
  name: string;
  file_path: string;
  status: CandidateStatus;
  overall_score: number;
  score_breakdown: ScoreBreakdown;
  matched_skills: SkillEvidence[];
  missing_skills: SkillEvidence[];
  strengths: string[];
  gaps: string[];
  experience: string[];
  projects: string[];
  education: string[];
  evidence_notes: string;
  review_warning: string | null;
}

export interface InterviewQuestion {
  question: string;
  difficulty: "easy" | "medium" | "hard";
  category: "technical" | "project" | "gap" | "behavioral";
  expected_concepts: string[];
  red_flags: string[];
}

export interface InterviewQuestionSet {
  status: "done" | "generating" | "failed" | "none";
  error: string | null;
  interviewer_questions: InterviewQuestion[];
  candidate_questions: InterviewQuestion[];
}

export interface CandidateProgress {
  id: number;
  name: string;
  processing_status: "queued" | "processing" | "done" | "failed";
  error: string | null;
}

export interface BatchStatus {
  job_id: number;
  total: number;
  processed: number;
  failed: number;
  done: boolean;
  candidates: CandidateProgress[];
}

export interface DashboardStats {
  total_jobs: number;
  total_applicants: number;
  total_screened: number;
  total_shortlisted: number;
  jobs: JobWithStats[];
}
