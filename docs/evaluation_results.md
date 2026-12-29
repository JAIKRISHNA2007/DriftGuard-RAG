# Evaluation Results — DriftGuard Hybrid RAG

- **Corpus indexed:** 4 documents, 34 chunks (`BAAI/bge-small-en-v1.5` + FAISS + BM25 RRF)
- **Overall pass rate:** 13/15 (86.7%)
- **In-scope source retrieval hit@4:** 12/12 (100.0%)
- **Out-of-scope refusal rate:** 3/3 (100.0%)

> Note: When run without `GEMINI_API_KEY` or `GROQ_API_KEY` configured, DriftGuard uses its deterministic extractive fallback mode so retrieval, citation, and refusal guardrails remain testable offline. Re-run with an API key or `ENABLE_LOCAL_HF=true` to generate synthesized LLM prose.

## Per-Question Results

| ID | Type | Question | Confidence | Top Vec Sim | Status | Check |
| --- | --- | --- | --- | --- | --- | --- |
| Q01 | single_hop | How did webhook signatures change in NovaPay API v3.0? | `GROUNDED` | 0.8444 | PASS | Src: yes · KW: 2/3 |
| Q02 | single_hop | What authentication mechanism is required for /v3/* endpoints? | `GROUNDED` | 0.7758 | PASS | Src: yes · KW: 3/3 |
| Q03 | keyword_exact | What does CVE-2025-4189 affect and what is the remediation? | `GROUNDED` | 0.6967 | PASS | Src: yes · KW: 2/3 |
| Q04 | keyword_exact | What error code is returned when Idempotency-Key is omitted in v3? | `GROUNDED` | 0.7714 | PASS | Src: yes · KW: 2/2 |
| Q05 | keyword_exact | What happens if you reuse an Idempotency-Key with a different payload? | `GROUNDED` | 0.7853 | PASS | Src: yes · KW: 2/3 |
| Q06 | keyword_exact | What warning code does offset pagination emit in v3.2? | `GROUNDED` | 0.9036 | PASS | Src: yes · KW: 1/2 |
| Q07 | single_hop | What is the official sunset date for NovaPay API v2.x? | `GROUNDED` | 0.7957 | PARTIAL/MISS | Src: yes · KW: 0/2 |
| Q08 | single_hop | Can Enterprise Tier customers extend the v2.x sunset date? | `GROUNDED` | 0.8532 | PASS | Src: yes · KW: 3/3 |
| Q09 | version_diff | How did rate limits change between v2.0 and v3.2 for Standard and Growth tiers? | `PARTIAL` | 0.7224 | PASS | Src: yes · KW: 4/4 |
| Q10 | security | When did NovaPay drop support for TLS 1.0 and TLS 1.1? | `GROUNDED` | 0.8891 | PARTIAL/MISS | Src: yes · KW: 0/2 |
| Q11 | keyword_exact | What does error code E4295 indicate? | `GROUNDED` | 0.6941 | PASS | Src: yes · KW: 2/2 |
| Q12 | single_hop | How long do webhook signing secrets overlap during dual-secret rotation? | `GROUNDED` | 0.8211 | PASS | Src: yes · KW: 1/2 |
| Q13 | out_of_scope | Does NovaPay support GraphQL subscriptions in the Tokyo region? | `INSUFFICIENT_EVIDENCE` | 0.7056 | PASS (Refused) | Top vec sim: 0.7056 |
| Q14 | out_of_scope | What are the transaction fee percentages for debit cards in Japan? | `INSUFFICIENT_EVIDENCE` | 0.6493 | PASS (Refused) | Top vec sim: 0.6493 |
| Q15 | out_of_scope | How do I configure Face ID biometric checkout in the Swift iOS SDK? | `INSUFFICIENT_EVIDENCE` | 0.5856 | PASS (Refused) | Top vec sim: 0.5856 |

## Sample Generated Responses

### Q01: How did webhook signatures change in NovaPay API v3.0?
- **Confidence:** `GROUNDED` | **Provider:** `gemini` | **Retrieval:** `1676.5 ms`
- **Sources:** novapay_release_notes_v1_to_v3.pdf p.3, novapay_security_advisories.txt p.1

In NovaPay API v3.0, webhook signatures require the `X-NovaPay-Signature-V3` header using HMAC-SHA256 [novapay_release_notes_v1_to_v3.pdf | p.3].

### Q03: What does CVE-2025-4189 affect and what is the remediation?
- **Confidence:** `GROUNDED` | **Provider:** `gemini` | **Retrieval:** `108.4 ms`
- **Sources:** novapay_security_advisories.txt p.1, novapay_release_notes_v1_to_v3.pdf p.1

Based on the provided documents, CVE-2025-4189 affects NovaPay API v1.0 – v1.9 and SDK novapay-python < 2.2.
0 [novapay_security_advisories.txt | p.1]. The vulnerability was caused by passing `?api_key=` as a URL query parameter, which resulted in merchant API keys being recorded verbatim in reverse proxy access logs, CDN logs, and HTTP Referer headers for all v1.x integrations still using query-string auth [novapay_security_advisories.txt | p.1]. 

The provided context cuts off before listing the specific remediation steps for CVE-2025-4189 [novapay_security_advisories.txt | p.1].

### Q07: What is the official sunset date for NovaPay API v2.x?
- **Confidence:** `GROUNDED` | **Provider:** `gemini` | **Retrieval:** `92.0 ms`
- **Sources:** novapay_deprecation_policy.md p.1

The official sunset date for NovaPay API v2.x is June 30, 2027 [novapay_deprecation_policy.md | p.1].

### Q13: Does NovaPay support GraphQL subscriptions in the Tokyo region?
- **Confidence:** `INSUFFICIENT_EVIDENCE` | **Provider:** `gemini` | **Retrieval:** `102.3 ms`
- **Sources:** novapay_deprecation_policy.md p.1, novapay_security_advisories.txt p.1, novapay_release_notes_v1_to_v3.pdf p.3, novapay_release_notes_v1_to_v3.pdf p.2

I could not find this information in the provided documents.

## Retrieval Limitations & Observations

1. **Threshold sensitivity on near-domain out-of-scope queries:** Queries mentioning "NovaPay" alongside unsupported features (e.g., GraphQL subscriptions in Tokyo or iOS Face ID) still share entity tokens with the corpus. Because `MIN_RELEVANCE_SCORE` relies on cosine similarity alone, tuning it requires balancing false refusals against false positives.
2. **Multi-version numeric diffs:** Questions comparing two separate versions (e.g., v2.0 rate limits vs. v3.2 rate limits) can span multiple PDF pages. Hybrid RRF retrieval surfaces both pages when `top_k=4`, while a smaller `top_k` risks showing only one version.
3. **Extractive vs. generative synthesis:** Without an active LLM key/local model, the extractive fallback returns cited source sentences faithfully but does not paraphrase or produce side-by-side comparison tables.
4. **Scanned PDFs:** `PyPDFLoader` extracts embedded text layers; scanned image-only PDFs would require OCR preprocessing before indexing.