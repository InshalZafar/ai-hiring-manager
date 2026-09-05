"""Saves ATS results to a .txt report and a self-contained .html dashboard.
Each candidate gets their own subfolder inside workspace/ instead of one flat folder."""
import os

CATEGORIES = ["technical", "project", "gap", "behavioral"]

def _candidate_dir(name: str, base_dir: str = "workspace") -> str:
    path = os.path.join(base_dir, name.replace(" ", "_"))
    os.makedirs(path, exist_ok=True)
    return path

def _by_category(questions):
    return {c: [q for q in questions if q.category == c] for c in CATEGORIES}

def save_txt_report(r: dict, base_dir: str = "workspace") -> str:
    out_dir = _candidate_dir(r["profile"].name, base_dir)
    s, gaps = r["scores"], r["gaps"]
    lines = [
        f"ATS RESULT — {r['profile'].name}",
        f"Overall: {s['overall']}/10 | ATS: {s['percent']}% | {s['recommendation']}",
        "",
        "SCORE BREAKDOWN",
        f"Skills: {s['skills']}  Experience: {s['experience']}  Projects: {s['projects']}  "
        f"Responsibilities: {s['responsibilities']}  Education: {s['education']}",
        "",
        f"Strong: {', '.join(gaps['strong']) or '-'}",
        f"Partial: {', '.join(gaps['weak']) or '-'}",
        f"Missing: {', '.join(gaps['missing']) or '-'}",
        "",
        "CANDIDATE DASHBOARD",
        f"High priority: {', '.join(r['candidate_prep'].high_priority) or '-'}",
        f"Medium priority: {', '.join(r['candidate_prep'].medium_priority) or '-'}",
        f"Topics to revise: {', '.join(r['candidate_prep'].topics_to_revise) or '-'}",
        f"Practice questions ({len(r['candidate_questions'].questions)} total):",
    ]
    for cat, qs in _by_category(r["candidate_questions"].questions).items():
        if qs:
            lines.append(f"  -- {cat.upper()} --")
            lines += [f"  [{q.difficulty}] {q.question}" for q in qs]

    lines += ["", f"INTERVIEWER DASHBOARD ({len(r['interviewer_questions'].questions)} total)"]
    for cat, qs in _by_category(r["interviewer_questions"].questions).items():
        if qs:
            lines.append(f"  -- {cat.upper()} --")
            for q in qs:
                lines += [f"  Q: {q.question}", f"    Expect: {', '.join(q.expected_concepts)}",
                          f"    Red flags: {', '.join(q.red_flags)}"]
    path = os.path.join(out_dir, "report.txt")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    return path


def generate_html_dashboard(r: dict, base_dir: str = "workspace") -> str:
    out_dir = _candidate_dir(r["profile"].name, base_dir)
    s, gaps, name = r["scores"], r["gaps"], r["profile"].name

    def tags(items, cls):
        return "".join(f'<span class="tag {cls}">{i}</span>' for i in items) or "-"

    def bar(label, value):
        return f'<div class="bar-row"><span>{label}</span><div class="bar"><div class="fill" style="width:{value*10}%">{value}</div></div></div>'

    def cand_section(questions):
        out = ""
        for cat, qs in _by_category(questions).items():
            if qs:
                out += f'<h4>{cat.upper()}</h4><ul>'
                out += "".join(f'<li><b>[{q.difficulty}]</b> {q.question}</li>' for q in qs)
                out += '</ul>'
        return out

    def interviewer_section(questions):
        out = ""
        for cat, qs in _by_category(questions).items():
            if qs:
                out += f'<h4>{cat.upper()}</h4>'
                out += "".join(
                    f'<div class="qcard"><p><b>{q.question}</b> <i>({q.difficulty})</i></p>'
                    f'<p class="expect">Expect: {", ".join(q.expected_concepts)}</p>'
                    f'<p class="flag">Red flags: {", ".join(q.red_flags)}</p></div>'
                    for q in qs)
        return out

    cand_q = cand_section(r["candidate_questions"].questions)
    interviewer_q = interviewer_section(r["interviewer_questions"].questions)

    html = f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>ATS Dashboard — {name}</title>
