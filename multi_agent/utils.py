"""Non-LLM code: file parsing, deterministic scoring math, gap analysis, hardcoded JD."""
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
def parse_resume(path: str) -> str:
    if path.endswith(".pdf"):
        doc = fitz.open(path)
        return "\n".join(page.get_text() for page in doc)
    if path.endswith(".docx"):
        d = docx.Document(path)
        return "\n".join(p.text for p in d.paragraphs)
    if path.endswith(".txt"):
        return open(path, encoding="utf-8").read()
    raise ValueError("Unsupported file type. Use .pdf, .docx or .txt")


# ---------- Deterministic scoring (NO LLM calls in this function) ----------
WEIGHTS = {"skills": 0.35, "experience": 0.25, "projects": 0.20, "responsibilities": 0.15, "education": 0.05}

def skills_subscore(skills_items) -> float:
    if not skills_items:
        return 0.0
    points = {"strong": 1.0, "partial": 0.5, "missing": 0.0}
    total = sum(points[i.status] for i in skills_items)
    return round((total / len(skills_items)) * 10, 2)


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
