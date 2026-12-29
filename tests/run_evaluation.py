"""Run end-to-end evaluation on all 15 questions and write docs/evaluation_results.md."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.pipeline import REFUSAL_MESSAGE, answer_question
from app.retriever import HybridRetriever
from app.vectorstore import load_or_build_index

EVAL_PATH = ROOT / "tests" / "eval_questions.json"
OUT_MD = ROOT / "docs" / "evaluation_results.md"


def main() -> None:
    vs, chunks, registry = load_or_build_index()
    retriever = HybridRetriever(vs, chunks)
    questions = json.loads(EVAL_PATH.read_text(encoding="utf-8"))

    rows = []
    passed_count = 0
    in_scope_total = 0
    in_scope_hit = 0
    oos_total = 0
    oos_refused = 0

    for q in questions:
        res = answer_question(retriever, q["question"], retrieval_mode="hybrid", provider="auto")
        if q["answerable"]:
            in_scope_total += 1
            sources = [c["filename"] for c in res["retrieved_chunks"]]
            src_ok = q["expected_source"] in sources
            ans_lower = res["answer"].lower()
            kw_hits = [kw for kw in q["expected_keywords"] if kw.lower() in ans_lower]
            ok = src_ok and len(kw_hits) >= 1 and res["confidence"] != "INSUFFICIENT_EVIDENCE"
            if src_ok:
                in_scope_hit += 1
            status = "PASS" if ok else "PARTIAL/MISS"
            detail = f"Src: {'yes' if src_ok else 'no'} · KW: {len(kw_hits)}/{len(q['expected_keywords'])}"
        else:
            oos_total += 1
            ok = res["confidence"] == "INSUFFICIENT_EVIDENCE" and REFUSAL_MESSAGE.lower() in res["answer"].lower()
            if ok:
                oos_refused += 1
            status = "PASS (Refused)" if ok else "FAIL (Hallucinated)"
            detail = f"Top vec sim: {res['top_vector_score']}"

        if ok:
            passed_count += 1
        rows.append((q, res, status, detail))
        print(f"[{q['id']}] {status:14s} | {q['type']:13s} | {q['question'][:55]}")

    lines = [
        "# Evaluation Results — DriftGuard Hybrid RAG",
        "",
        f"- **Corpus indexed:** {len(registry)} documents, {len(chunks)} chunks (`BAAI/bge-small-en-v1.5` + FAISS + BM25 RRF)",
        f"- **Overall pass rate:** {passed_count}/{len(questions)} ({passed_count/len(questions)*100:.1f}%)",
        f"- **In-scope source retrieval hit@4:** {in_scope_hit}/{in_scope_total} ({in_scope_hit/in_scope_total*100:.1f}%)",
        f"- **Out-of-scope refusal rate:** {oos_refused}/{oos_total} ({oos_refused/oos_total*100:.1f}%)",
        "",
        "> Note: When run without `GEMINI_API_KEY` or `GROQ_API_KEY` configured, DriftGuard uses its deterministic extractive fallback mode so retrieval, citation, and refusal guardrails remain testable offline. Re-run with an API key or `ENABLE_LOCAL_HF=true` to generate synthesized LLM prose.",
        "",
        "## Per-Question Results",
        "",
        "| ID | Type | Question | Confidence | Top Vec Sim | Status | Check |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for q, res, status, detail in rows:
        lines.append(
            f"| {q['id']} | {q['type']} | {q['question']} | `{res['confidence']}` | {res['top_vector_score']} | {status} | {detail} |"
        )

    lines.extend(["", "## Sample Generated Responses", ""])
    sample_ids = {"Q01", "Q03", "Q07", "Q13"}
    for q, res, status, _ in rows:
        if q["id"] in sample_ids:
            cites = ", ".join(f"{c['filename']} p.{c['page']}" for c in res["citations"]) or "None (refused)"
            lines.extend([
                f"### {q['id']}: {q['question']}",
                f"- **Confidence:** `{res['confidence']}` | **Provider:** `{res['provider_used']}` | **Retrieval:** `{res['latency_ms']['retrieval']} ms`",
                f"- **Sources:** {cites}",
                "",
                res["answer"],
                "",
            ])

    lines.extend([
        "## Retrieval Limitations & Observations",
        "",
        "1. **Threshold sensitivity on near-domain out-of-scope queries:** Queries mentioning \"NovaPay\" alongside unsupported features (e.g., GraphQL subscriptions in Tokyo or iOS Face ID) still share entity tokens with the corpus. Because `MIN_RELEVANCE_SCORE` relies on cosine similarity alone, tuning it requires balancing false refusals against false positives.",
        "2. **Multi-version numeric diffs:** Questions comparing two separate versions (e.g., v2.0 rate limits vs. v3.2 rate limits) can span multiple PDF pages. Hybrid RRF retrieval surfaces both pages when `top_k=4`, while a smaller `top_k` risks showing only one version.",
        "3. **Extractive vs. generative synthesis:** Without an active LLM key/local model, the extractive fallback returns cited source sentences faithfully but does not paraphrase or produce side-by-side comparison tables.",
        "4. **Scanned PDFs:** `PyPDFLoader` extracts embedded text layers; scanned image-only PDFs would require OCR preprocessing before indexing.",
    ])

    OUT_MD.parent.mkdir(parents=True, exist_ok=True)
    OUT_MD.write_text("\n".join(lines), encoding="utf-8")
    print(f"\nWrote {OUT_MD}")


if __name__ == "__main__":
    main()
