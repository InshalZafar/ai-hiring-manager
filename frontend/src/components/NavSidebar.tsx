"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { LayoutDashboard, Briefcase, Sparkles } from "lucide-react";

const links = [
  { href: "/", label: "Dashboard", icon: LayoutDashboard },
  { href: "/jobs", label: "Jobs", icon: Briefcase },
];

export default function NavSidebar() {
  const pathname = usePathname();
  return (
    <aside className="hidden md:flex w-60 shrink-0 flex-col bg-[var(--ink)] text-white/90 p-6 relative overflow-hidden">
      <div
        className="pointer-events-none absolute -top-24 -left-16 h-56 w-56 rounded-full opacity-25 blur-3xl"
        style={{ background: "radial-gradient(circle, var(--accent-2), transparent 70%)" }}
      />
      <div className="relative mb-10 flex items-center gap-2.5">
        <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-gradient-to-br from-[var(--accent)] to-[var(--accent-2)]">
          <Sparkles size={16} className="text-white" strokeWidth={2.25} />
        </div>
        <div>
          <div className="font-display text-base font-semibold text-white leading-none">Hire Loop</div>
          <div className="text-[11px] text-white/40 mt-1">hiring manager console</div>
        </div>
      </div>
      <nav className="relative flex flex-col gap-1">
        {links.map((l) => {
          const active = l.href === "/" ? pathname === "/" : pathname.startsWith(l.href);
          const Icon = l.icon;
          return (
            <Link
              key={l.href}
              href={l.href}
              className={`flex items-center gap-2.5 rounded-lg px-3 py-2 text-sm transition-all ${
                active
                  ? "bg-white/10 text-white font-medium shadow-[inset_0_0_0_1px_rgba(255,255,255,0.08)]"
                  : "text-white/55 hover:bg-white/5 hover:text-white"
              }`}
            >
              <Icon size={16} strokeWidth={2} />
              {l.label}
            </Link>
          );
        })}
      </nav>
      <div className="relative mt-auto text-[11px] leading-relaxed text-white/35 border-t border-white/10 pt-4">
        Every score is grounded in the resume text — open a candidate to see the evidence, not just the number.
      </div>
    </aside>
  );
}
