"""FastAPI backend serving the DriftGuard RAG API and lightweight web UI."""

from __future__ import annotations

import json
import shutil
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.config import (
    BASE_DIR,
    CHUNK_EXP_RESULTS_PATH,
    CHUNK_OVERLAP,
    CHUNK_SIZE,
    EMBEDDING_MODEL_NAME,
    SUPPORTED_EXTENSIONS,
    TOP_K_FINAL,
    UPLOAD_DOCS_DIR,
)
from app.llm import list_provider_status
from app.pipeline import answer_question
from app.retriever import HybridRetriever
from app.vectorstore import build_and_persist_index, load_or_build_index

FRONTEND_DIR = BASE_DIR / "frontend"
DOCS_ASSETS_DIR = BASE_DIR / "docs" / "assets"


class AppState:
    vectorstore = None
    chunks = []
    registry = []
    retriever: HybridRetriever | None = None


state = AppState()


def _refresh_state(rebuild: bool = False) -> None:
    if rebuild:
        vs, chunks, registry = build_and_persist_index()
    else:
        vs, chunks, registry = load_or_build_index()
    state.vectorstore = vs
    state.chunks = chunks
    state.registry = registry
    state.retriever = HybridRetriever(vs, chunks)


@asynccontextmanager
async def lifespan(_: FastAPI):
    _refresh_state(rebuild=False)
    yield


app = FastAPI(
    title="DriftGuard RAG API",
    description="Version-aware Hybrid RAG Copilot for API release notes, migrations, security advisories, and lifecycle policies.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class QueryRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=1000)
    top_k: int = Field(default=TOP_K_FINAL, ge=1, le=8)
    retrieval_mode: Literal["hybrid", "vector", "bm25"] = "hybrid"
    provider: Literal["auto", "gemini", "groq", "local_hf", "extractive"] = "auto"
    api_version: Literal["all", "v1", "v2", "v3"] = "all"
    doc_category: Literal["all", "release_notes", "migration", "security", "policy", "general"] = "all"


@app.get("/api/health")
def health_check():
    return {
        "status": "ok",
        "documents_indexed": len(state.registry),
        "chunks_indexed": len(state.chunks),
        "embedding_model": EMBEDDING_MODEL_NAME,
        "chunk_size": CHUNK_SIZE,
        "chunk_overlap": CHUNK_OVERLAP,
    }


@app.get("/api/providers")
def get_providers():
    return {"providers": list_provider_status()}


@app.get("/api/documents")
def list_documents():
    return {
        "documents": state.registry,
        "total_chunks": len(state.chunks),
    }


@app.post("/api/query")
def query_rag(req: QueryRequest):
    if state.retriever is None:
        _refresh_state(rebuild=False)
    return answer_question(
        retriever=state.retriever,
        question=req.question.strip(),
        top_k=req.top_k,
        retrieval_mode=req.retrieval_mode,
        provider=req.provider,
        api_version=req.api_version,
        doc_category=req.doc_category,
    )


@app.post("/api/upload")
async def upload_document(file: UploadFile = File(...)):
    if not file.filename:
        raise HTTPException(status_code=400, detail="Missing filename.")
    safe_name = Path(file.filename).name
    ext = Path(safe_name).suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{ext}'. Allowed: {sorted(SUPPORTED_EXTENSIONS)}",
        )
    dest = UPLOAD_DOCS_DIR / safe_name
    with dest.open("wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    _refresh_state(rebuild=True)
    return {
        "status": "uploaded_and_indexed",
        "filename": safe_name,
        "documents_indexed": len(state.registry),
        "chunks_indexed": len(state.chunks),
    }


@app.post("/api/reindex")
def reindex():
    _refresh_state(rebuild=True)
    return {
        "status": "reindexed",
        "documents_indexed": len(state.registry),
        "chunks_indexed": len(state.chunks),
    }


@app.get("/api/experiments/chunking")
def get_chunking_experiment():
    if not CHUNK_EXP_RESULTS_PATH.exists():
        return {"available": False, "results": []}
    return {
        "available": True,
        "results": json.loads(CHUNK_EXP_RESULTS_PATH.read_text(encoding="utf-8")),
    }


if DOCS_ASSETS_DIR.exists():
    app.mount("/assets", StaticFiles(directory=str(DOCS_ASSETS_DIR)), name="assets")

if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")


@app.get("/")
def serve_index():
    index_file = FRONTEND_DIR / "index.html"
    if not index_file.exists():
        raise HTTPException(status_code=404, detail="Frontend not found.")
    return FileResponse(str(index_file))
