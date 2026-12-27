"""All LLM agents. Each agent = ChatPromptTemplate | llm.with_structured_output(Schema) (LCEL)."""
import os
from langchain_core.prompts import ChatPromptTemplate
from pydantic import BaseModel, Field
from typing import Literal
from .question_bank import bank_questions_for
from .utils import skill_key

# Enable deterministic test mode to bypass LLM calls.
TEST_MODE = os.getenv("TEST_MODE", "0") == "1"

# ---------- Models per role (swap here only) ----------
# LLM_PROVIDER=ollama  (default) — local models via Ollama, nothing else to set.
# LLM_PROVIDER=openrouter — calls OpenRouter's OpenAI-compatible API instead,
# useful when you don't have Ollama running or want a hosted free-tier model.
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "ollama").lower()
MAX_RESUME_CHARS = None  # hosted models have large context windows

if LLM_PROVIDER == "openrouter":
    from langchain_openai import ChatOpenAI

    OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")
    OPENROUTER_MODEL = os.getenv("OPENROUTER_MODEL", "minimax/minimax-m3:free")
    # Optional: use a different (e.g. stronger) free model just for the
    # reviewer node. Falls back to OPENROUTER_MODEL if unset.
    OPENROUTER_REVIEW_MODEL = os.getenv("OPENROUTER_REVIEW_MODEL", OPENROUTER_MODEL)

    if not OPENROUTER_API_KEY and not TEST_MODE:
        raise RuntimeError(
            "LLM_PROVIDER=openrouter but OPENROUTER_API_KEY is not set. "
            "Get a key at https://openrouter.ai/keys and put it in your .env."
        )

    def _openrouter_llm(model: str):
        return ChatOpenAI(
            model=model,
            api_key=OPENROUTER_API_KEY,
            base_url="https://openrouter.ai/api/v1",
            temperature=0,
        )

    llm_extract = _openrouter_llm(OPENROUTER_MODEL)
    llm_review = _openrouter_llm(OPENROUTER_REVIEW_MODEL)
else:
    from langchain_ollama import ChatOllama

    # Ollama silently cuts off input beyond num_ctx, and its usual default (4096
    # tokens) is too small for a long resume plus the extracted profile.
    NUM_CTX = int(os.getenv("OLLAMA_NUM_CTX", "8192"))
    # About 4 characters per token, leaving over half the window for the output
    MAX_RESUME_CHARS = int(NUM_CTX * 1.7)

    llm_extract = ChatOllama(model=os.getenv("OLLAMA_EXTRACT_MODEL", "qwen2.5:7b"), temperature=0, num_ctx=NUM_CTX)
    # reasoning=False: qwen3 otherwise "thinks" first, which made this step about
    # 5x slower on CPU without better verdicts in our checks.
    llm_review = ChatOllama(model=os.getenv("OLLAMA_REVIEW_MODEL", "qwen3:8b"), temperature=0, reasoning=False,
                            num_ctx=NUM_CTX)

# ---------- Schemas ----------
class JDRequirements(BaseModel):
    required_skills: list[str]
    preferred_skills: list[str]
    responsibilities: list[str]
    experience_years: str
    education: str

class CandidateProfile(BaseModel):
    name: str
    education: list[str]
    skills: list[str]
    experience: list[str]
    projects: list[str]
    certifications: list[str] = []

class SkillItem(BaseModel):
    skill: str
    status: Literal["strong", "partial", "missing"]
    evidence: str

class SkillsResult(BaseModel):
    items: list[SkillItem]

class EvidenceResult(BaseModel):
    """Covers experience + projects + responsibilities in one pass."""
    experience_score: float = Field(ge=0, le=10)
    project_score: float = Field(ge=0, le=10)
    responsibility_score: float = Field(ge=0, le=10)
    strengths: list[str]
    gaps: list[str]
    evidence: str

class EducationResult(BaseModel):
    score: float = Field(ge=0, le=10)
    evidence: str

class ReviewResult(BaseModel):
    passed: bool
    reason: str

class CandidatePrep(BaseModel):
    high_priority: list[str]
    medium_priority: list[str]
    topics_to_revise: list[str]

class InterviewQuestion(BaseModel):
    question: str
    difficulty: Literal["easy", "medium", "hard"]
    category: Literal["technical", "project", "gap", "behavioral"]
    expected_concepts: list[str]
    red_flags: list[str]

