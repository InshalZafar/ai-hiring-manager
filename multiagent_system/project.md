Agentic ATS & Interview Intelligence System
1. Project Overview

A local Agentic ATS system that compares a candidate's resume with a predefined Job Description.

Input
Hardcoded Job Description
Candidate Resume: PDF, DOCX, or TXT
Output
Overall relevance score: 0–10
ATS match percentage
Matched skills
Partial skills
Missing skills
Experience relevance
Project relevance
Responsibility match
Education match
Skill gaps
Candidate interview preparation
Candidate-specific questions
Interviewer questions
Interviewer guide
Candidate profile dashboard
2. Technology Stack
Python
LangChain
LangGraph
Ollama
Qwen local model
FAISS
PyMuPDF
python-docx
Rich
FastAPI
PostgreSQL
Next.js
Tailwind CSS
Docker
LLM
Ollama
└── Qwen 2.5 3B

Use a larger local model later if hardware allows.

3. Overall Architecture
                    USER
                     |
             +-------+-------+
             |               |
            CLI          Dashboard
             |               |
             +-------+-------+
                     |
                  FastAPI
                     |
                 LangGraph
                     |
        +------------+------------+
        |                         |
   Job Description             Resume
        |                         |
        v                         v
   JD Analyzer              Resume Analyzer
        |                         |
        +------------+------------+
                     |
          +----------+----------+
          |          |          |
        Skills   Experience   Projects
          |          |          |
       Education  Responsibilities
          |          |          |
          +----------+----------+
                     |
                     v
               Gap Analysis
                     |
                     v
                  Matching
                     |
                     v
                  Scoring
                     |
                     v
                  Reviewer
                 /        \
              FAIL        PASS
               |            |
            Recheck      Interview
                            |
                 +----------+----------+
                 |                     |
             Candidate             Interviewer
               Branch                Branch
                 |                     |
             Preparation            Questions
             Questions               Guide
                 |                     |
                 +----------+----------+
                            |
                          Results
                            |
                    PostgreSQL
                            |
                        Dashboard
4. LangGraph Workflow
Main Graph
START
  ↓
JD Analyzer
  ↓
Resume Analyzer
  ↓
Parallel Analysis
  ↓
Gap Analysis
  ↓
Matching
  ↓
Scoring
  ↓
Reviewer
  ↓
Conditional Routing
  ├── FAIL → Re-evaluation
  └── PASS → Interview System
  ↓
END
5. Agents
5.1 JD Analyzer

Extracts:

Required skills
Preferred skills
Responsibilities
Experience requirements
Education requirements
Tools/technologies
Important keywords

Output:

required_skills
preferred_skills
responsibilities
experience
education
5.2 Resume Analyzer

Extracts:

Candidate name
Education
Skills
Experience
Projects
Certifications
Achievements

It should extract information, not calculate the final score.

5.3 Skills Agent

Compares JD skills with resume skills.

Classifies them as:

Strong Match
Partial Match
Missing

Also separates:

Required
Preferred
5.4 Experience Agent

Checks:

Relevant roles
Experience level
Technical responsibilities
Industry relevance
Similarity to the target role

Output:

experience_score
evidence
strengths
gaps
5.5 Project Agent

Checks:

Project relevance
Technologies used
Similarity to JD
Technical depth
Evidence of implementation
5.6 Responsibility Agent

Compares:

JD Responsibilities
        vs
Resume Experience + Projects

Focus on semantic similarity, not only exact keywords.

5.7 Education Agent

Checks:

Degree
Field
Education requirements
Certifications
6. Parallel Execution

After resume analysis, these agents can run independently:

              Resume
                 |
       +---------+---------+
       |         |         |
     Skills   Experience  Projects
       |         |         |
   Education  Responsibilities
       |         |         |
       +---------+---------+
                 |
                 v
           Combined Results

This is one of the main reasons to use LangGraph.

7. Gap Analysis

Identifies:

Strong Areas

Skills clearly supported by the resume.

Weak Areas

Skills or requirements with limited evidence.

Missing Areas

Requirements not found in the resume.

Example:

Strong:
Python
LangChain
RAG

Weak:
LangGraph

Missing:
AWS
SQL
Git
8. Matching

Combines the results from all analysis nodes.

Example:

Skills:             8.7
Experience:         7.5
Projects:           9.2
Responsibilities:   8.8
Education:          8.0

The matching layer should also provide evidence for important decisions.

9. Scoring

Final scoring should be deterministic, not randomly generated by the LLM.

Example weights:

Skills              35%
Experience          25%
Projects            20%
Responsibilities    15%
Education            5%

Formula:

Final Score =
Skills × 0.35
+ Experience × 0.25
+ Projects × 0.20
+ Responsibilities × 0.15
+ Education × 0.05

