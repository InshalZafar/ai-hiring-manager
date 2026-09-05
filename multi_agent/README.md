# Agentic ATS (v1 — CLI)

Local agentic ATS that compares a resume against a hardcoded Job Description using LangChain + LangGraph + Ollama.

## Requirements
- Python 3.10+
- Ollama running locally with these models pulled:
  - `ollama pull qwen2.5:7b` (extraction agents)
  - `ollama pull qwen3:8b` (reviewer agent)
- `pip install -r requirements.txt`

## Run
```
python main.py
```
The Job Description is shown automatically on every menu screen (hardcoded in `utils.py`).
Choose option 1 and give a path to a `.pdf`, `.docx`, or `.txt` resume.

## Files
| File | Purpose |
|---|---|
| `agents.py` | All LLM agents (Pydantic schemas + LCEL chains: `prompt \| llm.with_structured_output(Schema)`) |
| `graph.py` | LangGraph state + node wiring + PASS/FAIL routing + parallel branches |
| `utils.py` | Non-LLM code: resume parsing, deterministic scoring formula, gap analysis, hardcoded JD |
| `main.py` | CLI (Rich) — shows JD, runs graph, prints candidate + interviewer dashboards |

## What each agent does
1. **JD Analyzer** — extracts required/preferred skills, responsibilities, experience & education requirement from the hardcoded JD.
2. **Resume Analyzer** — extracts candidate profile (name, education, skills, experience, projects, certs) — extraction only, no judgment.
3. **Skills Agent** — classifies every JD skill as strong / partial / missing against the resume, with a one-line evidence note per skill.
4. **Evidence Agent** — scores experience, projects, and responsibility-match together (0–10 each) with evidence — merged into one agent to save a round trip, since all three are "does resume evidence support the JD claim."
5. **Education Agent** — scores degree/field/cert relevance against the JD requirement (not institution prestige).
6. **Reviewer Agent** — a second, stronger model (`qwen3:8b`) checks whether the score is consistent with the evidence; routes PASS → interview stage, or FAIL → retry scoring (capped at 2 retries).
7. **Candidate Prep Agent** — turns skill gaps + weak evidence into a prioritized "what to study" plan (high/medium priority + topics to revise).
8. **Candidate Question Agent** — generates practice interview questions from the candidate's own resume content and gaps.
9. **Interviewer Question Agent** — generates verification questions for the interviewer, each with expected concepts and red flags, to test whether claimed experience is genuine.

Note: **Gap Analysis**, **Matching**, and **Final Scoring** are NOT agents — they are plain deterministic Python functions in `utils.py`. Only judgment tasks (classification, evidence scoring, review, question generation) use an LLM. This is what keeps the final score reproducible instead of randomly drifting between runs.

## What the CLI dashboard shows
- **Result panel** — candidate name, overall score /10, ATS %, recommendation
- **Score breakdown table** — skills / experience / projects / responsibilities / education
- **Skill gap lines** — strong (green), partial (yellow), missing (red)
- **Candidate Dashboard** — high/medium priority focus areas, topics to revise, and practice questions tagged by difficulty — this directly answers "which section should the candidate work on more"
- **Interviewer Dashboard** — verification questions with expected concepts and red flags per question — this answers "what should be asked more explicitly, and how to probe the missing/weak areas"

## Converting this to a frontend (v2 path)
The graph and agents don't change — only the entry point does.

1. **Wrap the graph in FastAPI** — one `POST /analyze` endpoint that accepts an uploaded resume file, calls `app.invoke(...)` (same `build_graph()` from `graph.py`), and returns the final `ATSState` as JSON.
2. **Add PostgreSQL** — persist each run's `scores`, `gaps`, `candidate_prep`, `candidate_questions`, `interviewer_questions` so history isn't lost between runs (needed once you have more than one candidate).
3. **Build the dashboard in Next.js + Tailwind** — call `/analyze`, render the same sections the CLI prints now: Overview, Score Breakdown, Skills (matched/partial/missing), Candidate view (priority areas + practice questions), Interviewer view (questions + red flags).
4. **No agent code changes needed** — `agents.py` and `graph.py` are UI-agnostic by design; only `main.py` gets replaced by `api/routes.py`, and the Rich printing in `print_result()` gets replaced by JSON serialization of the same `ATSState` dict.

Do this only after the CLI version scores reliably on a handful of test resumes — validate the core before adding a UI on top of it.
