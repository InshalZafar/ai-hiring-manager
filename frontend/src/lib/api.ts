import type {
  Job, JobCreate, JobWithStats, ApplicationRead, CandidateDetail,
  InterviewQuestionSet, BatchStatus, DashboardStats,
} from "./types";

const BASE_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

async function get<T>(path: string): Promise<T> {
  const res = await fetch(`${BASE_URL}${path}`, { cache: "no-store" });
  if (!res.ok) throw new Error(`GET ${path} failed: ${res.status}`);
  return (await res.json()) as T;
}

async function postJson<T>(path: string, body: unknown): Promise<T> {
  const res = await fetch(`${BASE_URL}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error(`POST ${path} failed: ${res.status}`);
  return (await res.json()) as T;
}

async function patchJson<T>(path: string, body: unknown): Promise<T> {
  const res = await fetch(`${BASE_URL}${path}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error(`PATCH ${path} failed: ${res.status}`);
  return (await res.json()) as T;
}

async function del<T>(path: string): Promise<T> {
  const res = await fetch(`${BASE_URL}${path}`, { method: "DELETE" });
  if (!res.ok) throw new Error(`DELETE ${path} failed: ${res.status}`);
  return (await res.json()) as T;
}

async function postFormData<T>(path: string, data: FormData): Promise<T> {
  const res = await fetch(`${BASE_URL}${path}`, { method: "POST", body: data });
  if (!res.ok) throw new Error(`POST ${path} failed: ${res.status}`);
  return (await res.json()) as T;
}

// ---- Jobs ----
export const listJobs = () => get<JobWithStats[]>("/jobs");
export const getJob = (id: number) => get<JobWithStats>(`/jobs/${id}`);
export const createJob = (job: JobCreate) => postJson<Job>("/jobs", job);
export const deleteJob = (id: number) => del<{ deleted: number }>(`/jobs/${id}`);

// ---- Resume upload ----
export const uploadResumes = (jobId: number, files: File[]) => {
  const form = new FormData();
  files.forEach((f) => form.append("files", f));
  return postFormData<{ queued: number[]; count: number }>(`/jobs/${jobId}/resumes`, form);
};
export const retryFailed = (jobId: number) =>
  postJson<{ queued: number[]; count: number }>(`/jobs/${jobId}/retry`, {});
export const getJobStatus = (jobId: number) => get<BatchStatus>(`/jobs/${jobId}/status`);
export const checkOllamaHealth = () => get<{ reachable: boolean; detail?: string }>("/health/ollama");

// ---- Candidates ----
export const listCandidates = (jobId: number, scope: "all" | "top5" | "top20" = "all") =>
  get<ApplicationRead[]>(`/jobs/${jobId}/candidates?scope=${scope}`);
export const getCandidate = (id: number) => get<CandidateDetail>(`/candidates/${id}`);
export const updateCandidateStatus = (id: number, status: string) =>
  patchJson<{ candidate_id: number; new_status: string }>(`/candidates/${id}/status`, { status });
export const getQuestions = (id: number) => get<InterviewQuestionSet>(`/candidates/${id}/questions`);
export const generateQuestions = (id: number) =>
  postJson<InterviewQuestionSet>(`/candidates/${id}/questions`, {});

// ---- Dashboard ----
export const getDashboard = () => get<DashboardStats>("/dashboard");
