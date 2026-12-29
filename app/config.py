"""Central configuration loaded from environment variables."""

import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

DATA_DIR = BASE_DIR / "data"
SAMPLE_DOCS_DIR = DATA_DIR / "sample_docs"
UPLOAD_DOCS_DIR = DATA_DIR / "uploads"
INDEX_DIR = DATA_DIR / "index"
FAISS_INDEX_PATH = INDEX_DIR / "faiss_index"
CHUNKS_CACHE_PATH = INDEX_DIR / "chunks.json"
DOCS_REGISTRY_PATH = INDEX_DIR / "documents.json"
EXPERIMENTS_DIR = BASE_DIR / "experiments"
CHUNK_EXP_RESULTS_PATH = EXPERIMENTS_DIR / "chunking_results.json"

# Embedding model (Hugging Face, CPU-friendly, 384-dim)
EMBEDDING_MODEL_NAME = os.getenv("EMBEDDING_MODEL", "BAAI/bge-small-en-v1.5")

# Chunking defaults (tuned from experiments/chunking_experiment.py)
CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "500"))
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "80"))

# Retrieval defaults
TOP_K_VECTOR = int(os.getenv("TOP_K_VECTOR", "8"))
TOP_K_BM25 = int(os.getenv("TOP_K_BM25", "8"))
TOP_K_FINAL = int(os.getenv("TOP_K_FINAL", "4"))
RRF_K = int(os.getenv("RRF_K", "60"))

# Refusal / grounding thresholds calibrated on BAAI/bge-small-en-v1.5 cosine scores
MIN_RELEVANCE_SCORE = float(os.getenv("MIN_RELEVANCE_SCORE", "0.66"))
STRONG_RELEVANCE_SCORE = float(os.getenv("STRONG_RELEVANCE_SCORE", "0.77"))

# LLM provider settings
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

GROQ_API_KEY = os.getenv("GROQ_API_KEY", "").strip()
GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")

LOCAL_HF_MODEL = os.getenv("LOCAL_HF_MODEL", "Qwen/Qwen2.5-1.5B-Instruct")
ENABLE_LOCAL_HF = os.getenv("ENABLE_LOCAL_HF", "false").lower() == "true"

SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt", ".md"}

for _d in (SAMPLE_DOCS_DIR, UPLOAD_DOCS_DIR, INDEX_DIR, EXPERIMENTS_DIR):
    _d.mkdir(parents=True, exist_ok=True)
