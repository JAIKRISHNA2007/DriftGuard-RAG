# DriftGuard — Version-Aware Hybrid RAG Copilot

DriftGuard is an end-to-end Retrieval-Augmented Generation (RAG) application built with **Python, LangChain, FAISS, BM25, Hugging Face embeddings, and FastAPI** to help backend engineers analyze API release notes, breaking changes, migration guides, security advisories, and deprecation policies.

Unlike a generic single-PDF chatbot, DriftGuard focuses on **version drift and exact identifier lookup** — combining dense semantic search with lexical BM25 ranking through **Reciprocal Rank Fusion (RRF)**, tagging every chunk with its API version (`v1`, `v2`, `v3`) and category, exposing per-chunk ranking traces in the UI, and supporting a switchable LangChain LLM fallback chain (**Gemini → Groq → Local Hugging Face**).

## Use Case & Motivation

When engineering teams maintain integrations across multiple API versions (for example, upgrading from `v2.x` to `v3.x`), critical details are scattered across release-note PDFs, Word migration guides, plain-text security advisories, and Markdown lifecycle policies. Plain keyword search misses paraphrased questions, while standalone LLMs hallucinate error codes, headers, or sunset dates.

DriftGuard solves this by grounding every response in indexed multi-format documentation, preserving page and version metadata, surfacing exact error/CVE codes alongside semantic matches, and refusing questions that lack sufficient evidence in the corpus.

## Architecture

![DriftGuard RAG Architecture](docs/assets/architecture_diagram.png)

Full step-by-step walkthrough (ingestion, chunking, embeddings, FAISS vs. Chroma trade-offs, RRF retrieval, prompting, and LLM fallback): [`docs/02_architecture.md`](docs/02_architecture.md).

## Embedding Model, Vector Store & LLMs

- **Embedding model:** `BAAI/bge-small-en-v1.5` (Hugging Face, local CPU, 384-dim normalized vectors)
- **Vector database:** **FAISS** (`faiss-cpu`) persisted locally to `data/index/faiss_index/`
- **Lexical index:** `BM25Okapi` (`rank-bm25`) with a tokenizer preserving identifiers like `CVE-2025-4189`, `E4291`, and `v3.2`
- **Fusion:** Reciprocal Rank Fusion (`k=60`) with optional `api_version` and `doc_category` filters
- **Switchable LLMs (LangChain):**
  1. `gemini-2.5-flash` via `langchain-google-genai` (`GEMINI_API_KEY`)
  2. `llama-3.3-70b-versatile` via `langchain-groq` (`GROQ_API_KEY`)
  3. `Qwen/Qwen2.5-1.5B-Instruct` locally on CPU via `langchain-huggingface` (`ENABLE_LOCAL_HF=true`, fits comfortably on 16 GB RAM laptops)
  4. Extractive grounded fallback (runs automatically when no API key or local LLM is enabled, so citations and retrieval traces remain testable offline)

## Sample Corpus (`data/sample_docs/`)

| File | Format | Category | Contents |
| --- | --- | --- | --- |
| `novapay_release_notes_v1_to_v3.pdf` | PDF (3 pages) | `release_notes` | Release timelines, breaking changes, rate limits, pagination, error codes (`v1.0`–`v3.2`) |
| `novapay_migration_guide_v3.docx` | DOCX | `migration` | v2→v3 auth migration, endpoint table, `Idempotency-Key` rules, error code reference |
| `novapay_security_advisories.txt` | TXT | `security` | `CVE-2025-4189`, `CVE-2025-6802`, `TLS-2026-01`, `TOKEN-2026-04` |
| `novapay_deprecation_policy.md` | MD | `policy` | Lifecycle stages, sunset table, SLA tiers, extension & DLQ FAQ |

Additional `.pdf`, `.docx`, `.txt`, or `.md` files can be uploaded directly from the **Documents** tab in the web UI.

## Benchmark & Evaluation Results

### Chunking Experiment (`experiments/chunking_experiment.py`)

![Chunking Experiment](docs/assets/chunking_experiment.png)

| Config | Chunk Size | Overlap | Total Chunks | Hit@3 | MRR |
| --- | --- | --- | --- | --- | --- |
| `small_250_40` | 250 | 40 | 78 | 83.3% | 0.667 |
| **`balanced_500_80` (default)** | **500** | **80** | **34** | **100.0%** | **0.819** |
| `medium_800_120` | 800 | 120 | 23 | 100.0% | 0.917 |
| `large_1200_200` | 1200 | 200 | 15 | 100.0% | 0.958 |

### Vector vs. BM25 vs. Hybrid RRF (Chunk 500 / Overlap 80)

