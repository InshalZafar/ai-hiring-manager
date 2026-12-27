"use client";

import { useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { ChevronLeft, Phone, MessageSquare, CheckCircle2, XCircle, Sparkles, AlertTriangle } from "lucide-react";
import { getCandidate, updateCandidateStatus, generateQuestions, getQuestions } from "../../../lib/api";
import type { CandidateDetail, InterviewQuestionSet, CandidateStatus } from "../../../lib/types";
import { CANDIDATE_STATUSES } from "../../../lib/types";
import ScoreRing from "../../../components/ScoreRing";

const BREAKDOWN_LABELS: { key: keyof CandidateDetail["score_breakdown"]; label: string }[] = [
  { key: "skills", label: "Skills" },
  { key: "experience", label: "Experience" },
  { key: "projects", label: "Projects" },
  { key: "responsibilities", label: "Responsibilities" },
  { key: "education", label: "Education" },
];

const CATEGORY_LABELS: Record<string, string> = {
  technical: "Technical",
  project: "Experience / Project",
  gap: "Gap probes",
  behavioral: "Behavioral",
};

export default function CandidateDetailPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const candidateId = Number(params.id);

  const [candidate, setCandidate] = useState<CandidateDetail | null>(null);
  const [notFoundYet, setNotFoundYet] = useState(false);
  const [questions, setQuestions] = useState<InterviewQuestionSet | null>(null);
  const [questionsError, setQuestionsError] = useState<string | null>(null);
  const generating = questions?.status === "generating";
  const [updatingStatus, setUpdatingStatus] = useState(false);

  useEffect(() => {
    getCandidate(candidateId)
      .then(setCandidate)
      .catch(() => setNotFoundYet(true));
  }, [candidateId]);

  // Show saved questions, or pick up a generation that is already running.
  useEffect(() => {
    getQuestions(candidateId).then(setQuestions).catch(() => {});
  }, [candidateId]);

  // Generation takes minutes on a local model, so poll until it finishes.
  useEffect(() => {
    if (!generating) return;
    const timer = setInterval(() => {
      getQuestions(candidateId).then(setQuestions).catch(() => {}); // retried on the next tick
    }, 3000);
    return () => clearInterval(timer);
  }, [candidateId, generating]);

  const handleStatusChange = async (status: CandidateStatus) => {
    if (!candidate) return;
    setUpdatingStatus(true);
    try {
      await updateCandidateStatus(candidateId, status);
      setCandidate({ ...candidate, status });
    } finally {
      setUpdatingStatus(false);
    }
  };

  const handleGenerateQuestions = async () => {
    setQuestionsError(null);
    try {
      setQuestions(await generateQuestions(candidateId));
    } catch (e) {
      setQuestionsError(String(e));
    }
  };

  if (notFoundYet) {
    return (
      <div className="max-w-2xl text-sm text-[var(--muted)]">
        This candidate hasn&apos;t finished screening yet (or wasn&apos;t found). Go back to the job page — it&apos;ll show up once processing completes.
      </div>
    );
  }
  if (!candidate) {
    return (
      <div className="max-w-3xl space-y-6">
        <div className="skeleton h-16 w-96" />
        <div className="skeleton h-24" />
        <div className="skeleton h-64" />
      </div>
    );
  }

  const sb = candidate.score_breakdown;
  const interviewerQs = questions?.interviewer_questions ?? [];
  const grouped = ["technical", "project", "gap", "behavioral"].map((cat) => ({
    cat,
    items: interviewerQs.filter((q) => q.category === cat),
  })).filter((g) => g.items.length > 0);

  return (
    <div className="max-w-3xl">
      <button
        onClick={() => router.back()}
        className="inline-flex items-center gap-1 text-xs text-[var(--muted)] hover:text-[var(--ink)] mb-4 transition-colors"
      >
        <ChevronLeft size={13} /> Back
      </button>

      {/* Header */}
      <div className="card p-6 mb-8 animate-in">
        <div className="flex items-start justify-between flex-wrap gap-4">
          <div className="flex items-center gap-4">
            <ScoreRing percent={sb.percent} size={68} />
            <div>
              <h1 className="font-display text-2xl font-semibold">{candidate.name}</h1>
              <div className="text-sm text-[var(--muted)] mt-0.5">{sb.recommendation}</div>
            </div>
          </div>
          <div>
            <label className="block text-xs text-[var(--muted)] mb-1">Status</label>
            <select
              value={candidate.status}
              disabled={updatingStatus}
              onChange={(e) => handleStatusChange(e.target.value as CandidateStatus)}
              className="rounded-lg border border-[var(--line)] bg-[var(--paper-raised)] text-sm px-3 py-1.5 outline-none focus:border-[var(--accent)]"
            >
              {CANDIDATE_STATUSES.map((s) => (
                <option key={s} value={s}>{s}</option>
              ))}
            </select>
          </div>
        </div>

        <div className="flex gap-2 mt-5 pt-5 border-t border-[var(--line)]">
          <button
            disabled
            title="Hook up an email/SMS provider later — the candidate's status and score are ready to drive it"
            className="inline-flex items-center gap-1.5 rounded-md border border-[var(--line)] px-3 py-1.5 text-xs text-[var(--muted)] cursor-not-allowed"
          >
            <Phone size={12} /> Call candidate
          </button>
          <button
            disabled
            title="Hook up an email/SMS provider later — the candidate's status and score are ready to drive it"
            className="inline-flex items-center gap-1.5 rounded-md border border-[var(--line)] px-3 py-1.5 text-xs text-[var(--muted)] cursor-not-allowed"
          >
            <MessageSquare size={12} /> Message candidate
          </button>
          <span className="self-center text-[11px] text-[var(--muted)]">Not wired up yet</span>
        </div>
      </div>

      {candidate.review_warning && (
        <div className="mb-8 rounded-xl border border-[var(--partial)]/30 bg-[var(--partial-soft)] p-4 flex gap-3">
          <AlertTriangle size={18} className="text-[var(--partial)] shrink-0 mt-0.5" />
          <div className="text-sm">
            <p className="font-medium text-[var(--partial)]">Double-check this score</p>
            <p className="text-[var(--muted)] mt-1">
              The AI reviewer thinks it may not match the evidence: {candidate.review_warning}
            </p>
          </div>
        </div>
      )}

      {/* Score breakdown */}
      <div className="grid grid-cols-5 gap-3 mb-10">
        {BREAKDOWN_LABELS.map(({ key, label }) => (
          <div key={key} className="card p-3 text-center">
            <div className="font-data text-lg font-semibold">{sb[key]}</div>
            <div className="text-[11px] text-[var(--muted)] mt-0.5">{label}</div>
          </div>
        ))}
      </div>

      {/* Skills with evidence */}
      <div className="grid md:grid-cols-2 gap-6 mb-10">
        <div>
          <h2 className="flex items-center gap-1.5 font-display text-sm font-semibold mb-3 text-[var(--strong)]">
            <CheckCircle2 size={14} /> Matched skills
          </h2>
          <div className="space-y-3">
            {candidate.matched_skills.length === 0 && <p className="text-xs text-[var(--muted)]">None found.</p>}
            {candidate.matched_skills.map((s) => (
              <div key={s.skill} className="card p-3 border-l-[3px]" style={{ borderLeftColor: "var(--strong)" }}>
                <div className="text-sm font-medium">{s.skill}</div>
                <div className="text-xs text-[var(--muted)] mt-1 italic">&ldquo;{s.evidence}&rdquo;</div>
              </div>
            ))}
          </div>
        </div>
        <div>
          <h2 className="flex items-center gap-1.5 font-display text-sm font-semibold mb-3 text-[var(--missing)]">
            <XCircle size={14} /> Missing / weak skills
          </h2>
          <div className="space-y-3">
            {candidate.missing_skills.length === 0 && <p className="text-xs text-[var(--muted)]">None — strong across the board.</p>}
            {candidate.missing_skills.map((s) => (
              <div key={s.skill} className="card p-3 border-l-[3px]" style={{ borderLeftColor: "var(--missing)" }}>
                <div className="text-sm font-medium">{s.skill} <span className="text-xs text-[var(--muted)]">({s.status})</span></div>
                {s.evidence && <div className="text-xs text-[var(--muted)] mt-1 italic">&ldquo;{s.evidence}&rdquo;</div>}
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Experience / projects / education */}
      <div className="grid md:grid-cols-3 gap-6 mb-10 text-sm">
        <div>
          <h3 className="font-medium mb-2">Experience</h3>
          <ul className="space-y-1 text-[var(--muted)] text-xs list-disc list-inside">
            {candidate.experience.map((e, i) => <li key={i}>{e}</li>)}
          </ul>
        </div>
        <div>
          <h3 className="font-medium mb-2">Projects</h3>
          <ul className="space-y-1 text-[var(--muted)] text-xs list-disc list-inside">
            {candidate.projects.map((e, i) => <li key={i}>{e}</li>)}
          </ul>
        </div>
        <div>
          <h3 className="font-medium mb-2">Education</h3>
          <ul className="space-y-1 text-[var(--muted)] text-xs list-disc list-inside">
            {candidate.education.map((e, i) => <li key={i}>{e}</li>)}
          </ul>
        </div>
      </div>

      {/* Interview questions */}
      <div className="border-t border-[var(--line)] pt-8">
        <div className="flex items-center justify-between mb-4">
          <h2 className="font-display text-lg font-semibold">Interview questions</h2>
          {questions?.status !== "done" && (
            <button
              onClick={handleGenerateQuestions}
              disabled={generating}
              className="btn-primary inline-flex items-center gap-1.5 rounded-lg text-sm font-medium px-4 py-2.5"
            >
              <Sparkles size={14} className={generating ? "animate-pulse" : ""} />
              {generating ? "Generating…" : "Generate questions"}
            </button>
          )}
        </div>

        {generating && (
          <p className="text-sm text-[var(--muted)]">
            This can take several minutes on a local model. You can leave this page — the questions will be saved.
          </p>
        )}
        {(questionsError || questions?.status === "failed") && (
          <p className="text-sm text-[var(--missing)]">
            Couldn&apos;t generate questions ({questionsError || questions?.error}). Try again.
          </p>
        )}

        <div className="space-y-6">
          {grouped.map(({ cat, items }) => (
            <div key={cat}>
              <h3 className="text-xs font-semibold uppercase tracking-wide text-[var(--muted)] mb-2">
                {CATEGORY_LABELS[cat] || cat}
              </h3>
              <div className="space-y-3">
                {items.map((q, i) => (
                  <div key={i} className="card p-4">
                    <div className="flex items-start justify-between gap-3">
                      <p className="text-sm">{q.question}</p>
                      <span className="shrink-0 text-[10px] uppercase tracking-wide text-[var(--muted)] mt-0.5">{q.difficulty}</span>
                    </div>
                    {q.expected_concepts.length > 0 && (
                      <p className="text-xs text-[var(--muted)] mt-2">
                        <span className="font-medium">Expect:</span> {q.expected_concepts.join(", ")}
                      </p>
                    )}
                    {q.red_flags.length > 0 && (
                      <p className="flex items-start gap-1 text-xs text-[var(--missing)] mt-1.5">
                        <AlertTriangle size={12} className="shrink-0 mt-0.5" />
                        <span><span className="font-medium">Red flags:</span> {q.red_flags.join(", ")}</span>
                      </p>
                    )}
                  </div>
                ))}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
