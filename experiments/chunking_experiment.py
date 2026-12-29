"""Benchmark chunk size/overlap configs and retrieval modes (Vector vs BM25 vs Hybrid RRF)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from langchain_community.vectorstores import FAISS

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.chunking import chunk_documents
from app.config import CHUNK_EXP_RESULTS_PATH, SAMPLE_DOCS_DIR, UPLOAD_DOCS_DIR
from app.ingestion import load_documents_from_dirs
from app.retriever import HybridRetriever
from app.vectorstore import get_embedding_model

ASSETS_DIR = ROOT / "docs" / "assets"
ASSETS_DIR.mkdir(parents=True, exist_ok=True)
EVAL_PATH = ROOT / "tests" / "eval_questions.json"

CHUNK_CONFIGS = [
    ("small_250_40", 250, 40),
    ("balanced_500_80", 500, 80),
    ("medium_800_120", 800, 120),
    ("large_1200_200", 1200, 200),
]


def _score_retrieval(retriever: HybridRetriever, questions: list[dict], mode: str = "hybrid", k: int = 3) -> tuple[float, float]:
    answerable = [q for q in questions if q["answerable"]]
    hits = 0
    rr_sum = 0.0

    for q in answerable:
        retrieved = retriever.retrieve(q["question"], top_k=k, mode=mode)
        found_rank = None
        expected_src = q["expected_source"]
        expected_kws = [kw.lower() for kw in q["expected_keywords"]]

        for rank, ch in enumerate(retrieved, start=1):
            src_match = ch.metadata.get("filename") == expected_src
            kw_match = any(kw in ch.content.lower() for kw in expected_kws) if expected_kws else True
            if src_match and kw_match:
                found_rank = rank
                break

        if found_rank is not None:
            hits += 1
            rr_sum += 1.0 / found_rank

    n = len(answerable)
    return hits / n, rr_sum / n


def main() -> None:
    raw_docs, _ = load_documents_from_dirs([SAMPLE_DOCS_DIR, UPLOAD_DOCS_DIR])
    questions = json.loads(EVAL_PATH.read_text(encoding="utf-8"))
    embeddings = get_embedding_model()

    results = []
    default_retriever = None

    for label, size, overlap in CHUNK_CONFIGS:
        chunks = chunk_documents(raw_docs, chunk_size=size, chunk_overlap=overlap)
        vs = FAISS.from_documents(chunks, embeddings)
        retriever = HybridRetriever(vs, chunks)
        hit3, mrr = _score_retrieval(retriever, questions, mode="hybrid", k=3)
        results.append(
            {
                "label": label,
                "chunk_size": size,
                "chunk_overlap": overlap,
                "num_chunks": len(chunks),
                "hit_at_3": round(hit3, 4),
                "mrr": round(mrr, 4),
            }
        )
        print(f"{label:18s} | chunks={len(chunks):3d} | Hit@3={hit3:.3f} | MRR={mrr:.3f}")
        if label == "balanced_500_80":
            default_retriever = retriever

    CHUNK_EXP_RESULTS_PATH.write_text(json.dumps(results, indent=2), encoding="utf-8")

    # Plot 1: Chunking experiment
    labels = [f"{r['chunk_size']}/{r['chunk_overlap']}\n({r['num_chunks']} chunks)" for r in results]
    hit_vals = [r["hit_at_3"] * 100 for r in results]
    mrr_vals = [r["mrr"] * 100 for r in results]

    x = range(len(labels))
    width = 0.36
    fig, ax = plt.subplots(figsize=(7.5, 4.2))
    ax.bar([i - width / 2 for i in x], hit_vals, width, label="Hit@3 (%)", color="#1d4ed8")
    ax.bar([i + width / 2 for i in x], mrr_vals, width, label="MRR (×100)", color="#0ea5e9")
    ax.set_xticks(list(x))
    ax.set_xticklabels(labels, fontsize=9)
    ax.set_ylim(0, 112)
    ax.set_ylabel("Score")
    ax.set_title("Chunk Size / Overlap Impact on Hybrid Retrieval (Top-3)")
    ax.legend(frameon=False, loc="lower right")
    ax.grid(axis="y", linestyle="--", alpha=0.35)
    for i, (h, m) in enumerate(zip(hit_vals, mrr_vals)):
        ax.text(i - width / 2, h + 1.5, f"{h:.0f}%", ha="center", fontsize=8)
        ax.text(i + width / 2, m + 1.5, f"{m:.0f}", ha="center", fontsize=8)
    fig.tight_layout()
    fig.savefig(ASSETS_DIR / "chunking_experiment.png", dpi=150)
    plt.close(fig)

    # Plot 2: Vector vs BM25 vs Hybrid RRF on default 500/80 config
    mode_metrics = {}
    for mode in ("vector", "bm25", "hybrid"):
        h3, mrr = _score_retrieval(default_retriever, questions, mode=mode, k=3)
        mode_metrics[mode] = {"hit_at_3": round(h3, 4), "mrr": round(mrr, 4)}
        print(f"MODE {mode:8s} | Hit@3={h3:.3f} | MRR={mrr:.3f}")

    (ROOT / "experiments" / "retrieval_modes.json").write_text(json.dumps(mode_metrics, indent=2), encoding="utf-8")

    mode_labels = ["Vector Only\n(FAISS)", "BM25 Only\n(Keyword)", "Hybrid RRF\n(FAISS + BM25)"]
    m_hit = [mode_metrics[m]["hit_at_3"] * 100 for m in ("vector", "bm25", "hybrid")]
    m_mrr = [mode_metrics[m]["mrr"] * 100 for m in ("vector", "bm25", "hybrid")]

    x2 = range(3)
    fig2, ax2 = plt.subplots(figsize=(6.8, 4.0))
    ax2.bar([i - width / 2 for i in x2], m_hit, width, label="Hit@3 (%)", color="#1d4ed8")
    ax2.bar([i + width / 2 for i in x2], m_mrr, width, label="MRR (×100)", color="#16a34a")
    ax2.set_xticks(list(x2))
    ax2.set_xticklabels(mode_labels, fontsize=9)
    ax2.set_ylim(0, 112)
    ax2.set_ylabel("Score")
    ax2.set_title("Retrieval Mode Comparison (Chunk 500 / Overlap 80)")
    ax2.legend(frameon=False, loc="lower right")
    ax2.grid(axis="y", linestyle="--", alpha=0.35)
    for i, (h, m) in enumerate(zip(m_hit, m_mrr)):
        ax2.text(i - width / 2, h + 1.5, f"{h:.0f}%", ha="center", fontsize=8)
        ax2.text(i + width / 2, m + 1.5, f"{m:.0f}", ha="center", fontsize=8)
    fig2.tight_layout()
    fig2.savefig(ASSETS_DIR / "retrieval_metrics.png", dpi=150)
    plt.close(fig2)


if __name__ == "__main__":
    main()
