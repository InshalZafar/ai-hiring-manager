# Hire Loop — AI Hiring Manager Assistant

An end-to-end AI hiring tool: a manager creates a job with a real job
description, bulk-uploads a ZIP of 20–100 resumes, every resume is screened
against that job's actual JD by a multi-agent LLM pipeline, candidates are
ranked, and the manager can drill into any candidate for evidence-backed
scoring and auto-generated interview questions.

---

## Project Overview — STAR

### Situation
Manual resume screening doesn't scale. A hiring manager with 50–100
applicants per role either skims resumes for a few seconds each (missing
strong candidates and passing weak ones through), or spends hours doing it
properly. Most "AI resume screener" side-projects also cheat: they hardcode
a single demo job description, so every resume — regardless of the actual
role — gets scored against the same fixed rubric. That makes the tool
useless for more than one demo run.

### Task
Build a tool that behaves like a real hiring workflow, not a demo:
- The job description must be **whatever the manager actually typed for
  that job**, not a fixed one.
- It must handle a **realistic batch size** (20–100 resumes in one ZIP), not
  just a single uploaded file.
- Scoring must be **evidence-based and explainable** — a manager should be
  able to see *why* a candidate scored what they did (matched skills,
  missing skills, evidence quotes), not just a bare number.
- It must produce something actionable beyond a ranked list: **interview
  questions** for both the candidate and the interviewer, grounded in that
  candidate's actual resume and gaps.
- It should run **entirely free/local** by default (Ollama), while staying
  swappable to hosted APIs (OpenRouter, Gemini) without touching agent
  logic.

### Action
1. **Designed the scoring pipeline as a multi-agent LangGraph workflow**
   (`multi_agent/`) instead of one big prompt — each agent has one job
   (extract JD requirements, extract resume profile, classify skills, score
   evidence, score education, review consistency, generate questions), so
   failures are isolated and each step is independently testable.
2. **Made the JD dynamic per job** — the `jd_analyzer` node reads the job
   description from pipeline state (the real JD the manager typed) instead
   of a hardcoded constant. This was the single most important fix, since
   without it every job was silently being screened against the same demo
   JD regardless of what was entered.
3. **Kept judgment and arithmetic separate** — skill classification,
   evidence scoring, and question generation are LLM agents; the actual
   score formula, gap analysis, and skill matching are plain deterministic
   Python (`utils.py`). This keeps the final score reproducible between runs
   instead of drifting because the LLM "feels" like giving a different
   number each time.
4. **Added a self-review/retry loop** — a second, stronger model checks
   whether the assigned score is consistent with the extracted evidence and
   can send it back for one bounded retry (max 2), catching cases where the
   first model over- or under-scored relative to its own findings.
5. **Built bulk ZIP intake with background processing** — `unpack_zip()`
   extracts every PDF/DOCX/TXT inside a ZIP and queues each as its own
   candidate; each resume runs as a FastAPI `BackgroundTasks` job so
   uploading 100 resumes returns immediately instead of blocking the
   request, with `GET /jobs/{id}/status` for the frontend to poll live
   progress.
6. **Generated interview questions on demand** — screening stops once the
   score is reviewed, so batches aren't slowed down by questions nobody has
   asked for. "Generate questions" on a candidate runs the interviewer
   question agent in the background; the result is saved on the
   `Application` row, so opening the profile later needs no new LLM calls.
7. **Made storage and the LLM provider both swappable via env vars, with
   zero-setup fallback** — Postgres/Supabase Storage if configured,
   otherwise local SQLite/disk; Ollama by default, or OpenRouter/Gemini by
   setting `LLM_PROVIDER` — so the project runs out of the box with nothing
   but Ollama pulled, but scales to hosted infra without code changes.
8. **Built the frontend around one visual language** — a ScoreRing that
   animates in on every score everywhere it appears (dashboard, job list,
   candidate profile), Top 5 / Top 20 / All filtering on every job, and a
   drill-down from ranked list → full candidate dashboard with matched/
   missing skills and evidence quotes.

### Result
A working local-first hiring assistant where:
- Creating a job with a real JD and dropping in a ZIP of 20–100 resumes
  produces a ranked, explainable shortlist without any manual screening.