Example:

8.5 / 10
85%
10. Reviewer Agent

Checks whether:

Analysis is consistent
Score matches evidence
Missing required skills were considered
Important requirements were not ignored
LLM outputs contain obvious errors

Routing:

Reviewer
   |
   +-- PASS → Continue
   |
   +-- FAIL → Re-evaluate

Keep the retry count limited.

11. Interview System

After ATS analysis:

                ATS Result
                    |
          +---------+---------+
          |                   |
      Candidate           Interviewer
          |                   |
   Preparation Agent     Question Agent
          |                   |
   Question Generation    Interview Guide

Both branches can run in parallel.

12. Candidate Preparation Agent

Uses:

JD
+
Resume
+
Skill Gaps
+
Weak Areas

Produces:

Topics to revise
High-priority skills
Important concepts
Project preparation
Likely technical questions
Areas needing improvement

Example:

HIGH PRIORITY
1. LangGraph
2. RAG Architecture
3. SQL

MEDIUM
4. Docker
5. AWS
13. Candidate Question Agent

Questions should be based on the actual resume and JD.

Example:

Explain the RAG system mentioned in your resume.

Why did you use LangGraph?

Why did you choose FAISS?

How did you handle document chunking?

How would you evaluate retrieval quality?

Difficulty:

Easy
Medium
Hard
14. Interviewer Question Agent

Generates questions that help verify the candidate's claims.

Example:

Candidate claims:
Built a multi-agent RAG system.

Question:
Why did you use multiple agents instead
of a single-agent architecture?

Each question can include:

Reason
What to evaluate
Expected concepts
Follow-up
15. Interviewer Guide

For each question:

Question

Expected Concepts

Strong Answer Indicators

Red Flags

Follow-up Question

Example:

Question:
Explain your RAG architecture.

Expected:
- Chunking
- Embeddings
- Vector search
- Retrieval
- Generation

Red Flags:
- Cannot explain retrieval
- Confuses RAG with fine-tuning
16. Ollama + LangChain

Use Ollama for local inference.

from langchain_ollama import ChatOllama

llm = ChatOllama(
    model="qwen2.5:3b",
    temperature=0
)

Use structured output for important agent results.

The system should avoid sending resume data to external LLM APIs.

17. Semantic Matching

Optional but useful.

Use local embeddings for cases where exact keywords are different.

Example:

JD:
Build retrieval augmented generation pipelines.

Resume:
Developed a document Q&A system using LangChain and FAISS.

Keyword matching may miss this.

Semantic similarity can identify the relationship.

Ollama Embeddings
       ↓
FAISS
       ↓
Semantic Similarity
18. CLI

The first version should be CLI-based.

========================================
       AGENTIC ATS SYSTEM
========================================

1. Analyze Resume
2. View Job Description
3. Candidate Preparation
4. Interviewer Mode
5. Exit

During analysis:

JD Analyzer              ✓
Resume Analyzer          ✓
Skills Agent             ✓
Experience Agent         ✓
Project Agent            ✓
Education Agent          ✓
Responsibility Agent     ✓
Gap Analysis             ✓
Matching                 ✓
Scoring                  ✓
Reviewer                 ✓

Use Rich for clean terminal output.

19. CLI Result
========================================
              ATS RESULT
========================================

Candidate: John Doe

Overall Match: 8.5 / 10
ATS Score:     85%

Skills:             8.7
Experience:         7.5
Projects:           9.2
Responsibilities:   8.8
Education:          8.0

Strong Skills:
- Python
- LangChain
- RAG
- FastAPI

Partial:
- LangGraph

Missing:
- AWS
- SQL

Recommendation:
Strong Match
20. Dashboard

The dashboard is the visual layer of the same ATS system.

Main Pages
Overview
Profile
ATS Analysis
Skills
Experience
Projects
Skill Gaps
Interview Preparation
Interview Questions
Interviewer Mode
Overview
Candidate Name

Target Role

Overall Match
8.5 / 10

ATS Score
85%

Recommendation
Strong Match
Profile
Candidate

Education
Experience
Skills
Projects
Certifications
Score Breakdown
Skills              8.7
Experience          7.5
Projects            9.2
Responsibilities    8.8
Education            8.0

Use progress bars or simple charts.

Skills
MATCHED

Python
LangChain
RAG
FastAPI

PARTIAL

LangGraph

MISSING

AWS
SQL
Git
Job vs Candidate
Requirement        Status

Python             Strong
LangChain          Strong
LangGraph          Partial
RAG                Strong
FastAPI             Strong
SQL                Missing
AWS                Missing
Docker             Strong
Skill Gap Page

Show:

