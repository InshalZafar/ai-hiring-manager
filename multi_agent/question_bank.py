"""Static, curated question bank per skill. Combined with LLM-generated questions in agents.py.
Add more skills/questions here anytime — no code changes needed elsewhere."""

QUESTION_BANK = {
    "Python": [
        {"question": "How do you manage memory and avoid leaks in long-running Python services?",
         "difficulty": "medium", "expected_concepts": ["garbage collection", "references", "profiling"],
         "red_flags": ["no awareness of GC", "confuses memory leak with high usage"]},
        {"question": "Explain the difference between multiprocessing and multithreading in Python and when you'd use each.",
         "difficulty": "medium", "expected_concepts": ["GIL", "CPU-bound vs I/O-bound", "process pools"],
         "red_flags": ["unaware of the GIL", "uses threading for CPU-bound work without justification"]},
    ],
    "LangChain": [
        {"question": "How does LangChain's chaining (LCEL) differ from manually calling an LLM in a loop?",
         "difficulty": "medium", "expected_concepts": ["composability", "runnables", "streaming"],
         "red_flags": ["can't explain any benefit over raw API calls"]},
        {"question": "How would you handle prompt versioning and testing in a LangChain-based production app?",
         "difficulty": "hard", "expected_concepts": ["prompt templates", "eval sets", "regression testing"],
         "red_flags": ["no answer beyond 'just edit the prompt'"]},
    ],
    "LangGraph": [
        {"question": "When would you choose LangGraph over a simple sequential chain?",
         "difficulty": "medium", "expected_concepts": ["state, branching, cycles", "parallel nodes", "retries"],
         "red_flags": ["can't articulate why a graph is needed over a linear chain"]},
        {"question": "How do you prevent infinite loops in a LangGraph workflow with conditional retries?",
         "difficulty": "hard", "expected_concepts": ["retry counters", "max iterations", "state tracking"],
         "red_flags": ["no bounded-retry strategy mentioned"]},
    ],
    "RAG": [
        {"question": "How do you evaluate retrieval quality in a RAG system, not just final answer quality?",
         "difficulty": "hard", "expected_concepts": ["recall@k", "relevance scoring", "chunk quality"],
         "red_flags": ["only evaluates end-to-end output, no retrieval-specific metric"]},
        {"question": "How would you decide chunk size and overlap for a document set?",
         "difficulty": "medium", "expected_concepts": ["semantic boundaries", "token limits", "overlap tradeoffs"],
         "red_flags": ["arbitrary numbers with no reasoning"]},
    ],
    "FastAPI": [
        {"question": "How do you handle long-running LLM calls in a FastAPI endpoint without blocking the server?",
         "difficulty": "medium", "expected_concepts": ["async/await", "background tasks", "streaming responses"],
         "red_flags": ["no mention of async", "would block the event loop"]},
    ],
    "FAISS": [
        {"question": "How do you update a FAISS index when new documents arrive without rebuilding from scratch?",
         "difficulty": "hard", "expected_concepts": ["incremental indexing", "index types", "re-indexing tradeoffs"],
         "red_flags": ["always rebuilds full index, no awareness of cost"]},
    ],
    "Docker": [
        {"question": "How do you keep a Docker image small for a Python ML/LLM app?",
         "difficulty": "medium", "expected_concepts": ["multi-stage builds", "slim base images", "layer caching"],
         "red_flags": ["no strategy, ships full dev dependencies to prod"]},
    ],
    "AWS": [
        {"question": "How would you deploy and scale an LLM inference service on AWS cost-effectively?",
         "difficulty": "hard", "expected_concepts": ["autoscaling", "spot instances", "load balancing"],
         "red_flags": ["no cost awareness", "one giant always-on instance"]},
    ],
    "SQL": [
        {"question": "How do you optimize a slow query on a large table without an obvious index?",
         "difficulty": "medium", "expected_concepts": ["EXPLAIN plans", "indexing strategy", "query rewriting"],
         "red_flags": ["no idea how to diagnose a slow query"]},
    ],
    "Git": [
        {"question": "Walk through how you'd resolve a merge conflict in a shared feature branch.",
         "difficulty": "easy", "expected_concepts": ["rebase vs merge", "conflict markers", "communication with team"],
         "red_flags": ["would just force-push over teammate's work"]},
    ],
    "PostgreSQL": [
        {"question": "How do you design a schema to support both fast reads and frequent writes at scale?",
         "difficulty": "hard", "expected_concepts": ["indexing tradeoffs", "normalization vs denormalization", "read replicas"],
         "red_flags": ["no tradeoff awareness"]},
    ],
}


def bank_questions_for(skill_name: str) -> list[dict]:
    return QUESTION_BANK.get(skill_name, [])