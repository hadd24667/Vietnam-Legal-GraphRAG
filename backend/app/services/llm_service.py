# -*- coding: utf-8 -*-
"""Direct LLM generation service for BLHS GraphRAG."""

from __future__ import annotations

import logging
import os
import time
from datetime import datetime
from typing import Any, Dict

import requests

from app.config import settings
from scripts.retrieval import answer_generation_blhs as answer_mod


def available_models() -> dict[str, list[str]]:
    """List configured providers and put the preferred choices first."""
    providers = {}
    if settings.NINE_ROUTER_ENDPOINT and settings.NINE_ROUTER_MODEL:
        providers["9router"] = [settings.NINE_ROUTER_MODEL]
    if os.getenv("GROQ_API_KEY"):
        providers["groq"] = list(dict.fromkeys([settings.GROQ_MODEL, "llama-3.3-70b-versatile", "llama-3.1-8b-instant"]))

    try:
        response = requests.get(f"{settings.OLLAMA_URL}/api/tags", timeout=3)
        response.raise_for_status()
        installed = [model["name"] for model in response.json()["models"]]
        if installed:
            providers["ollama"] = sorted(installed, key=lambda name: name != settings.OLLAMA_MODEL)
    except (requests.RequestException, ValueError, KeyError) as exc:
        logging.getLogger(__name__).warning("Could not list Ollama models: %s", exc)

    return dict(sorted(providers.items(), key=lambda item: item[0] != settings.DEFAULT_PROVIDER))


class LLMService:
    """Generate answers without invoking answer_generation_blhs.py as a subprocess."""

    def generate(
        self,
        organized_context: Dict[str, Any],
        provider: str,
        model: str,
        stream: bool = False,
        temperature: float = 0.0,
        max_tokens: int = 512,
        timeout: int | None = None,
    ) -> Dict[str, Any]:
        timeout = timeout or settings.DEFAULT_TIMEOUT
        system_prompt = answer_mod.build_system_prompt()
        user_prompt = answer_mod.build_user_prompt(organized_context)
        started_at = datetime.now().isoformat(timespec="seconds")
        t0 = time.perf_counter()

        if provider == "ollama":
            answer, raw_response = answer_mod.call_ollama_generate(
                prompt=user_prompt,
                system_prompt=system_prompt,
                model=model,
                ollama_url=settings.OLLAMA_URL,
                temperature=temperature,
                max_tokens=max_tokens,
                stream=stream,
                timeout=timeout,
            )
        elif provider == "groq":
            answer, raw_response = answer_mod.call_groq_chat(
                prompt=user_prompt,
                system_prompt=system_prompt,
                model=model,
                api_key=None,
                base_url="https://api.groq.com/openai/v1",
                temperature=temperature,
                max_tokens=max_tokens,
                timeout=timeout,
                stream=stream,
            )
        elif provider == "9router":
            if not settings.NINE_ROUTER_ENDPOINT or not settings.NINE_ROUTER_MODEL:
                raise ValueError("Set NINE_ROUTER_ENDPOINT and NINE_ROUTER_MODEL to use 9Router.")
            endpoint = settings.NINE_ROUTER_ENDPOINT.removesuffix("/chat/completions") + "/chat/completions"
            answer, raw_response = answer_mod.call_openai_chat(
                prompt=user_prompt,
                system_prompt=system_prompt,
                model=model,
                api_key=settings.NINE_ROUTER_API_KEY,
                endpoint=endpoint,
                temperature=temperature,
                max_tokens=max_tokens,
                timeout=timeout,
                provider_name="9Router",
                stream=stream,
            )
            if not answer:
                raise ValueError("9Router returned an empty answer.")
        else:
            raise ValueError(f"Unsupported provider: {provider}")

        wall_seconds = time.perf_counter() - t0
        finished_at = datetime.now().isoformat(timespec="seconds")
        citation_map = organized_context.get("citation_map") or []
        sanity = answer_mod.citation_sanity_check(answer, citation_map)

        usage: Dict[str, Any] = {}
        if provider in {"groq", "9router"}:
            usage = raw_response.get("usage") or {}
            if raw_response.get("stream"):
                usage = {
                    "stream": True,
                    "chunk_count": raw_response.get("chunk_count"),
                    "finish_reason": raw_response.get("finish_reason"),
                    "note": "Streaming responses may not include token usage.",
                }
        elif provider == "ollama":
            total_ns = raw_response.get("total_duration")
            eval_count = raw_response.get("eval_count")
            eval_duration_ns = raw_response.get("eval_duration")
            usage = {
                "prompt_eval_count": raw_response.get("prompt_eval_count"),
                "eval_count": eval_count,
                "total_duration_seconds": total_ns / 1e9 if total_ns else None,
                "eval_duration_seconds": eval_duration_ns / 1e9 if eval_duration_ns else None,
                "tokens_per_second": (
                    eval_count / (eval_duration_ns / 1e9)
                    if eval_count and eval_duration_ns
                    else None
                ),
            }

        return {
            "query": organized_context.get("query"),
            "provider": provider,
            "model": model,
            "answer": answer,
            "citation_map": citation_map,
            "focus_summary": organized_context.get("focus_summary"),
            "answer_guidelines": organized_context.get("answer_guidelines"),
            "citation_sanity_check": sanity,
            "timing": {
                "started_at": started_at,
                "finished_at": finished_at,
                "wall_seconds": round(wall_seconds, 4),
            },
            "usage": usage,
            "generation_options": {
                "temperature": temperature,
                "max_tokens": max_tokens,
            },
            "raw_response": raw_response,
        }
