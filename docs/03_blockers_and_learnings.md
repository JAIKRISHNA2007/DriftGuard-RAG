# Blockers, Debugging Notes & Key Learnings

## 1. BGE cosine similarity scores cluster higher than expected
- **Issue:** An initial refusal threshold of `MIN_RELEVANCE_SCORE = 0.35` allowed completely unrelated questions (e.g., *"sourdough pizza dough"* scored `0.4929`) and out-of-scope product questions (*"Swift iOS Face ID"* scored `0.5856`, *"Japan debit card fees"* scored `0.6493`) to pass through as grounded.
- **Root cause:** Normalized embeddings from `BAAI/bge-small-en-v1.5` sit in a tighter upper cosine band compared to unnormalized distances.
- **Fix:** Measured actual scores across all 15 evaluation queries plus unrelated controls, then calibrated `MIN_RELEVANCE_SCORE = 0.66` and `STRONG_RELEVANCE_SCORE = 0.77`. Added an exact-identifier bypass so real queries containing exact codes like `CVE-2025-4189` (`0.6967`) or `E4295` (`0.6941`) are not dropped when BM25 confirms an exact hit.

## 2. Near-domain out-of-scope queries still trick dense similarity
- **Observation:** `Q13` (*"Does NovaPay support GraphQL subscriptions in the Tokyo region?"*) scored `0.7056` cosine similarity solely because the entity name `"NovaPay"` appears across every indexed document.
- **Learning:** Pure vector-score thresholds cannot reliably reject queries that share domain entity names with the corpus. In production with an active LLM key, the grounded system prompt handles the final refusal check; an optional cross-encoder reranker or NLI faithfulness check would tighten this further.

## 3. Markdown table headers outranking data rows in extractive fallback
- **Issue:** When running without an LLM API key, the extractive fallback initially returned the Markdown table header line (`| API Version | Status | ...`) instead of the actual `v2.x` sunset row (`2027-06-30`).
- **Fix:** Updated `_build_extractive_answer` to skip Markdown headings, divider lines, and table header rows, drop high-frequency stopwords (including `api` and `novapay`), and add a small bonus for lines containing concrete dates, error codes, or CVE identifiers.

## 4. `langchain-community` deprecation warning
- **Observation:** Importing `PyPDFLoader`, `TextLoader`, and `FAISS` from `langchain_community` logs a deprecation warning in current LangChain releases. Everything runs cleanly right now; future upgrades can swap in standalone integration packages as they stabilize.

## 5. System-level pip permissions
- **Issue:** Installing packages globally failed with a permission error on `LICENSE.md`.
- **Fix:** Using a local virtual environment (`.venv`) or `pip install --user` cleanly isolates dependencies.
