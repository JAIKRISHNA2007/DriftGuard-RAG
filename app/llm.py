"""Switchable LangChain LLM layer with automatic fallback.

Fallback order when provider='auto':
1. Gemini (gemini-2.5-flash) via langchain-google-genai
2. Groq (llama-3.3-70b-versatile) via langchain-groq
3. Local Hugging Face (Qwen/Qwen2.5-1.5B-Instruct) via langchain-huggingface (when ENABLE_LOCAL_HF=true)
4. Extractive evidence fallback (returns concise grounded excerpts when no LLM credentials are configured)
"""

from __future__ import annotations

from functools import lru_cache
from typing import Any

from app.config import (
    ENABLE_LOCAL_HF,
    GEMINI_API_KEY,
    GEMINI_MODEL,
    GROQ_API_KEY,
    GROQ_MODEL,
    LOCAL_HF_MODEL,
)


def list_provider_status() -> list[dict[str, Any]]:
    return [
        {
            "id": "gemini",
            "label": f"Gemini ({GEMINI_MODEL})",
            "configured": bool(GEMINI_API_KEY),
            "mode": "api",
        },
        {
            "id": "groq",
            "label": f"Groq ({GROQ_MODEL})",
            "configured": bool(GROQ_API_KEY),
            "mode": "api",
        },
        {
            "id": "local_hf",
            "label": f"Local HF ({LOCAL_HF_MODEL})",
            "configured": ENABLE_LOCAL_HF,
            "mode": "local",
        },
        {
            "id": "extractive",
            "label": "Extractive Grounded Mode (no API key)",
            "configured": True,
            "mode": "offline_fallback",
        },
    ]


def _build_gemini():
    from langchain_google_genai import ChatGoogleGenerativeAI

    return ChatGoogleGenerativeAI(
        model=GEMINI_MODEL,
        google_api_key=GEMINI_API_KEY,
        temperature=0.1,
    )


def _build_groq():
    from langchain_groq import ChatGroq

    return ChatGroq(
        model=GROQ_MODEL,
        api_key=GROQ_API_KEY,
        temperature=0.1,
    )


@lru_cache(maxsize=1)
def _build_local_hf():
    from langchain_huggingface import ChatHuggingFace, HuggingFacePipeline
    from transformers import AutoModelForCausalLM, AutoTokenizer, pipeline

    tokenizer = AutoTokenizer.from_pretrained(LOCAL_HF_MODEL)
    model = AutoModelForCausalLM.from_pretrained(LOCAL_HF_MODEL)
    gen_pipe = pipeline(
        "text-generation",
        model=model,
        tokenizer=tokenizer,
        max_new_tokens=220,
        do_sample=False,
        return_full_text=False,
    )
    hf_pipe = HuggingFacePipeline(pipeline=gen_pipe)
    return ChatHuggingFace(llm=hf_pipe)


def get_llm_candidates(preferred: str = "auto") -> list[tuple[str, Any]]:
    """Return ordered (provider_id, runnable_or_none) candidates based on config."""
    preferred = (preferred or "auto").lower()
    if preferred == "extractive":
        return [("extractive", None)]

    order = ["gemini", "groq", "local_hf"] if preferred == "auto" else [preferred]
    candidates: list[tuple[str, Any]] = []

    for name in order:
        if name == "gemini" and GEMINI_API_KEY:
            candidates.append(("gemini", _build_gemini))
        elif name == "groq" and GROQ_API_KEY:
            candidates.append(("groq", _build_groq))
        elif name == "local_hf" and ENABLE_LOCAL_HF:
            candidates.append(("local_hf", _build_local_hf))

    if preferred == "auto" or not candidates:
        candidates.append(("extractive", None))
    return candidates


def invoke_with_fallback(prompt_value: Any, preferred: str = "auto") -> tuple[str | None, str, str | None]:
    """Invoke LangChain LLM candidates in order.

    Returns (generated_text_or_none, used_provider_id, fallback_error_or_none).
    """
    last_error: str | None = None
    for provider_id, builder in get_llm_candidates(preferred):
        if builder is None:
            return None, "extractive", last_error
        try:
            llm = builder()
            result = llm.invoke(prompt_value)
            raw_content = result.content if hasattr(result, "content") else result
            if isinstance(raw_content, list):
                parts = [
                    item["text"] if isinstance(item, dict) and "text" in item else str(item)
                    for item in raw_content
                    if not isinstance(item, dict) or item.get("type", "text") == "text"
                ]
                text = "\n".join(parts)
            else:
                text = str(raw_content)
            return text.strip(), provider_id, last_error
        except Exception as exc:  # pragma: no cover - runtime provider failover
            last_error = f"{provider_id}: {exc}"
            continue
    return None, "extractive", last_error
