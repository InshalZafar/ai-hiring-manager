"use client";

import { useEffect, useRef, useState, useCallback } from "react";
import { useParams, useRouter } from "next/navigation";
import Link from "next/link";
import { UploadCloud, ChevronLeft, ChevronDown, FileArchive, Loader2, CheckCircle2, XCircle, Clock, AlertTriangle, RotateCcw } from "lucide-react";
import { getJob, uploadResumes, retryFailed, getJobStatus, listCandidates, checkOllamaHealth } from "../../../lib/api";
import type { JobWithStats, BatchStatus, ApplicationRead } from "../../../lib/types";
import ScoreRing from "../../../components/ScoreRing";
import StatusBadge from "../../../components/StatusBadge";

type Scope = "top5" | "top20" | "all";

const RANK_STYLE = [
  "bg-gradient-to-br from-amber-300 to-amber-500 text-white",
  "bg-gradient-to-br from-slate-300 to-slate-400 text-white",
  "bg-gradient-to-br from-orange-300 to-orange-500 text-white",
];

export default function JobDetailPage() {
  const params = useParams<{ id: string }>();
  const jobId = Number(params.id);
  const router = useRouter();

  const [job, setJob] = useState<JobWithStats | null>(null);
  const [status, setStatus] = useState<BatchStatus | null>(null);
  const [candidates, setCandidates] = useState<ApplicationRead[] | null>(null);
  const [scope, setScope] = useState<Scope>("top20");
  const [uploading, setUploading] = useState(false);
  const [uploadMsg, setUploadMsg] = useState<string | null>(null);
  const [dragOver, setDragOver] = useState(false);
  const [descOpen, setDescOpen] = useState(false);
  const [ollamaDown, setOllamaDown] = useState<string | null>(null);
  // Bumped after each upload to restart polling, which stops once a batch is done.
  const [pollRun, setPollRun] = useState(0);
  const [retrying, setRetrying] = useState(false);
  const [retryError, setRetryError] = useState<string | null>(null);
  const fileInput = useRef<HTMLInputElement>(null);

  const refreshCandidates = useCallback(() => {
    listCandidates(jobId, scope).then(setCandidates);
  }, [jobId, scope]);

  useEffect(() => {
    getJob(jobId).then(setJob);
  }, [jobId]);

  useEffect(() => {
    refreshCandidates();
  }, [refreshCandidates]);

  useEffect(() => {
    let timer: ReturnType<typeof setInterval>;
    const poll = async () => {
      const s = await getJobStatus(jobId);
      setStatus(s);
      if (!s.done) return;
      clearInterval(timer);
      refreshCandidates();
      getJob(jobId).then(setJob);
    };
    poll();
    timer = setInterval(poll, 2500);
    return () => clearInterval(timer);
  }, [jobId, refreshCandidates, pollRun]);

  const handleFiles = async (files: FileList | null) => {
    if (!files || files.length === 0) return;
    setUploading(true);
    setUploadMsg(null);
    setOllamaDown(null);
    try {
      const res = await uploadResumes(jobId, Array.from(files));
      setUploadMsg(`Queued ${res.count} candidate${res.count === 1 ? "" : "s"} for screening.`);
      setPollRun((n) => n + 1);
      // If nothing's moved past "queued" shortly after upload, check whether
      // Ollama is actually reachable so the reason shows up on screen.
      setTimeout(async () => {
        const s2 = await getJobStatus(jobId);
        const stuck = s2.candidates.every((c) => c.processing_status === "queued");
        if (stuck && s2.total > 0) {
          const health = await checkOllamaHealth();
          if (!health.reachable) setOllamaDown(health.detail || "Ollama isn't reachable.");
        }
      }, 6000);
    } catch (e) {
      setUploadMsg(`Upload failed: ${e}`);
    } finally {
      setUploading(false);
      if (fileInput.current) fileInput.current.value = "";
    }
  };

  const handleRetry = async () => {
    setRetrying(true);
    setRetryError(null);
    try {
      await retryFailed(jobId);
      setPollRun((n) => n + 1);
    } catch (e) {
      setRetryError(`Retry failed: ${e}`);
    } finally {
      setRetrying(false);
    }
  };

  if (!job) {
    return (
      <div className="max-w-4xl space-y-6">
        <div className="skeleton h-8 w-64" />
        <div className="skeleton h-40" />
        <div className="skeleton h-72" />
      </div>
    );
  }

  const inProgress = status && !status.done;

  return (
    <div className="max-w-4xl">
      <button
        onClick={() => router.push("/jobs")}
        className="inline-flex items-center gap-1 text-xs text-[var(--muted)] hover:text-[var(--ink)] mb-4 transition-colors"
      >
        <ChevronLeft size={13} /> All jobs
      </button>

      <div className="flex items-start justify-between mb-2 animate-in">
        <h1 className="font-display text-2xl md:text-3xl font-semibold">{job.title}</h1>
        {job.top_score != null && (
          <div className="text-right shrink-0 ml-4">
            <div className="text-[11px] text-[var(--muted)] uppercase tracking-wide">top score</div>
            <div className="font-data text-2xl font-semibold gradient-text">{job.top_score.toFixed(1)}<span className="text-sm text-[var(--muted)]">/10</span></div>
          </div>
        )}
      </div>

      <button
        onClick={() => setDescOpen((o) => !o)}
        className="flex items-center gap-1 text-sm text-[var(--muted)] hover:text-[var(--ink)] mb-8 transition-colors"
      >
        Job description
        <ChevronDown size={14} className={`transition-transform ${descOpen ? "rotate-180" : ""}`} />
      </button>
      <div className={`grid transition-all duration-300 ease-out ${descOpen ? "grid-rows-[1fr] opacity-100 -mt-6 mb-8" : "grid-rows-[0fr] opacity-0"}`}>
        <div className="overflow-hidden">
          <p className="card p-4 text-sm text-[var(--muted)] whitespace-pre-wrap leading-relaxed">{job.description}</p>
        </div>
      </div>

      {/* Upload zone */}
      <div
        className={`mb-8 rounded-2xl border-2 border-dashed p-8 text-center transition-all ${
          dragOver ? "border-[var(--accent)] bg-[var(--accent-soft)]" : "border-[var(--line)] bg-[var(--paper-raised)]"
        }`}
        onDragOver={(e) => { e.preventDefault(); setDragOver(true); }}
        onDragLeave={() => setDragOver(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragOver(false);
          handleFiles(e.dataTransfer.files);
        }}
      >
        <input
          ref={fileInput}
          type="file"
          multiple
          accept=".zip,.pdf,.docx,.txt"
          className="hidden"
          onChange={(e) => handleFiles(e.target.files)}
        />
        <div className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-full bg-gradient-to-br from-[var(--accent)] to-[var(--accent-2)] text-white">
          {uploading ? <UploadCloud size={20} className="animate-pulse" /> : <FileArchive size={20} />}
        </div>
        <p className="text-sm mb-3">
          Drop a <span className="font-medium">.zip</span> of resumes (20–100 candidates fine), or individual PDF / DOCX / TXT files.
        </p>
        <button
          onClick={() => fileInput.current?.click()}
          disabled={uploading}
          className="btn-primary rounded-lg text-sm font-medium px-5 py-2.5"
        >
          {uploading ? "Uploading…" : "Choose files"}
        </button>
        {uploadMsg && <p className="text-xs text-[var(--muted)] mt-3">{uploadMsg}</p>}
        {inProgress && (
          <div className="mt-5">
            <div className="h-1.5 w-full max-w-xs mx-auto rounded-full bg-black/10 overflow-hidden">
              <div
                className="h-full rounded-full bg-gradient-to-r from-[var(--accent)] to-[var(--accent-2)] transition-all duration-500"
                style={{ width: `${status.total ? (status.processed / status.total) * 100 : 0}%` }}
              />
            </div>
            <p className="text-xs text-[var(--muted)] mt-2">
              Screening {status.processed}/{status.total}
              {status.failed > 0 && <span className="text-[var(--missing)]"> · {status.failed} failed</span>}
            </p>
          </div>
        )}
      </div>

      {ollamaDown && (
        <div className="mb-8 rounded-xl border border-[var(--missing)]/30 bg-[var(--missing-soft)] p-4 flex gap-3">
          <AlertTriangle size={18} className="text-[var(--missing)] shrink-0 mt-0.5" />
          <div className="text-sm">
            <p className="font-medium text-[var(--missing)]">Screening looks stuck — Ollama isn&apos;t reachable</p>
            <p className="text-[var(--muted)] mt-1">{ollamaDown}</p>
            <p className="text-[var(--muted)] mt-1">
              Start it with <code className="font-data bg-black/5 px-1 py-0.5 rounded">ollama serve</code> and make sure
              qwen2.5:7b and qwen3:8b are pulled, then it&apos;ll pick back up automatically.
            </p>
          </div>
        </div>
      )}

      {/* Live per-candidate processing status — visible while a batch is still running */}
      {status && status.candidates.length > 0 && (status.candidates.some((c) => c.processing_status !== "done") || !status.done) && (
        <div className="mb-8">
          <div className="flex items-center justify-between mb-3">
            <h2 className="font-display text-sm font-semibold text-[var(--muted)]">Screening progress</h2>
            {status.failed > 0 && (
              <button
                onClick={handleRetry}
                disabled={retrying}
                className="inline-flex items-center gap-1.5 rounded-md border border-[var(--line)] px-3 py-1.5 text-xs btn-ghost hover:bg-black/5 disabled:opacity-50"
              >
                <RotateCcw size={12} className={retrying ? "animate-spin" : ""} /> Retry failed ({status.failed})
              </button>
            )}
          </div>
          {retryError && <p className="text-xs text-[var(--missing)] mb-3">{retryError}</p>}
          <div className="card divide-y divide-[var(--line)] overflow-hidden">
            {status.candidates.map((c) => (
              <div key={c.id} className="flex items-center gap-3 p-3 text-sm">
                {c.processing_status === "done" && <CheckCircle2 size={16} className="text-[var(--strong)] shrink-0" />}
                {c.processing_status === "failed" && <XCircle size={16} className="text-[var(--missing)] shrink-0" />}
                {c.processing_status === "processing" && <Loader2 size={16} className="text-[var(--accent)] shrink-0 animate-spin" />}
                {c.processing_status === "queued" && <Clock size={16} className="text-[var(--muted)] shrink-0" />}
                <span className="flex-1 truncate">{c.name}</span>
                <span className="text-xs text-[var(--muted)] capitalize">{c.processing_status}</span>
                {c.error && <span className="text-xs text-[var(--missing)] max-w-xs truncate" title={c.error}>{c.error}</span>}
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Candidates */}
      <div className="flex items-center justify-between mb-4">
        <h2 className="font-display text-lg font-semibold">Candidates</h2>
        <div className="flex rounded-lg border border-[var(--line)] overflow-hidden text-xs bg-[var(--paper-raised)]">
          {(["top5", "top20", "all"] as Scope[]).map((s) => (
            <button
              key={s}
              onClick={() => setScope(s)}
              className={`px-3 py-1.5 transition-colors ${scope === s ? "bg-[var(--ink)] text-white" : "hover:bg-black/5"}`}
            >
              {s === "top5" ? "Top 5" : s === "top20" ? "Top 20" : "All"}
            </button>
          ))}
        </div>
      </div>

      {!candidates ? (
        <div className="space-y-2">
          {[0, 1, 2].map((i) => <div key={i} className="skeleton h-16" />)}
        </div>
      ) : candidates.length === 0 ? (
        <div className="card border-dashed p-10 text-center text-sm text-[var(--muted)]">
          {inProgress ? "Screening in progress — candidates will appear as they finish." : "No candidates yet. Upload resumes above."}
        </div>
      ) : (
        <div className="card divide-y divide-[var(--line)] overflow-hidden">
          {candidates.map((c, i) => (
            <Link
              key={c.candidate_id}
              href={`/candidates/${c.candidate_id}`}
              className="flex items-center gap-4 p-4 transition-colors hover:bg-black/[0.02]"
            >
              {i < 3 && scope !== "all" ? (
                <span className={`flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-[11px] font-semibold ${RANK_STYLE[i]}`}>
                  {i + 1}
                </span>
              ) : (
                <span className="font-data text-xs text-[var(--muted)] w-6 text-center shrink-0">{i + 1}</span>
              )}
              <ScoreRing percent={c.score_breakdown.percent} size={40} />
              <div className="min-w-0 flex-1">
                <div className="font-medium truncate">{c.candidate_name}</div>
                <div className="text-xs text-[var(--muted)] mt-0.5">{c.score_breakdown.recommendation}</div>
              </div>
              {c.needs_review && (
                <span className="inline-flex items-center gap-1 text-xs text-[var(--partial)] shrink-0" title="The AI reviewer questioned this score. Open the candidate to see why.">
                  <AlertTriangle size={13} /> Check score
                </span>
              )}
              <StatusBadge status={c.status} />
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
