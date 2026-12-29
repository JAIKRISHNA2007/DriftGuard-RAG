"""End-to-end LangChain RAG pipeline with grounded prompting and refusal guardrails."""

from __future__ import annotations

import re
import time

from langchain_core.prompts import ChatPromptTemplate

from app.config import (
    MIN_RELEVANCE_SCORE,
    STRONG_RELEVANCE_SCORE,
    TOP_K_FINAL,
)
from app.llm import invoke_with_fallback
from app.retriever import HybridRetriever, RetrievedChunk

REFUSAL_MESSAGE = "I could not find this information in the provided documents."

_STOPWORDS = {
    "the", "and", "for", "that", "this", "with", "from", "are", "was", "were",
    "what", "when", "where", "which", "who", "how", "does", "did", "can", "into",
    "about", "your", "you", "have", "has", "not", "all", "its", "api", "novapay",
}

RAG_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "You are DriftGuard, a technical assistant for API release notes, migrations, security advisories, and lifecycle policies. "
            "Follow these strict grounding rules:\n"
            "1. Answer ONLY using facts explicitly stated in the CONTEXT below.\n"
            "2. Do NOT extrapolate, guess, or bring in outside knowledge.\n"
            "3. Cite every key claim inline using the bracket format [filename | p.X] matching the context labels.\n"
            "4. If different API versions (v1, v2, v3) have different rules, state which version each rule applies to.\n"
            "5. If the answer is not present in the CONTEXT, respond strictly with:\n"
            f'"{REFUSAL_MESSAGE}"',
        ),
        (
            "human",
            "CONTEXT:\n{context}\n\nQUESTION: {question}\n\nProvide a concise, accurate, cited answer:",
        ),
    ]
)


def _format_context(chunks: list[RetrievedChunk]) -> str:
    blocks = []
    for idx, ch in enumerate(chunks, start=1):
        fname = ch.metadata.get("filename", "unknown")
        page = ch.metadata.get("page", 1)
        versions = ", ".join(ch.metadata.get("api_versions", ["all"]))
        category = ch.metadata.get("doc_category", "general")
        blocks.append(
            f"[Chunk {idx} | Source: {fname} | p.{page} | Category: {category} | Versions: {versions}]\n"
            f"{ch.content}"
        )
    return "\n\n---\n\n".join(blocks)