class QuestionSet(BaseModel):
    questions: list[InterviewQuestion]


# ---------- Agents (LCEL: prompt | structured llm) ----------
def jd_analyzer(jd_text: str) -> JDRequirements:
    if TEST_MODE:
        return JDRequirements(
            required_skills=[],
            preferred_skills=[],
            responsibilities=[],
            experience_years="2",
            education="",
        )
    prompt = ChatPromptTemplate.from_template(
        "Extract structured requirements from this job description.\n\nJD:\n{jd}"
    )
    chain = prompt | llm_extract.with_structured_output(JDRequirements)
    return chain.invoke({"jd": jd_text})


def resume_analyzer(resume_text: str) -> CandidateProfile:
    if TEST_MODE:
        return CandidateProfile(
            name="Test Candidate",
            education=[],
            skills=[],
            experience=[],
            projects=[],
            certifications=[],
        )
    prompt = ChatPromptTemplate.from_template(
        "Extract the candidate's profile from this resume text. Only extract facts present, do not invent.\n\nResume:\n{resume}"
    )
    chain = prompt | llm_extract.with_structured_output(CandidateProfile)
    return chain.invoke({"resume": resume_text})


def skills_agent(jd: JDRequirements, profile: CandidateProfile) -> SkillsResult:
    """Returns exactly one item per JD skill. The LLM sometimes omits skills,
    which would shrink the scoring denominator and inflate the score, so any
    omitted skill is asked about on its own and otherwise counted as missing."""
    if TEST_MODE:
        return SkillsResult(items=[])
    prompt = ChatPromptTemplate.from_template(
        "Compare required+preferred JD skills against candidate skills. "
        "Classify each JD skill as strong/partial/missing with one line of evidence.\n\n"
        "JD required: {req}\nJD preferred: {pref}\nCandidate skills: {cand}\nCandidate experience/projects: {exp}"
    )
    chain = prompt | llm_extract.with_structured_output(SkillsResult)

    def classify(required: list[str], preferred: list[str]) -> list[SkillItem]:
        return chain.invoke({"req": required, "pref": preferred, "cand": profile.skills,
                             "exp": profile.experience + profile.projects}).items

    jd_skills = {}  # normalized name -> JD spelling, de-duplicated, in JD order
    for skill in jd.required_skills + jd.preferred_skills:
        if skill.strip():
            jd_skills.setdefault(skill_key(skill), skill.strip())
    if not jd_skills:
        return SkillsResult(items=[])

    found = {}
    for item in classify(jd.required_skills, jd.preferred_skills):
        found.setdefault(skill_key(item.skill), item)

    items = []
    for key, skill in jd_skills.items():
        item = found.get(key)
        if item is None:
            # Only one skill is asked about, so the first item is its answer
            # even if the model worded the name differently.
            retry = classify([skill], [])
            item = retry[0] if retry else SkillItem(
                skill=skill, status="missing", evidence="No assessment returned; counted as missing.")
        items.append(item.model_copy(update={"skill": skill}))
    return SkillsResult(items=items)


def evidence_agent(jd: JDRequirements, profile: CandidateProfile) -> EvidenceResult:
    if TEST_MODE:
        return EvidenceResult(experience_score=0, project_score=0, responsibility_score=0,
                              strengths=[], gaps=[], evidence="")
    prompt = ChatPromptTemplate.from_template(
        "Score (0-10 each) how well the candidate's experience, projects, and responsibilities "
        "match the JD. Be strict and evidence-based, cite the actual resume line.\n\n"
        "JD responsibilities: {resp}\nJD experience requirement: {years}\n"
        "Candidate experience: {exp}\nCandidate projects: {proj}"
    )
    chain = prompt | llm_extract.with_structured_output(EvidenceResult)
    return chain.invoke({"resp": jd.responsibilities, "years": jd.experience_years,
                          "exp": profile.experience, "proj": profile.projects})


def education_agent(jd: JDRequirements, profile: CandidateProfile) -> EducationResult:
    if TEST_MODE:
        return EducationResult(score=0, evidence="")
    prompt = ChatPromptTemplate.from_template(
        "Score (0-10) candidate education/certifications against the JD requirement. "
        "Judge field relevance, not institution prestige.\n\n"
        "JD requirement: {req}\nCandidate education: {edu}\nCandidate certifications: {certs}"
    )
    chain = prompt | llm_extract.with_structured_output(EducationResult)
    return chain.invoke({"req": jd.education, "edu": profile.education, "certs": profile.certifications})


