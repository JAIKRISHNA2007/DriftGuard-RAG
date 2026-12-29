# Task 1 — RAG Fundamentals

## 1. What is RAG and why is it needed?
Retrieval-Augmented Generation (RAG) is a pattern that pairs an information retrieval step with a language model. Instead of asking an LLM to answer solely from weights learned during pre-training, the application first fetches the most relevant passages from an external knowledge base and injects those passages into the prompt as context. The model then generates its response grounded in that retrieved text.

RAG is needed whenever answers depend on private, internal, fast-changing, or version-specific documents — such as API release notes, migration guides, internal policies, or security advisories — where accuracy and source citations matter more than creative fluency.

## 2. Limitations of standalone LLMs
- **Knowledge cutoff:** A pre-trained model cannot know about API changes, CVEs, or policy updates published after its training cutoff.
- **No access to private/internal data:** Standalone models have never seen proprietary runbooks, changelogs, or internal architecture notes.
- **Hallucinations:** When asked about unfamiliar facts, LLMs often produce confident but fabricated endpoints, dates, or error codes.
- **Lack of verifiability:** Without retrieved chunks attached to the prompt, a standalone LLM cannot point back to an exact document name or page number.
- **High retraining cost:** Updating knowledge directly inside model weights requires continuous fine-tuning, which is slow and expensive.

## 3. Stages of a RAG pipeline
1. **Document Ingestion:** Load raw files (PDF, DOCX, TXT, MD) and extract clean text plus metadata (filename, page, category, version).
2. **Chunking:** Split long documents into smaller, overlapping segments so each chunk stays focused and fits comfortably inside the LLM context window.
3. **Embedding Generation:** Convert each chunk into a dense numeric vector representing its semantic meaning.
4. **Vector Indexing:** Store embeddings and metadata in a vector database (and optionally a lexical BM25 index) for fast search.
5. **Retrieval:** Embed the user's question, search the index, apply metadata filters, and return the top-k most relevant chunks.
6. **Prompt Augmentation:** Format the retrieved chunks alongside strict grounding and citation instructions inside a prompt template.
7. **Generation & Verification:** Pass the prompt to an LLM to synthesize a cited answer, or refuse when retrieved evidence is too weak.

## 4. What are embeddings and why are they required?
Embeddings are fixed-length vectors of floating-point numbers produced by an encoder model (in this project, `BAAI/bge-small-en-v1.5`, producing 384-dimensional normalized vectors). Text with similar meaning ends up close together in vector space, even when the exact words differ. For example, a query about *"dropping old encryption protocols"* lands near a security advisory discussing *"end of TLS 1.0 and TLS 1.1 support"*. Embeddings are required so the system can search by meaning rather than relying strictly on exact keyword overlap.

## 5. What is a vector database?
A vector database (or vector index library) stores embedding vectors along with their associated text and metadata, and executes fast nearest-neighbor similarity searches using distance metrics such as cosine similarity or L2 distance. In DriftGuard, **FAISS** is used locally with unit-normalized vectors so L2 distance maps cleanly to cosine similarity. Other popular options include Chroma, Qdrant, Milvus, and pgvector.

## 6. Role of a retriever
The retriever bridges the user query and the indexed knowledge base. It decides *which* chunks the LLM gets to see. Because LLMs can only ground answers in the context they receive, retrieval quality sets the ceiling for overall answer quality. In this project, a **hybrid retriever** fuses FAISS semantic search with BM25 keyword search via Reciprocal Rank Fusion (RRF) so both paraphrased questions and exact tokens (like `CVE-2025-4189` or `E4007`) are captured reliably.

## 7. RAG vs. fine-tuning

| Dimension | RAG | Fine-Tuning |
| --- | --- | --- |
| Primary strength | Adding up-to-date, citable external facts | Teaching style, format, tone, or domain reasoning patterns |
| Updating facts | Re-index changed documents in seconds | Retrain/re-adapt model weights |
| Citations & auditability | High — every claim traces to a chunk & page | Low — knowledge is baked into weights |
| Hallucination control | Strong with grounded prompts + refusal threshold | Harder to constrain to a specific document version |
| Cost & hardware | Lightweight (CPU embeddings + API/small local LLM) | Requires GPU compute and curated training pairs |
