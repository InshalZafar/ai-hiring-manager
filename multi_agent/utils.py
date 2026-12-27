"""Non-LLM code: file parsing, deterministic scoring math, gap analysis, hardcoded JD."""
import re

import fitz  # PyMuPDF
import docx

# ---------- Hardcoded Job Description (shown on CLI start) ----------
JOB_DESCRIPTION = """
Role: AI/ML Engineer (RAG & Agentic Systems)

Required Skills: Python, LangChain, LangGraph, RAG, FastAPI, Git
Preferred Skills: FAISS, Docker, AWS, SQL
Experience: 2+ years building LLM-based applications
Education: Bachelor's in Computer Science or related field
Responsibilities:
- Design and build retrieval-augmented generation pipelines
- Build multi-agent workflows using LangGraph
- Deploy backend services with FastAPI
- Work with vector databases for semantic search
""".strip()


# ---------- Parsers ----------
MIN_RESUME_CHARS = 50


class ResumeError(ValueError):
    """The resume can't be screened; the message is written for the user."""


def _docx_text(container) -> list[str]:
    """Paragraphs and tables in reading order (many CV templates are tables)."""
    lines = []
    for block in container.iter_inner_content():
        if hasattr(block, "rows"):
            seen = set()  # merged cells are returned once per column they span
            for row in block.rows:
                for cell in row.cells:
                    if cell._tc not in seen:
                        seen.add(cell._tc)
                        lines += _docx_text(cell)
        else:
            lines.append(block.text)
    return lines


def parse_resume(path: str) -> str:
    ext = path.lower()
    if ext.endswith(".pdf"):
        with fitz.open(path) as doc:
            return "\n".join(page.get_text() for page in doc)
    if ext.endswith(".docx"):
        return "\n".join(_docx_text(docx.Document(path)))
    if ext.endswith(".txt"):
        with open(path, encoding="utf-8", errors="ignore") as f:
            return f.read()
    raise ResumeError("Unsupported file type. Use .pdf, .docx or .txt")


def check_resume_text(text: str, max_chars: int | None = None) -> None:
    """Refuse text that would get a meaningless score instead of scoring it."""
    if len("".join(text.split())) < MIN_RESUME_CHARS:
        raise ResumeError("Couldn't read any text from this resume. It is probably a scanned image; "
                          "upload a text-based PDF, DOCX or TXT.")
    if max_chars and len(text) > max_chars:
        raise ResumeError(f"This resume is too long for the model ({len(text):,} characters, limit {max_chars:,}). "
                          "Shorten it, or raise OLLAMA_NUM_CTX in backend/.env.")


def name_from_resume(name: str, resume_text: str) -> str | None:
    """The extracted name, only if it really appears in the resume."""
    name = " ".join(name.split())
    words = set(re.findall(r"\w+", resume_text.casefold()))
    parts = re.findall(r"\w+", name.casefold())
    if not parts or len(name) > 80 or not all(p in words for p in parts):
        return None
    return name.title() if name.isupper() else name


# ---------- Deterministic scoring (NO LLM calls in this function) ----------
WEIGHTS = {"skills": 0.35, "experience": 0.25, "projects": 0.20, "responsibilities": 0.15, "education": 0.05}

# A preferred ("nice to have") skill counts half as much as a required one
PREFERRED_SKILL_WEIGHT = 0.5

def skill_key(name: str) -> str:
    return " ".join(name.casefold().split())


def preferred_only(required: list[str], preferred: list[str]) -> set[str]:
    """Keys of skills that are only preferred. Required wins if listed twice."""
    return {skill_key(s) for s in preferred} - {skill_key(s) for s in required}


def skills_subscore(skills_items, preferred: set[str] = frozenset()) -> float:
    if not skills_items:
        return 0.0
    points = {"strong": 1.0, "partial": 0.5, "missing": 0.0}
    weights = [PREFERRED_SKILL_WEIGHT if skill_key(i.skill) in preferred else 1.0 for i in skills_items]
    total = sum(w * points[i.status] for w, i in zip(weights, skills_items))
    return round(total / sum(weights) * 10, 2)


def final_score(skills_score, exp_score, proj_score, resp_score, edu_score) -> dict:
    total = (skills_score * WEIGHTS["skills"] + exp_score * WEIGHTS["experience"] +
             proj_score * WEIGHTS["projects"] + resp_score * WEIGHTS["responsibilities"] +
             edu_score * WEIGHTS["education"])
    total = round(total, 2)
    return {"overall": total, "percent": round(total * 10, 1),
            "recommendation": "Strong Match" if total >= 7.5 else "Moderate Match" if total >= 5 else "Weak Match"}


# ---------- Gap analysis (pure logic, no LLM) ----------
def gap_analysis(skills_items) -> dict:
    strong = [i.skill for i in skills_items if i.status == "strong"]
    weak = [i.skill for i in skills_items if i.status == "partial"]
    missing = [i.skill for i in skills_items if i.status == "missing"]
    return {"strong": strong, "weak": weak, "missing": missing}
