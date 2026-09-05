# Hire Loop — AI Hiring Manager Assistant

End-to-end hiring manager tool: create jobs with a real (not hardcoded) JD,
bulk-upload a ZIP of 20–100 resumes, screen every candidate against that
job's actual description via the existing LangGraph pipeline, rank them,
open any candidate to see grounded evidence for their score, and generate
interview questions.

## What changed vs. the earlier version

- **JD is dynamic per job** — `multi_agent/graph.py`'s `jd_analyzer` node now
  reads the job description passed in from state instead of the hardcoded
  `utils.JOB_DESCRIPTION`. This was the critical bug: every job used to get
  screened against the same demo JD regardless of what you typed in.
- **ZIP upload actually works** — `resume_processing.unpack_zip()` extracts
  every PDF/DOCX/TXT inside and queues each as its own candidate.
- **Bulk processing runs in the background** — upload returns immediately;
  each resume is screened as a FastAPI `BackgroundTasks` job, so 100 resumes
  don't block the request. `GET /jobs/{id}/status` reports progress and the
  frontend polls it.
- **Interview questions reuse the real agents** — `interview_generator.py`
  no longer reimplements a shallow bank/random heuristic. The graph already
  runs `candidate_questions_agent` / `interviewer_questions_agent` during
  screening, so the result is cached on the `Application` row and questions
  come back instantly with no extra LLM calls.
- **New endpoints**: `DELETE /jobs/{id}`, `GET /jobs/{id}/status`,
  `GET /dashboard`.
- **Supabase-ready**: Postgres via `SUPABASE_DB_URL`, resume files via
  Supabase Storage — both fall back to local SQLite/disk automatically if
  unset, so it still runs with zero cloud setup.
- **Frontend built out**: Dashboard, Jobs (create/delete), Job Details
  (drag-drop upload, live progress, Top 5 / Top 20 / All), Candidate Details
  (score breakdown, matched/missing skills with evidence quotes, status
  dropdown, interview question generation).

## Setup

### Backend
```bash
cd backend
pip install -r requirements.txt --break-system-packages   # or use a venv
cp .env.example .env   # fill in Supabase values, or leave unset for local SQLite
uvicorn app.main:app --reload --port 8000
```

Pull the Ollama models it uses if you haven't:
```bash
ollama pull qwen2.5:7b
ollama pull qwen3:8b
```

### Frontend
```bash
cd frontend
npm install
echo "NEXT_PUBLIC_API_URL=http://localhost:8000" > .env.local
npm run dev
```
Open `http://localhost:3000`.

### Supabase (optional but recommended)
1. Create a project at supabase.com.
2. Settings → Database → Connection string → "Session pooler" → put it in
   `SUPABASE_DB_URL`.
3. Create a Storage bucket named `resumes` (or set `SUPABASE_BUCKET`).
   Settings → API → put the project URL and **service role** key into
   `SUPABASE_URL` / `SUPABASE_SERVICE_KEY`.
4. Tables are created automatically on first run (`init_db()`).

### Quick smoke test without a real LLM
```bash
TEST_MODE=1 uvicorn app.main:app --reload --port 8000
```
Bypasses Ollama calls and returns fixed dummy scores — useful for checking
the frontend/backend wiring before your models are pulled.

## Which Ollama model to use

Given what you've got pulled (`qwen3:8b`, `qwen2.5:7b`, `llama3.1:8b`,
`qwen2.5:3b`, smaller ones), for **this specific job** — structured
extraction (Pydantic schema) across a batch of 20–100 resumes — here's the
actual trade-off:

- **`qwen2.5:7b` for the extraction agents** (`llm_extract`: jd_analyzer,
  resume_analyzer, skills, evidence, education, question generation) is the
  right default. It's the most reliable of the pulled models at strict
  structured-output/JSON-schema following at this size, and it's meaningfully
  faster than 8b — that matters a lot once you're running it 5–6 times per
  resume × 100 resumes.
- **`qwen3:8b` for the reviewer agent only** (already how it's set up) makes
  sense — that node does consistency-checking reasoning across the other
  agents' outputs, not extraction, and 8b's extra reasoning headroom is worth
  the slower call for a single node per candidate rather than five.
- **Don't drop to `qwen2.5:3b`** for extraction unless you're desperate for
  speed — smaller models are noticeably less reliable at obeying strict
  Pydantic schemas, and a malformed skills/evidence extraction silently
  produces a wrong score with no error, which is worse than a slow one.
- **`llama3.1:8b`** is a reasonable alternative to `qwen3:8b` for the
  reviewer if you want to compare, but I'd keep Qwen for the extraction
  agents specifically — Qwen's instruction-tuned variants tend to be more
  consistent at structured output than Llama at comparable size.

So: keep the current split (`qwen2.5:7b` / `qwen3:8b`), don't change it for
now. If 100-resume batches feel too slow once you're testing for real, the
first thing to try is running extraction calls concurrently (the FastAPI
background task processes candidates one at a time right now) rather than
downgrading the model — that'll get you more speed without losing accuracy.