def reviewer_agent(skills: SkillsResult, evidence: EvidenceResult, final_score: float) -> ReviewResult:
    if TEST_MODE:
        return ReviewResult(passed=True, reason="Test mode")
    prompt = ChatPromptTemplate.from_template(
        "You are a QA reviewer of a resume screening. Decide whether the scores are supported by the evidence.\n\n"
        "How scoring works: every score is from 0 (no match) to 10 (excellent match). The final score is a weighted "
        "average calculated by code (skills 35%, experience 25%, projects 20%, responsibilities 15%, education 5%), and "
        "missing skills already lower it. A candidate with some missing skills can therefore still correctly get a "
        "medium or fairly high score.\n\n"
        "Set passed=false only for a clear contradiction, such as a high score when the evidence shows no relevant "
        "experience, or a low score when the evidence is strong. Otherwise set passed=true. "
        "Give the reason in one or two short sentences.\n\n"
        "Skills: {skills}\nEvidence notes: {evidence}\nFinal score given: {score}/10"
    )
    chain = prompt | llm_review.with_structured_output(ReviewResult)
    return chain.invoke({"skills": skills.model_dump(), "evidence": evidence.model_dump(), "score": final_score})


def candidate_prep_agent(jd: JDRequirements, skills: SkillsResult, evidence: EvidenceResult) -> CandidatePrep:
    if TEST_MODE:
        return CandidatePrep(high_priority=[], medium_priority=[], topics_to_revise=[])
    prompt = ChatPromptTemplate.from_template(
        "Based on the candidate's skill gaps and weak areas, produce a prioritized prep plan.\n\n"
        "Missing/partial skills: {gaps}\nWeak areas: {weak}\nJD responsibilities: {resp}"
    )
    chain = prompt | llm_extract.with_structured_output(CandidatePrep)
    gaps = [i.skill for i in skills.items if i.status != "strong"]
    return chain.invoke({"gaps": gaps, "weak": evidence.gaps, "resp": jd.responsibilities})


def candidate_questions_agent(profile: CandidateProfile, skills: SkillsResult) -> QuestionSet:
    if TEST_MODE:
        return QuestionSet(questions=[])
    prompt = ChatPromptTemplate.from_template(
        "Generate as many high-quality interview questions as are genuinely relevant (do not pad, but do not cap "
        "artificially) for this candidate, covering these categories: "
        "project (dig into their actual listed projects), gap (probe their weak/missing skills), "
        "and behavioral (teamwork, ownership, decision-making tied to their experience). "
        "Tag each question's category and difficulty.\n\n"
        "Projects: {proj}\nExperience: {exp}\nWeak/missing skills: {gaps}"
    )
    chain = prompt | llm_extract.with_structured_output(QuestionSet)
    gaps = [i.skill for i in skills.items if i.status != "strong"]
    llm_result = chain.invoke({"proj": profile.projects, "exp": profile.experience, "gaps": gaps})

    bank_qs = [InterviewQuestion(**q, category="technical")
               for i in skills.items if i.status == "strong"
               for q in bank_questions_for(i.skill)]
    return QuestionSet(questions=bank_qs + llm_result.questions)


def interviewer_questions_agent(profile: CandidateProfile, evidence: EvidenceResult, skills: SkillsResult) -> QuestionSet:
    if TEST_MODE:
        return QuestionSet(questions=[])
    prompt = ChatPromptTemplate.from_template(
        "Generate as many verification questions as are genuinely relevant (no artificial cap) for the interviewer "
        "to test whether the candidate's claimed experience/projects are genuine. Cover: "
        "project (verify depth of claimed project work), gap (probe missing/weak skills directly), "
        "and behavioral (verify claimed ownership/collaboration). "
        "For each, include category, difficulty, expected concepts, and red flags.\n\n"
        "Claimed projects: {proj}\nClaimed experience: {exp}\nNoted gaps: {gaps}"
    )
    chain = prompt | llm_extract.with_structured_output(QuestionSet)
    llm_result = chain.invoke({"proj": profile.projects, "exp": profile.experience, "gaps": evidence.gaps})

    bank_qs = [InterviewQuestion(**q, category="technical")
               for i in skills.items if i.status == "strong"
               for q in bank_questions_for(i.skill)]
    return QuestionSet(questions=bank_qs + llm_result.questions)