High Priority
Medium Priority
Low Priority

For each gap:

Skill
Why it matters
JD requirement
Candidate evidence
Recommended preparation
21. Dashboard Interview Section
Candidate View
Interview Readiness

76%

High Priority:
- LangGraph
- SQL
- RAG Architecture

Preparation
Questions
Weak Areas
Interviewer View
Candidate Score: 8.5/10

Strengths:
- RAG
- Python
- LangChain

Gaps:
- SQL
- AWS

Recommended Questions:
1. Explain your RAG system.
2. Why LangGraph?
3. How would you deploy it?
4. Explain your weakest technical area.
22. Evidence-Based Analysis

Important scores should have evidence.

Example:

Skills Score: 8.5/10

Matched:
Python
LangChain
RAG

Missing:
AWS

Evidence:
Candidate used LangChain and RAG in
the listed AI project.

This makes the system easier to validate.

23. Shared LangGraph State

Keep the state simple.

class ATSState(TypedDict):
    job_description: str
    resume_text: str

    job_requirements: dict
    candidate_profile: dict

    skills: dict
    experience: dict
    projects: dict
    education: dict
    responsibilities: dict

    gaps: dict
    matching: dict
    scores: dict

    review: dict

    candidate_prep: dict
    candidate_questions: list

    interviewer_questions: list
    interviewer_guide: dict
24. Project Structure
agentic_ats/
│
├── main.py
│
├── config/
│   └── settings.py
│
├── data/
│   └── job_description.py
│
├── models/
│   └── schemas.py
│
├── agents/
│   ├── jd_analyzer.py
│   ├── resume_analyzer.py
│   ├── skills.py
│   ├── experience.py
│   ├── projects.py
│   ├── education.py
│   ├── responsibilities.py
│   ├── gap_analysis.py
│   ├── matching.py
│   ├── reviewer.py
│   └── interview.py
│
├── graph/
│   └── ats_graph.py
│
├── parsers/
│   ├── pdf.py
│   └── docx.py
│
├── services/
│   └── scoring.py
│
├── cli/
│   └── interface.py
│
├── api/
│   └── routes.py
│
└── dashboard/
25. Database

Add PostgreSQL when the dashboard is introduced.

Main entities:

Candidates
Resumes
Job Descriptions
Skills
Experience
Projects
Evaluations
Skill Gaps
Interview Questions
Interview Sessions

Evaluation can contain:

skills_score
experience_score
project_score
responsibility_score
education_score
overall_score
recommendation
26. API

FastAPI can expose:

POST /analyze-resume

GET /candidate/{id}

GET /candidate/{id}/analysis

GET /candidate/{id}/skills

GET /candidate/{id}/projects

GET /candidate/{id}/gaps

GET /candidate/{id}/interview
27. Development Plan
Phase 1
CLI
+
Hardcoded JD
+
Resume input
Phase 2
Ollama
+
LangChain
Phase 3
JD Analyzer
+
Resume Analyzer
Phase 4
Parallel Agents
Phase 5
Gap Analysis
+
Matching
+
Scoring
+
Reviewer
Phase 6
Candidate Interview
+
Interviewer System
Phase 7
PostgreSQL
Phase 8
FastAPI
Phase 9
Dashboard
Phase 10
Interview Evaluation
+
Multiple JDs
+
Candidate Comparison
28. Future Features

Possible V2 features:

Resume improvement suggestions
Resume rewriting
Multiple JDs
Candidate comparison
Job recommendation
Interview answer evaluation
Interview history
Candidate progress tracking
Human approval/rejection
Resume version comparison
Recruiter chat
29. Core Design Rules
LangChain
→ LLM interaction, prompts, structured outputs, embeddings

LangGraph
→ State, workflow, parallelism, routing, retries

Ollama
→ Local LLM inference

Python
→ Scoring, calculations, validation

FAISS
→ Local semantic search

FastAPI
→ Backend/API

PostgreSQL
→ Persistent data

Next.js
→ Dashboard

Do not make every component a fully autonomous agent.

Use:

Specialized LLM Nodes
+
Deterministic Python Logic
+
LangGraph Orchestration

This keeps the system fast, easier to debug, and easier to explain.

30. Final V1

The first working version should simply achieve:

Job Description
      ↓
Resume
      ↓
JD Analysis
      ↓
Resume Analysis
      ↓
Parallel Skill / Experience / Project /
Education / Responsibility Analysis
      ↓
Gap Analysis
      ↓
Matching
      ↓
Score /10
      ↓
Reviewer
      ↓
Candidate Preparation
+
Interviewer Questions
      ↓
CLI Result

Then the same results can be connected to:

PostgreSQL
    ↓
FastAPI
    ↓
Dashboard