- Every score is traceable to specific evidence, not a black-box number.
- Interview prep (for both sides) is generated for free, from the same
  pipeline run that produced the score — no extra cost or latency.
- The whole thing runs for $0 on a laptop with Ollama, and can be pointed at
  Supabase + a hosted LLM with only environment variable changes for
  production use.

---

## What Changed vs. the Earlier Version
A concrete before/after, for anyone reviewing the diff or the commit history:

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
- **Interview questions are generated on demand** — "Generate questions" on a
  candidate runs `interviewer_questions_agent` in the background, the page
  polls for the result, and it's saved on the `Application` row for next time.
- **New endpoints**: `DELETE /jobs/{id}`, `GET /jobs/{id}/status`, `GET /dashboard`.
- **Supabase-ready**: Postgres via `SUPABASE_DB_URL`, resume files via
  Supabase Storage — both fall back to local SQLite/disk automatically if
  unset, so it still runs with zero cloud setup.
- **Frontend built out**: Dashboard, Jobs (create/delete), Job Details
  (drag-drop upload, live progress, Top 5 / Top 20 / All), Candidate
  Details (score breakdown, matched/missing skills with evidence quotes,
  status dropdown, interview question generation).

---

## Architecture at a Glance

```
┌─────────────┐      ZIP / files       ┌──────────────────┐
│  Next.js    │ ─────────────────────► │  FastAPI backend  │
│  Frontend   │ ◄───────────────────── │  (jobs, candidates)│
└─────────────┘   JSON (jobs, scores)  └─────────┬─────────┘
                                                  │ invokes per resume
                                                  ▼
                                     ┌────────────────────────┐
                                     │  LangGraph multi-agent  │
                                     │  screening pipeline     │
                                     │  (multi_agent/)         │
                                     └───────────┬─────────────┘
                                                  │ LLM calls
                                                  ▼
                                Ollama (local, default)  /  OpenRouter  /  Gemini
```

Storage: SQLite + local disk by default → Postgres (Supabase) + Supabase
Storage when `SUPABASE_*` env vars are set. Same code path either way.

---

## Module-by-Module Breakdown

### 1. `multi_agent/` — the screening brain
The actual intelligence of the product. A LangGraph state machine that takes
`{resume_text, job_description}` and produces a full scored, explained,
interview-ready result.

| File | Role |
|---|---|
| `agents.py` | Every LLM agent as a Pydantic-schema LCEL chain (`prompt \| llm.with_structured_output(Schema)`). Also owns the LLM provider switch (Ollama / OpenRouter / Gemini). |
| `graph.py` | The LangGraph itself — state shape (`ATSState`), node wiring, parallel branches, PASS/FAIL routing with bounded retries. |
| `utils.py` | Everything that must be deterministic: resume parsing, the score formula, gap analysis, skill matching. Never an LLM call. |
| `question_bank.py` | Fallback/seed question bank used when generating candidate/interviewer questions. |
| `dashboard.py` | Original CLI dashboard rendering (Rich) — kept for local single-resume testing outside the web app. |
| `main.py` | Standalone CLI entry point — run one resume through the pipeline without the web stack, useful for debugging agent output directly. |
| `workspace/` | Sample per-candidate output artifacts (dashboard.html, report.txt) generated during development/testing. |

**Agent pipeline, in order:**
1. **JD Analyzer** — extracts required/preferred skills, responsibilities, experience & education requirement from the *actual* job description passed in.
2. **Resume Analyzer** — extracts the candidate profile (education, skills, experience, projects, certifications) — pure extraction, no judgment yet.
3. **Skills Agent** — classifies every JD skill as strong / partial / missing against the resume, with a one-line evidence note per skill.
4. **Evidence Agent** — scores experience, projects, and responsibility-match together (0–10 each), each with a supporting evidence quote.
5. **Education Agent** — scores degree/field/certification relevance against the JD's actual requirement (not institution prestige).
6. **Reviewer Agent** (stronger model) — checks the score against the evidence for consistency; routes PASS → done (or on to the question agents in the full graph), or FAIL → bounded retry of scoring.
7. **Candidate Prep Agent** — turns gaps + weak evidence into a prioritized "what to study" plan. Full graph only; the web app does not run it.
8. **Candidate Question Agent** — generates practice interview questions from the candidate's own resume and gaps. Full graph only; the web app does not run it.
9. **Interviewer Question Agent** — generates verification questions (with expected concepts and red flags) so the interviewer can probe claimed-but-unverified experience.

