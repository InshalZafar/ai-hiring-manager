"use client";

import { useEffect, useState } from "react";

function scoreColor(pct: number) {
  if (pct >= 75) return "var(--strong)";
  if (pct >= 50) return "var(--partial)";
  return "var(--missing)";
}

/**
 * The signature element: every candidate's score is a ring that draws in on
 * mount, not a bar or a bare number — kept visually consistent from the
 * dashboard down to the candidate detail page.
 */
export default function ScoreRing({
  percent,
  size = 56,
  label,
}: {
  percent: number;
  size?: number;
  label?: string;
}) {
  const r = (size - 8) / 2;
  const c = 2 * Math.PI * r;
  const filled = Math.max(0, Math.min(100, percent));
  const color = scoreColor(filled);

  const [drawn, setDrawn] = useState(0);
  useEffect(() => {
    const t = setTimeout(() => setDrawn(filled), 60);
    return () => clearTimeout(t);
  }, [filled]);

  return (
    <div className="inline-flex items-center gap-2">
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} className="shrink-0">
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="var(--line)" strokeWidth={5} />
        <circle
          cx={size / 2}
          cy={size / 2}
          r={r}
          fill="none"
          stroke={color}
          strokeWidth={5}
          strokeLinecap="round"
          strokeDasharray={c}
          strokeDashoffset={c - (drawn / 100) * c}
          transform={`rotate(-90 ${size / 2} ${size / 2})`}
          style={{ transition: "stroke-dashoffset 900ms cubic-bezier(0.16,1,0.3,1), stroke 300ms ease" }}
        />
        <text
          x="50%"
          y="52%"
          textAnchor="middle"
          dominantBaseline="middle"
          className="font-data"
          fontSize={size * 0.28}
          fontWeight={600}
          fill="var(--ink)"
        >
          {Math.round(filled)}
        </text>
      </svg>
      {label && <span className="text-xs text-[var(--muted)]">{label}</span>}
    </div>
  );
}