<style>
:root {{ --bg:#0f172a; --card:#1e293b; --text:#e2e8f0; --accent:#22c55e; --warn:#eab308; --bad:#ef4444; --blue:#3b82f6; }}
body {{ background:var(--bg); color:var(--text); font-family:system-ui,sans-serif; margin:0; padding:2rem; }}
h1,h2 {{ margin-top:0; }}
h4 {{ color:#94a3b8; text-transform:uppercase; font-size:.8rem; letter-spacing:.05em; margin:1rem 0 .3rem; }}
.card {{ background:var(--card); border-radius:12px; padding:1.5rem; margin-bottom:1.5rem; }}
.result {{ display:flex; justify-content:space-between; align-items:center; }}
.score {{ font-size:2rem; font-weight:bold; color:var(--accent); }}
.bar-row {{ display:flex; align-items:center; gap:1rem; margin:.5rem 0; }}
.bar-row span {{ width:140px; }}
.bar {{ flex:1; background:#334155; border-radius:6px; overflow:hidden; height:22px; }}
.fill {{ background:var(--blue); height:100%; color:white; font-size:.8rem; text-align:right; padding-right:6px; }}
.tag {{ display:inline-block; padding:.25rem .6rem; border-radius:6px; margin:.2rem; font-size:.85rem; }}
.strong {{ background:var(--accent); color:#052e16; }}
.weak {{ background:var(--warn); color:#422006; }}
.missing {{ background:var(--bad); color:white; }}
.qcard {{ background:#111827; border-radius:8px; padding:.8rem 1rem; margin-bottom:.7rem; }}
.expect {{ color:#93c5fd; font-size:.9rem; }}
.flag {{ color:#fca5a5; font-size:.9rem; }}
ul {{ padding-left:1.2rem; }}
.grid {{ display:grid; grid-template-columns:1fr 1fr; gap:1.5rem; }}
</style></head>
<body>
<h1>ATS Dashboard — {name}</h1>
<div class="card result">
  <div><div>Overall Match</div><div class="score">{s['overall']}/10</div></div>
  <div><div>ATS Score</div><div class="score">{s['percent']}%</div></div>
  <div><div>Recommendation</div><div class="score">{s['recommendation']}</div></div>
</div>

<div class="card"><h2>Score Breakdown</h2>
{bar('Skills', s['skills'])}{bar('Experience', s['experience'])}{bar('Projects', s['projects'])}
{bar('Responsibilities', s['responsibilities'])}{bar('Education', s['education'])}
</div>

<div class="card"><h2>Skill Match</h2>
<p><b>Strong:</b> {tags(gaps['strong'], 'strong')}</p>
<p><b>Partial:</b> {tags(gaps['weak'], 'weak')}</p>
<p><b>Missing:</b> {tags(gaps['missing'], 'missing')}</p>
</div>

<div class="grid">
<div class="card"><h2>Candidate Dashboard</h2>
<p><b>Work on more (high priority):</b> {tags(r['candidate_prep'].high_priority, 'missing')}</p>
<p><b>Medium priority:</b> {tags(r['candidate_prep'].medium_priority, 'weak')}</p>
<p><b>Topics to revise:</b> {tags(r['candidate_prep'].topics_to_revise, 'weak')}</p>
<h3>Practice Questions ({len(r['candidate_questions'].questions)})</h3>{cand_q}
</div>

<div class="card"><h2>Interviewer Dashboard ({len(r['interviewer_questions'].questions)})</h2>{interviewer_q}</div>
</div>
</body></html>"""

    path = os.path.join(out_dir, "dashboard.html")
    with open(path, "w", encoding="utf-8") as f:
        f.write(html)
    return path