def _build_extractive_answer(question: str, chunks: list[RetrievedChunk]) -> str:
    """Deterministic sentence-level synthesis used when no API key/local LLM is active."""
    raw_terms = re.findall(r"[a-z0-9][a-z0-9_.\-/]*", question.lower())
    q_terms = {t for t in raw_terms if len(t) > 1 and t not in _STOPWORDS}
    scored_sentences: list[tuple[float, str, str]] = []

    for ch in chunks:
        citation = f"[{ch.metadata.get('filename', 'unknown')} | p.{ch.metadata.get('page', 1)}]"
        sentences = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9|`#])|\n+", ch.content)
        for sent in sentences:
            s = sent.strip()
            # Skip short fragments, markdown headers, divider rules, and table header rows
            if len(s) < 20 or s.startswith("#") or set(s) <= {"-", "|", " ", ":"}:
                continue
            if s.startswith("| API Version") or s.startswith("| Endpoint"):
                continue

            s_terms = set(re.findall(r"[a-z0-9][a-z0-9_.\-/]*", s.lower()))
            overlap = len(q_terms & s_terms)
            if overlap == 0 and q_terms:
                continue

            # Reward concrete numbers, dates, and error/CVE codes
            fact_bonus = 0.6 if re.search(r"\b\d{4}-\d{2}-\d{2}\b|\b[EW]\d{3,4}\b|CVE-\d{4}-\d+", s, re.I) else 0.0
            rank_bonus = 0.4 if (ch.vector_score or 0.0) >= STRONG_RELEVANCE_SCORE else 0.0
            scored_sentences.append((overlap * 1.5 + fact_bonus + rank_bonus + (ch.rrf_score * 10), s, citation))

    if not scored_sentences:
        top = chunks[0]
        cite = f"[{top.metadata.get('filename', 'unknown')} | p.{top.metadata.get('page', 1)}]"
        snippet = top.content[:420].strip()
        return f"Most relevant excerpt from the indexed documents:\n\n{snippet} {cite}"

    scored_sentences.sort(key=lambda x: x[0], reverse=True)
    picked: list[str] = []
    seen: set[str] = set()
    for _, sent, cite in scored_sentences:
        key = sent.lower()[:60]
        if key in seen:
            continue
        seen.add(key)
        picked.append(f"- {sent} {cite}")
        if len(picked) >= 5:
            break

    return "\n".join(picked)


def _has_exact_identifier_hit(question: str, chunks: list[RetrievedChunk]) -> bool:
    """Allow queries referencing exact CVEs/error codes present in the top BM25 hit."""
    ids = re.findall(r"\b(?:CVE-\d{4}-\d+|TLS-\d{4}-\d+|[EW]\d{3,4})\b", question, re.I)
    if not ids or not chunks:
        return False
    combined = " ".join(c.content.lower() for c in chunks[:2])
    return any(code.lower() in combined for code in ids)


def answer_question(
    retriever: HybridRetriever,
    question: str,
    top_k: int = TOP_K_FINAL,
    retrieval_mode: str = "hybrid",
    provider: str = "auto",
    api_version: str | None = None,
    doc_category: str | None = None,
) -> dict:
    """Execute the full RAG pipeline and return answer, citations, confidence, and traces."""
    t0 = time.perf_counter()

    chunks = retriever.retrieve(
        query=question,
        top_k=top_k,
        mode=retrieval_mode,
        api_version=api_version,
        doc_category=doc_category,
    )
    t_retrieve = (time.perf_counter() - t0) * 1000

    # Grounding guardrail: require sufficient semantic similarity OR exact identifier match
    top_vec_score = max((c.vector_score or 0.0) for c in chunks) if chunks else 0.0
    exact_match = _has_exact_identifier_hit(question, chunks)
    below_threshold = retrieval_mode in ("hybrid", "vector") and top_vec_score < MIN_RELEVANCE_SCORE and not exact_match

    if not chunks or below_threshold:
        total_ms = (time.perf_counter() - t0) * 1000
        return {
            "question": question,
            "answer": REFUSAL_MESSAGE,
            "confidence": "INSUFFICIENT_EVIDENCE",
            "top_vector_score": round(top_vec_score, 4),
            "provider_used": "guardrail",
            "fallback_note": None,
            "retrieval_mode": retrieval_mode,
            "filters": {"api_version": api_version or "all", "doc_category": doc_category or "all"},
            "citations": [],
            "retrieved_chunks": [c.to_dict() for c in chunks],
            "latency_ms": {"retrieval": round(t_retrieve, 1), "total": round(total_ms, 1)},
        }

    context_text = _format_context(chunks)
    prompt_val = RAG_PROMPT.invoke({"context": context_text, "question": question})

    generated_text, used_provider, fallback_error = invoke_with_fallback(prompt_val, preferred=provider)
    if generated_text is None:
        answer = _build_extractive_answer(question, chunks)
        used_provider = "extractive"
    else:
        answer = generated_text

    if REFUSAL_MESSAGE.lower() in answer.lower():
        confidence = "INSUFFICIENT_EVIDENCE"
    elif top_vec_score >= STRONG_RELEVANCE_SCORE or exact_match:
        confidence = "GROUNDED"
    else:
        confidence = "PARTIAL"

    seen_cites: set[tuple[str, int]] = set()
    citations: list[dict] = []
    for ch in chunks:
        fname = ch.metadata.get("filename", "unknown")
        page = int(ch.metadata.get("page", 1))
        if (fname, page) not in seen_cites:
            seen_cites.add((fname, page))
            citations.append(
                {
                    "filename": fname,
                    "page": page,
                    "doc_category": ch.metadata.get("doc_category", "general"),
                    "api_versions": ch.metadata.get("api_versions", ["all"]),
                    "rrf_score": round(ch.rrf_score, 5),
                }
            )

    total_ms = (time.perf_counter() - t0) * 1000
    return {
        "question": question,
        "answer": answer,
        "confidence": confidence,
        "top_vector_score": round(top_vec_score, 4),
        "provider_used": used_provider,
        "fallback_note": fallback_error,
        "retrieval_mode": retrieval_mode,
        "filters": {"api_version": api_version or "all", "doc_category": doc_category or "all"},
        "citations": citations,
        "retrieved_chunks": [c.to_dict() for c in chunks],
        "latency_ms": {"retrieval": round(t_retrieve, 1), "total": round(total_ms, 1)},
    }
