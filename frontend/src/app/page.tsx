"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { Users, ScanSearch, Star, ArrowUpRight, ArrowRight } from "lucide-react";
import { getDashboard } from "../lib/api";
import type { DashboardStats } from "../lib/types";
import ScoreRing from "../components/ScoreRing";

const STAT_ICONS = [Users, ScanSearch, Star, ArrowUpRight] as const;

function StatCard({
  label, value, icon: Icon, accent,
}: { label: string; value: number; icon: (typeof STAT_ICONS)[number]; accent?: boolean }) {
  return (
    <div className="card p-5">
      <div className="flex items-center justify-between mb-3">
        <div
          className={`flex h-8 w-8 items-center justify-center rounded-lg ${
            accent ? "bg-gradient-to-br from-[var(--accent)] to-[var(--accent-2)] text-white" : "bg-black/5 text-[var(--ink-soft)]"
          }`}
        >
          <Icon size={15} strokeWidth={2.25} />
        </div>
      </div>
      <div className="font-data text-3xl font-semibold">{value}</div>
      <div className="text-sm text-[var(--muted)] mt-1">{label}</div>
    </div>
  );
}

function SkeletonBlock({ className }: { className?: string }) {
  return <div className={`skeleton ${className || ""}`} />;
}

export default function DashboardPage() {
  const [data, setData] = useState<DashboardStats | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    getDashboard().then(setData).catch((e) => setError(String(e)));
  }, []);

  if (error) {
    return (
      <div className="max-w-xl animate-in">
        <h1 className="font-display text-2xl font-semibold mb-2">Dashboard</h1>
        <p className="text-sm text-[var(--missing)]">
          Couldn&apos;t reach the backend ({error}). Is it running on the URL set in NEXT_PUBLIC_API_URL?
        </p>
      </div>
    );
  }

  return (
    <div className="max-w-5xl">
      {/* Hero */}
      <div className="mb-10 animate-in">
        <div className="flex items-start justify-between gap-6 flex-wrap">
          <div>
            <p className="text-xs font-medium tracking-wide text-[var(--accent)] uppercase mb-2">Hiring console</p>
            <h1 className="font-display text-3xl md:text-4xl font-semibold gradient-text leading-tight">
              Every job, scored on its<br className="hidden md:block" /> own words.
            </h1>
            <p className="text-sm text-[var(--muted)] mt-3 max-w-md">
              No shared template, no guessing — each candidate is screened against the exact description you write for that role.
            </p>
          </div>
          <Link
            href="/jobs"
            className="btn-primary shrink-0 inline-flex items-center gap-1.5 rounded-lg text-sm font-medium px-5 py-2.5"
          >
            + New job
          </Link>
        </div>
      </div>

      {!data ? (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-10">
          {[0, 1, 2, 3].map((i) => <SkeletonBlock key={i} className="h-[96px]" />)}
        </div>
      ) : (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-10 animate-in" style={{ animationDelay: "60ms" }}>
          <StatCard label="Total jobs" value={data.total_jobs} icon={Users} accent />
          <StatCard label="Total applicants" value={data.total_applicants} icon={ScanSearch} />
          <StatCard label="Screened" value={data.total_screened} icon={ArrowUpRight} />
          <StatCard label="Shortlisted" value={data.total_shortlisted} icon={Star} />
        </div>
      )}

      {!data ? (
        <div className="space-y-4">
          {[0, 1].map((i) => <SkeletonBlock key={i} className="h-[120px]" />)}
        </div>
      ) : data.jobs.length === 0 ? (
        <div className="card border-dashed p-12 text-center">
          <div className="mx-auto mb-3 flex h-11 w-11 items-center justify-center rounded-full bg-[var(--accent-soft)] text-[var(--accent)]">
            <Users size={18} />
          </div>
          <p className="text-sm font-medium mb-1">No jobs yet</p>
          <p className="text-sm text-[var(--muted)] mb-4">Create one to start screening candidates against a real job description.</p>
          <Link href="/jobs" className="btn-primary inline-flex items-center gap-1.5 rounded-lg text-sm font-medium px-5 py-2.5">
            Create your first job <ArrowRight size={14} />
          </Link>
        </div>
      ) : (
        <div className="space-y-5 animate-in" style={{ animationDelay: "120ms" }}>
          {data.jobs.map((job) => (
            <Link
              key={job.id}
              href={`/jobs/${job.id}`}
              className="card card-interactive block p-6"
            >
              <div className="flex items-center justify-between mb-4">
                <div>
                  <div className="font-display text-lg font-semibold">{job.title}</div>
                  <div className="text-xs text-[var(--muted)] mt-1">
                    {job.applicant_count} applicant{job.applicant_count === 1 ? "" : "s"}
                    {job.processed_count < job.applicant_count && (
                      <span className="text-[var(--partial)]"> · screening {job.processed_count}/{job.applicant_count}</span>
                    )}
                  </div>
                </div>
                {job.top_score != null && (
                  <div className="text-right">
                    <div className="text-[11px] text-[var(--muted)] uppercase tracking-wide">top score</div>
                    <div className="font-data text-2xl font-semibold gradient-text">{job.top_score.toFixed(1)}<span className="text-sm text-[var(--muted)]">/10</span></div>
                  </div>
                )}
              </div>

              {job.top_candidates.length > 0 && (
                <div className="flex flex-wrap gap-5 pt-4 border-t border-[var(--line)]">
                  {job.top_candidates.map((c, i) => (
                    <div key={c.id} className="flex items-center gap-2">
                      <div className="relative">
                        <ScoreRing percent={c.score_breakdown.percent} size={38} />
                        {i === 0 && (
                          <span className="absolute -top-1.5 -right-1.5 flex h-4 w-4 items-center justify-center rounded-full bg-[var(--partial)] text-white text-[9px]">★</span>
                        )}
                      </div>
                      <span className="text-sm">{c.name}</span>
                    </div>
                  ))}
                </div>
              )}
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