### 2. `backend/` — API, persistence, orchestration
FastAPI service that owns jobs, candidates, applications, and drives the
multi-agent pipeline per resume.

| File | Role |
|---|---|
| `app/main.py` | FastAPI app setup, CORS, router mounting. |
| `app/routers/jobs.py` | All REST endpoints — job CRUD, resume/ZIP upload, candidate listing (top5/top20/all), status polling, candidate detail, status updates, dashboard stats. |
| `app/services/resume_processing.py` | Text extraction from PDF/DOCX/TXT, ZIP unpacking into individual candidate files. |
| `app/services/analysis.py` | Wraps a call into `multi_agent`'s graph for one resume + one job description, maps result into the DB schema. |
| `app/services/interview_generator.py` | Generates interview questions on demand in the background and saves them (no extra LLM calls at read time). |
| `app/services/storage.py` | File storage abstraction — local disk by default, Supabase Storage when configured. |
| `app/database.py` | SQLAlchemy models (`Job`, `Candidate`, `Application`) + `init_db()`, SQLite by default / Postgres via `SUPABASE_DB_URL`. |
| `app/models.py` | Pydantic request/response schemas (`JobCreate`, `JobWithStats`, `CandidateSummary`, `ApplicationRead`, `ScoreBreakdown`, `BatchStatus`, `DashboardStats`, etc.). |
| `app/logging_setup.py` | Logging configuration. |

**Key endpoints:**
- `POST /jobs` — create a job with a real title + description.
- `POST /jobs/{id}/upload` — upload a ZIP or individual resumes; returns immediately, queues background screening.
- `GET /jobs/{id}/status` — live batch progress (queued/processing/done/failed per candidate) for polling.
- `GET /jobs/{id}/candidates?scope=top5|top20|all` — ranked candidate list.
- `GET /candidates/{id}` — full candidate detail: score breakdown, matched/missing skills with evidence.
- `POST /candidates/{id}/questions` — start generating interview questions; `GET` the same path for status and result.
- `PATCH /candidates/{id}/status` — move a candidate through a hiring status pipeline.
- `DELETE /jobs/{id}` — remove a job and its candidates.
- `GET /dashboard` — aggregate stats across all jobs.

Batch screening concurrency is controlled by the `MAX_CONCURRENT_SCREENINGS`
env var (default 4) — resumes in a batch are screened in parallel up to
this limit instead of strictly one at a time.

### 3. `frontend/` — the manager-facing product
Next.js (App Router) + TypeScript, built around one consistent visual
system rather than default component styling.

| File | Role |
|---|---|
| `src/app/page.tsx` | Dashboard — aggregate stats across jobs (total candidates, screened, top score, etc.). |
| `src/app/jobs/page.tsx` | Job list — create/delete jobs. |
| `src/app/jobs/[id]/page.tsx` | Job detail — drag-drop ZIP/file upload, live per-candidate screening progress, Top 5 / Top 20 / All candidate ranking, click-through to profile. |
| `src/app/candidates/[id]/page.tsx` | Candidate profile — score breakdown, matched/missing skills with evidence quotes, status control, interview question view. |
| `src/components/ScoreRing.tsx` | The signature UI element — an animated SVG ring (not a bar or bare number) used consistently from dashboard to candidate detail. |
| `src/components/StatusBadge.tsx` | Hiring-status pill (e.g. screening, shortlisted, rejected, hired). |
| `src/components/NavSidebar.tsx` | App navigation. |
| `src/lib/api.ts` | Typed fetch wrappers for every backend endpoint. |
| `src/lib/types.ts` | Shared TypeScript types mirroring the backend's Pydantic schemas. |
| `src/app/globals.css` | Design tokens (CSS variables for color/spacing), base styles. |

