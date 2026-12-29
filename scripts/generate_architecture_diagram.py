"""Generate a clean RAG architecture diagram PNG using matplotlib."""

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

OUT = Path(__file__).resolve().parent.parent / "docs" / "assets" / "architecture_diagram.png"
OUT.parent.mkdir(parents=True, exist_ok=True)


def draw_box(ax, x, y, w, h, title, subtitle, fc="#eff6ff", ec="#1d4ed8", tc="#0f172a"):
    box = FancyBboxPatch(
        (x, y), w, h,
        boxstyle="round,pad=0.02,rounding_size=0.06",
        facecolor=fc, edgecolor=ec, linewidth=1.4,
    )
    ax.add_patch(box)
    ax.text(x + w / 2, y + h * 0.63, title, ha="center", va="center", fontsize=9.2, fontweight="bold", color=tc)
    ax.text(x + w / 2, y + h * 0.30, subtitle, ha="center", va="center", fontsize=7.6, color="#475569")


def arrow(ax, x1, y1, x2, y2, color="#475569"):
    arr = FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="-|>", mutation_scale=12, linewidth=1.3, color=color)
    ax.add_patch(arr)


def main():
    fig, ax = plt.subplots(figsize=(11.5, 5.8))
    ax.set_xlim(0, 12)
    ax.set_ylim(0, 6.2)
    ax.axis("off")

    ax.text(6.0, 5.8, "DriftGuard — Version-Aware Hybrid RAG Architecture", ha="center", fontsize=13.5, fontweight="bold", color="#0f172a")
    ax.text(6.0, 5.42, "Offline Indexing Pipeline (Top)  |  Online Query & Grounded Generation Pipeline (Bottom)", ha="center", fontsize=9, color="#64748b")

    # Section labels
    ax.text(0.4, 4.92, "1. INGESTION & INDEXING", fontsize=8.5, fontweight="bold", color="#1d4ed8")
    draw_box(ax, 0.4, 3.6, 2.0, 1.05, "Documents", "PDF · DOCX · TXT · MD\nLangChain Loaders", fc="#f8fafc", ec="#64748b")
    draw_box(ax, 2.9, 3.6, 2.1, 1.05, "Preprocess & Tag", "Clean text · Page #\nCategory · v1/v2/v3", fc="#eff6ff", ec="#1d4ed8")
    draw_box(ax, 5.5, 3.6, 2.1, 1.05, "Chunking", "RecursiveCharacter\n500 chars / 80 overlap", fc="#eff6ff", ec="#1d4ed8")
    draw_box(ax, 8.1, 4.05, 1.8, 0.8, "HF Embeddings", "BAAI/bge-small-en\n384-dim vectors", fc="#ecfdf5", ec="#059669")
    draw_box(ax, 10.2, 4.05, 1.45, 0.8, "FAISS Index", "Persisted cosine\nvector store", fc="#ecfdf5", ec="#059669")
    draw_box(ax, 8.1, 3.05, 3.55, 0.72, "BM25 Lexical Index", "Exact token match (CVEs, error codes, headers)", fc="#fefce8", ec="#ca8a04")

    arrow(ax, 2.42, 4.12, 2.88, 4.12)
    arrow(ax, 5.02, 4.12, 5.48, 4.12)
    arrow(ax, 7.62, 4.25, 8.08, 4.45)
    arrow(ax, 9.92, 4.45, 10.18, 4.45)
    arrow(ax, 7.62, 3.90, 8.08, 3.41)

    # Divider line
    ax.plot([0.3, 11.7], [2.62, 2.62], linestyle="--", linewidth=0.9, color="#cbd5e1")

    # Online Query Pipeline
    ax.text(0.4, 2.25, "2. QUERY, HYBRID RETRIEVAL & GROUNDED GENERATION", fontsize=8.5, fontweight="bold", color="#0f172a")
    draw_box(ax, 0.4, 0.85, 1.9, 1.05, "User Query", "+ Version & Category\nmetadata filters", fc="#f8fafc", ec="#64748b")
    draw_box(ax, 2.75, 0.85, 2.1, 1.05, "Hybrid Retriever", "FAISS + BM25\nRRF Fusion (k=60)", fc="#eff6ff", ec="#1d4ed8")
    draw_box(ax, 5.3, 0.85, 1.95, 1.05, "Guardrail Check", "Min cosine sim ≥ 0.66\nElse refuse cleanly", fc="#fef2f2", ec="#dc2626")
    draw_box(ax, 7.7, 0.85, 2.0, 1.05, "LangChain LLM", "Gemini → Groq →\nLocal HF (Qwen2.5)", fc="#f5f3ff", ec="#7c3aed")
    draw_box(ax, 10.15, 0.85, 1.5, 1.05, "FastAPI + UI", "Cited answer &\nchunk trace", fc="#ecfdf5", ec="#059669")

    arrow(ax, 2.32, 1.38, 2.73, 1.38)
    arrow(ax, 4.87, 1.38, 5.28, 1.38)
    arrow(ax, 7.27, 1.38, 7.68, 1.38)
    arrow(ax, 9.72, 1.38, 10.13, 1.38)

    # Index feed arrows into Hybrid Retriever
    arrow(ax, 10.9, 4.03, 3.9, 1.92, color="#059669")
    arrow(ax, 9.85, 3.03, 4.2, 1.92, color="#ca8a04")

    ax.text(6.0, 0.25, "Every response returns: Confidence badge (GROUNDED / PARTIAL / INSUFFICIENT_EVIDENCE), [source | p.X] citations, and rank trace.", ha="center", fontsize=8, color="#475569")

    fig.tight_layout()
    fig.savefig(OUT, dpi=160, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(f"Saved architecture diagram: {OUT}")


if __name__ == "__main__":
    main()
