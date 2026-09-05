"use client";

const STYLES: Record<string, string> = {
  Applied: "bg-black/5 text-[var(--ink-soft)]",
  Screened: "bg-[var(--accent-soft)] text-[var(--accent)]",
  Shortlisted: "bg-[var(--strong-soft)] text-[var(--strong)]",
  Interview: "bg-[var(--partial-soft)] text-[var(--partial)]",
  Selected: "bg-[var(--strong-soft)] text-[var(--strong)]",
  Rejected: "bg-[var(--missing-soft)] text-[var(--missing)]",
};

export default function StatusBadge({ status }: { status: string }) {
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-xs font-medium ${STYLES[status] || "bg-black/5 text-[var(--ink-soft)]"}`}
    >
      <span className="h-1.5 w-1.5 rounded-full bg-current opacity-70" />
      {status}
    </span>
  );
}