![Retrieval Mode Comparison](docs/assets/retrieval_metrics.png)

| Retrieval Mode | Hit@3 | MRR |
| --- | --- | --- |
| Vector only (FAISS) | 75.0% | 0.625 |
| BM25 only (Keyword) | 75.0% | 0.667 |
| **Hybrid RRF (FAISS + BM25)** | **100.0%** | **0.819** |

Full 15-question evaluation (including sample answers, out-of-scope refusal checks, and real retrieval limitations): [`docs/evaluation_results.md`](docs/evaluation_results.md).

## Quick Start

### 1. Create a virtual environment and install dependencies
```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS / Linux:
source .venv/bin/activate

pip install -r requirements.txt
```

### 2. Configure API keys (optional)
```bash
cp .env.example .env
```
Edit `.env` to add `GEMINI_API_KEY` and/or `GROQ_API_KEY`. To run a local Hugging Face LLM instead of API calls, set `ENABLE_LOCAL_HF=true` (uses `Qwen/Qwen2.5-1.5B-Instruct`, ~3–4 GB RAM on CPU). Public Hugging Face models download without an `HF_TOKEN`; adding one is only needed for faster download rate limits.

### 3. Run the web application
```bash
uvicorn app.main:app --reload --port 8000
```
Open `http://127.0.0.1:8000` in your browser. The first startup automatically builds and persists the FAISS index from `data/sample_docs/`.

### 4. Run experiments and tests
```bash
python experiments/chunking_experiment.py
python tests/run_evaluation.py
pytest -v
```

## API Endpoints

- `GET /api/health` — index status, chunk count, active embedding model
- `GET /api/providers` — configured LLM fallback providers
- `GET /api/documents` — indexed corpus registry and metadata
- `POST /api/query` — query with `retrieval_mode`, `provider`, `api_version`, and `doc_category`
- `POST /api/upload` — upload a `.pdf`, `.docx`, `.txt`, or `.md` file and rebuild the index
- `POST /api/reindex` — rebuild FAISS + BM25 indexes from disk
- `GET /api/experiments/chunking` — measured chunking benchmark metrics

## Documentation Index

- [`docs/01_rag_fundamentals.md`](docs/01_rag_fundamentals.md) — Task 1: RAG concepts, embeddings, vector DBs, retrievers, RAG vs. fine-tuning
- [`docs/02_architecture.md`](docs/02_architecture.md) — Task 6: 7-stage pipeline walkthrough and architecture diagram
- [`docs/evaluation_results.md`](docs/evaluation_results.md) — Task 5: 15-question test report, sample outputs, and known limitations
- [`docs/03_blockers_and_learnings.md`](docs/03_blockers_and_learnings.md) — Issues encountered during build/testing and how they were resolved

## Project Structure

```text
driftguard-rag/
├── app/
│   ├── config.py          # Env settings, paths, thresholds
│   ├── ingestion.py       # PDF, DOCX, TXT, MD LangChain loaders + metadata tagging
│   ├── chunking.py        # RecursiveCharacterTextSplitter + chunk metadata
│   ├── vectorstore.py     # BGE Hugging Face embeddings + FAISS persistence
│   ├── retriever.py       # Hybrid FAISS + BM25 RRF retriever + filters
│   ├── llm.py             # Switchable Gemini -> Groq -> Local HF -> extractive fallback
│   ├── pipeline.py        # Grounded ChatPromptTemplate, guardrail, citations
│   └── main.py            # FastAPI server & static UI routes
├── frontend/              # Simple HTML / CSS / vanilla JS interface
├── data/
│   ├── sample_docs/       # Multi-format NovaPay API corpus (PDF, DOCX, TXT, MD)
│   └── uploads/           # User-uploaded documents
├── docs/
│   ├── assets/            # Architecture diagram & benchmark charts
│   ├── 01_rag_fundamentals.md
│   ├── 02_architecture.md
│   ├── 03_blockers_and_learnings.md
│   └── evaluation_results.md
├── experiments/
│   └── chunking_experiment.py
├── scripts/
│   ├── generate_sample_docs.py
│   └── generate_architecture_diagram.py
├── tests/
│   ├── eval_questions.json
│   ├── run_evaluation.py
│   └── test_pipeline.py
├── .env.example
├── .gitignore
├── requirements.txt
└── README.md
```

## Notes for Adding Application Screenshots

Before submitting your GitHub repository link, start the app locally (`uvicorn app.main:app --reload`), open `http://127.0.0.1:8000`, capture 2–3 screenshots (the `Ask` tab with an evidence table open, the `Documents` tab, and the `Experiments` tab), save them under `docs/assets/`, and link them from this README.
