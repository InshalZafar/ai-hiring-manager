"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { Plus, Trash2, X, Briefcase, ArrowRight } from "lucide-react";
import { listJobs, createJob, deleteJob } from "../../lib/api";
import type { JobWithStats } from "../../lib/types";

export default function JobsPage() {
  const [jobs, setJobs] = useState<JobWithStats[] | null>(null);
  const [showForm, setShowForm] = useState(false);
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [saving, setSaving] = useState(false);
  const [deletingId, setDeletingId] = useState<number | null>(null);

  const refresh = () => listJobs().then(setJobs);

  useEffect(() => {
    refresh();
  }, []);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!title.trim() || !description.trim()) return;
    setSaving(true);
    try {
      await createJob({ title, description });
      setTitle("");
      setDescription("");
      setShowForm(false);
      await refresh();
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (id: number) => {
    if (!confirm("Delete this job with all its candidates, scores, questions and resume files? This can't be undone.")) return;
    setDeletingId(id);
    try {
      await deleteJob(id);
      await refresh();
    } finally {
      setDeletingId(null);
    }
  };

  return (
    <div className="max-w-3xl">
      <div className="flex items-center justify-between mb-8 animate-in">
        <div>
          <h1 className="font-display text-2xl font-semibold">Jobs</h1>
          <p className="text-sm text-[var(--muted)] mt-1">Create, review, or retire a role.</p>
        </div>
        <button
          onClick={() => setShowForm((s) => !s)}
          className="btn-primary inline-flex items-center gap-1.5 rounded-lg text-sm font-medium px-4 py-2.5"
        >
          {showForm ? <><X size={15} /> Cancel</> : <><Plus size={15} /> New job</>}
        </button>
      </div>

      <div
        className={`grid transition-all duration-300 ease-out ${showForm ? "grid-rows-[1fr] opacity-100 mb-8" : "grid-rows-[0fr] opacity-0"}`}
      >
        <div className="overflow-hidden">
          <form onSubmit={handleCreate} className="card p-5 space-y-4">
            <div>
              <label className="block text-sm font-medium mb-1.5">Job title</label>
              <input
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="AI Engineer"
                className="w-full rounded-lg border border-[var(--line)] px-3 py-2 text-sm outline-none transition-colors focus:border-[var(--accent)]"
              />
            </div>
            <div>
              <label className="block text-sm font-medium mb-1.5">Job description</label>
              <textarea
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                placeholder="Looking for an AI Engineer with experience in Python, LangChain, LangGraph, RAG and FastAPI..."
                rows={6}
                className="w-full rounded-lg border border-[var(--line)] px-3 py-2 text-sm outline-none transition-colors focus:border-[var(--accent)]"
              />
              <p className="text-xs text-[var(--muted)] mt-1.5">
                Every resume uploaded to this job is screened against this exact text — not a shared template.
              </p>
            </div>
            <button
              type="submit"
              disabled={saving}
              className="btn-primary rounded-lg text-sm font-medium px-4 py-2.5"
            >
              {saving ? "Creating…" : "Create job"}
            </button>
          </form>
        </div>
      </div>

      {!jobs ? (
        <div className="space-y-3">
          {[0, 1, 2].map((i) => <div key={i} className="skeleton h-[68px]" />)}
        </div>
      ) : jobs.length === 0 ? (
        <div className="card border-dashed p-10 text-center">
          <div className="mx-auto mb-3 flex h-11 w-11 items-center justify-center rounded-full bg-[var(--accent-soft)] text-[var(--accent)]">
            <Briefcase size={18} />
          </div>
          <p className="text-sm text-[var(--muted)]">No jobs yet. Create your first one above.</p>
        </div>
      ) : (
        <div className="space-y-3 animate-in" style={{ animationDelay: "80ms" }}>
          {jobs.map((job) => (
            <div key={job.id} className="card card-interactive flex items-center justify-between p-4">
              <Link href={`/jobs/${job.id}`} className="min-w-0 flex-1 flex items-center gap-3">
                <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-[var(--accent-soft)] text-[var(--accent)]">
                  <Briefcase size={16} />
                </div>
                <div className="min-w-0">
                  <div className="font-medium truncate">{job.title}</div>
                  <div className="text-xs text-[var(--muted)] mt-0.5 truncate">
                    {job.applicant_count} applicant{job.applicant_count === 1 ? "" : "s"}
                    {job.top_score != null && ` · top score ${job.top_score.toFixed(1)}/10`}
                  </div>
                </div>
              </Link>
              <div className="flex items-center gap-2 shrink-0 ml-4">
                <Link
                  href={`/jobs/${job.id}`}
                  className="hidden sm:inline-flex items-center gap-1 rounded-md border border-[var(--line)] px-3 py-1.5 text-xs btn-ghost hover:bg-black/5"
                >
                  Open <ArrowRight size={12} />
                </Link>
                <button
                  onClick={() => handleDelete(job.id)}
                  disabled={deletingId === job.id}
                  className="rounded-md border border-[var(--line)] p-1.5 text-[var(--missing)] btn-ghost hover:bg-[var(--missing-soft)] hover:border-[var(--missing)] disabled:opacity-50"
                  title="Delete job"
                >
                  <Trash2 size={14} />
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
