# in src/config.py
COLUMN_GAP_THRESHOLD = 0.15  # fraction of page width; smaller gaps aren't treated as a real column split
MAX_FILE_SIZE_MB = 10
MAX_PAGES = 15
MIN_EXTRACTED_CHARS = 200
LLM_MAX_TOKENS = 8192
MAX_JD_CHARS = 20_000      # roughly 5k tokens; real postings are far shorter
MAX_QUESTION_CHARS = 500
EMBEDDING_MODEL = "BAAI/bge-small-en-v1.5"
EMBEDDING_DIM = 384
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "
RETRIEVE_TOP_K = 50
RERANKER_MODEL = "cross-encoder/ms-marco-MiniLM-L-6-v2"
FACET_WEIGHTS = {
    "skills": 0.35,
    "projects": 0.20,
    "experience": 0.20,
    "achievements_publications": 0.15,
    "education_certifications": 0.10,
}
OPTIONAL_FACETS = {"achievements_publications", "education_certifications"}

FIELD_MATCH_THRESHOLD = 0.55
DISPLAY_THRESHOLD = 30
MAX_RESULTS = 25
MAX_CERT_BOOST = 1.2       # starting guess, tune with real data at Phase 8
CERT_RELEVANCE_FLOOR = 0.6 # below this, no boost — avoids noise

RERANK_KEEP_TOP_N = 20
RERANK_BLEND_WEIGHT = 0.5
EXACT_OVERLAP_WEIGHT = 0.6  # vs semantic similarity weight; starting guess, needs real-data tuning

HIDDEN_GEM_FACET_THRESHOLD = 0.6
HIDDEN_GEM_RANK_CUTOFF = 10


EVAL_TARGETS = {
    "recall_at_20": 0.70,
    "mrr": 0.85,
    "ndcg_at_10": 0.75,
    "skill_coverage_at_10": 0.65,
    "empty_rate": 0.0,
    "p95_latency_s": 3.5,
}

SEARCH_CACHE_SIZE = 64             # scored pools kept in memory (one per company + JD)
SEARCH_CACHE_TTL_SECONDS = 15 * 60 # safety net for pool changes made outside the API (e.g. scripts/ingest.py)

# Browser origins allowed to call the API. Vite dev server defaults to 5173; add the deployed frontend URL here.
CORS_ALLOWED_ORIGINS = ["http://localhost:5173", "http://127.0.0.1:5173"]

#Bucketing 
# ---- Job families (domain bucketing) ----------------------------------------
# One key per family. The text after the key is what the labeler prompt shows the LLM.
FAMILY_DESCRIPTIONS: dict[str, str] = {
    "technology": "software, data and AI, DevOps and cloud, QA and testing, IT support, security",
    "engineering_science": "engineering that is not software (mechanical, civil, electrical, chemical) and lab or research science",
    "product_project": "product management, project and program management, agile delivery",
    "design_creative": "UX and UI design, graphic design, video, creative and content production",
    "sales_bizdev": "sales, account management, business development, partnerships",
    "marketing_comms": "marketing, brand, growth, PR, communications, social media",
    "finance_accounting": "accounting, audit, tax, banking, investment, financial analysis",
    "strategy_consulting": "consulting, strategy, business analysis, market research",
    "operations_supply_chain": "operations, logistics, procurement, supply chain, production",
    "general_management": "executives, founders and general managers who run a whole business or unit",
    "hr_recruiting": "human resources, recruiting, talent acquisition, people operations",
    "customer_support": "customer support, customer service, customer success, call center",
    "legal_compliance": "law, legal, compliance, risk, regulatory",
    "education_training": "teaching, academic instruction, corporate training",
    "healthcare_life_sciences": "doctors, nurses, pharmacy, clinical work, pharma, biotech, public health",
    "other": "a real job function that is not in this list",
}
STANDARD_FAMILIES: tuple[str, ...] = tuple(FAMILY_DESCRIPTIONS)
MAX_FAMILIES_PER_JOB = 2