### 4. Root-level
| File | Role |
|---|---|
| `test_resume_processing.py` | Tests for text extraction / ZIP unpacking. |

---

## Setup

### Backend
```bash
cd backend
pip install -r requirements.txt --break-system-packages   # or use a venv
cp .env.example .env   # fill in Supabase values, or leave unset for local SQLite
uvicorn app.main:app --reload --port 8000
```

Pull the Ollama models it uses by default:
```bash
ollama pull qwen2.5:7b   # extraction agents
ollama pull qwen3:8b     # reviewer agent
```

### Frontend
```bash
cd frontend
npm install
echo "NEXT_PUBLIC_API_URL=http://localhost:8000" > .env.local
npm run dev
```
Open `http://localhost:3000`.

### Supabase (optional, for production-style persistence)
1. Create a project at supabase.com.
2. Settings → Database → Connection string → "Session pooler" → put it in `SUPABASE_DB_URL`.
3. Create a Storage bucket named `resumes` (or set `SUPABASE_BUCKET`). Settings → API → put the project URL and **service role** key into `SUPABASE_URL` / `SUPABASE_SERVICE_KEY`.
4. Tables are created automatically on first run (`init_db()`).

### Swapping the LLM provider
Set in `backend/.env` (read by `multi_agent/agents.py`):
```bash
LLM_PROVIDER=ollama          # default — free, local, no rate limits
# or
LLM_PROVIDER=openrouter
OPENROUTER_API_KEY=...
OPENROUTER_MODEL=minimax/minimax-m3:free
# or point at Gemini's free tier via an OpenAI-compatible wrapper if you
# want faster hosted inference for demos.
```

### Quick smoke test without a real LLM
```bash
TEST_MODE=1 uvicorn app.main:app --reload --port 8000
```
Bypasses Ollama/API calls and returns fixed dummy scores — useful for
checking frontend/backend wiring before your models are pulled or your API
key is set.

### Which Ollama Model to Use
If you have multiple models pulled (`qwen3:8b`, `qwen2.5:7b`,
`llama3.1:8b`, `qwen2.5:3b`, etc.), here's the actual trade-off for this
specific job — structured extraction (Pydantic schema) across a batch of
20–100 resumes:

- **`qwen2.5:7b` for the extraction agents** (`jd_analyzer`,
  `resume_analyzer`, `skills`, `evidence`, `education`, question
  generation) is the right default. It's the most reliable of the common
  pulled models at strict structured-output/JSON-schema following at this
  size, and it's meaningfully faster than 8b models — that matters a lot
  once you're running it 5–6 times per resume × 100 resumes.
- **`qwen3:8b` for the reviewer agent only** (already how it's set up)
  makes sense — that node does consistency-checking reasoning across the
  other agents' outputs, not extraction, and 8b's extra reasoning headroom
  is worth the slower call for a single node per candidate rather than
  five.
- **Don't drop to `qwen2.5:3b` for extraction** unless you're desperate for
  speed — smaller models are noticeably less reliable at obeying strict
  Pydantic schemas, and a malformed skills/evidence extraction silently
  produces a wrong score with no error, which is worse than a slow one.
- **`llama3.1:8b` is a reasonable alternative to `qwen3:8b` for the
  reviewer** if you want to compare, but keep Qwen for the extraction
  agents specifically — Qwen's instruction-tuned variants tend to be more
  consistent at structured output than Llama at a comparable size.

So: keep the current split (`qwen2.5:7b` / `qwen3:8b`) — don't change it by
default. If 100-resume batches feel too slow once you're testing for real,
the first thing to try is running extraction calls concurrently (see
`MAX_CONCURRENT_SCREENINGS` below) rather than downgrading the model —
that gets you more speed without losing accuracy.

---

## Roadmap / Ideas for Further Improvement
- Auto-email the top 5 shortlisted candidates a templated message asking
  them to share their interview date/time availability — closes the loop
  between screening and scheduling without manual outreach.
- CSV/PDF export of Top 5 / Top 20 rankings for sharing outside the app.
- Side-by-side candidate comparison view (select 2–3 candidates).
- Model fallback chain (Ollama → hosted API) so a slow local machine doesn't
  block a live demo.
