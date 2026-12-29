# Task 6 — Architecture & Pipeline Walkthrough

![DriftGuard RAG Architecture](assets/architecture_diagram.png)

## End-to-End Pipeline Execution

### 1. How are documents loaded?
`app/ingestion.py` loads all supported files from `data/sample_docs/` and `data/uploads/`:
- **PDF (`.pdf`):** `PyPDFLoader` from `langchain_community.document_loaders`, preserving 1-indexed page numbers.
- **DOCX (`.docx`):** A custom `python-docx` loader (`_load_docx`) that extracts both paragraph text and structured table rows into normalized LangChain `Document` objects.
- **TXT & Markdown (`.txt`, `.md`):** `TextLoader` with UTF-8/auto-encoding detection.

During preprocessing, whitespace and stray control characters are normalized. Each page is tagged with `filename`, `file_type`, `page`, `doc_category` (`release_notes`, `migration`, `security`, `policy`), and detected `api_versions` (`v1`, `v2`, `v3`, or `all`).

### 2. How are documents split into chunks?
`app/chunking.py` uses LangChain's `RecursiveCharacterTextSplitter` with separator priority `["\n\n", "\n", ". ", " ", ""]`. The default configuration (`chunk_size=500`, `chunk_overlap=80`) was chosen after benchmarking four configurations in `experiments/chunking_experiment.py`. Each chunk receives a unique `chunk_id`, `char_length`, and chunk-level `api_versions` metadata so filtering stays accurate even when a multi-version PDF spans several releases.

### 3. How are embeddings generated?
`app/vectorstore.py` loads the Hugging Face model **`BAAI/bge-small-en-v1.5`** locally on CPU via `langchain_huggingface.HuggingFaceEmbeddings`. Vectors are 384-dimensional and L2-normalized (`normalize_embeddings=True`), which makes cosine similarity fast and consistent without requiring an external embedding API key.

### 4. How are embeddings stored in the vector database?
Embeddings and chunk metadata are indexed with **FAISS** (`langchain_community.vectorstores.FAISS`) and persisted to `data/index/faiss_index/`. A companion `chunks.json` cache stores raw text and metadata for constructing the BM25 index and displaying corpus details in the UI.

**Why FAISS over Chroma for this project?**
- Zero background server process and minimal disk footprint.
- Very fast CPU similarity search on small-to-medium documentation corpora.
- Straightforward local save/load (`save_local` / `load_local`).
- Trade-off: Chroma offers built-in metadata filtering inside the store itself and easier incremental upserts; in DriftGuard, version/category filtering is handled cleanly over a wider candidate pool right after similarity lookup.

### 5. How does the retriever identify relevant chunks?
`app/retriever.py` implements **`HybridRetriever`**:
1. Runs **FAISS semantic vector search** (normalized cosine similarity).
2. Runs **BM25 lexical search** (`rank_bm25.BM25Okapi`) using a custom regex tokenizer that preserves version numbers and identifiers (`v3.2`, `CVE-2025-4189`, `E4291`).
3. Applies optional `api_version` and `doc_category` metadata filters.
4. Fuses both ranked lists using **Reciprocal Rank Fusion (RRF)**:
   $$\text{RRF}(d) = \sum_{r \in \{\text{vector}, \text{bm25}\}} \frac{1}{k + \text{rank}_r(d)}, \quad k = 60$$

Every returned chunk retains its `vector_rank`, `vector_score`, `bm25_rank`, `bm25_score`, `rrf_score`, and `matched_by` trace so users can inspect *why* it appeared in the context window.

### 6. How is retrieved context passed to the LLM?
`app/pipeline.py` runs a grounding guardrail first: if no chunks are returned, or if `top_vector_score < 0.66` and there is no exact CVE/TLS/error-code match in the top BM25 results, the pipeline refuses immediately without calling the LLM. Otherwise, chunks are formatted with explicit headers (`[Chunk i | Source: filename | p.X | Category | Versions]`) and injected into a LangChain `ChatPromptTemplate` that instructs the model to answer solely from the context, separate version-specific rules, cite `[filename | p.X]`, and refuse unsupported questions.

### 7. How is the final response generated?
`app/llm.py` executes a switchable LangChain fallback chain:
1. **Gemini** (`gemini-2.5-flash` via `langchain-google-genai`) when `GEMINI_API_KEY` is set.
2. **Groq** (`llama-3.3-70b-versatile` via `langchain-groq`) when `GROQ_API_KEY` is set.
3. **Local Hugging Face** (`Qwen/Qwen2.5-1.5B-Instruct` via `langchain-huggingface` `HuggingFacePipeline`) when `ENABLE_LOCAL_HF=true`.
4. **Extractive grounded fallback** when no LLM API key or local model is enabled, ensuring citations, ranking traces, and refusal tests remain runnable anywhere.

The FastAPI backend returns the answer, confidence label (`GROUNDED`, `PARTIAL`, or `INSUFFICIENT_EVIDENCE`), deduplicated citations, latency breakdown, and full evidence trace to the web UI.
