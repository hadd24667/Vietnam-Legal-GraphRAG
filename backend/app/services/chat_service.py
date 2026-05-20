# -*- coding: utf-8 -*-
"""Top-level persistent-service GraphRAG chat orchestration."""

from __future__ import annotations

import asyncio
import time
from pathlib import Path
from typing import Any, Dict, Optional

from app.config import settings
from app.schemas import ChatResponse
from app.services.context_service import ContextService
from app.services.graph_service import GraphService, get_graph_service
from app.services.llm_service import LLMService
from app.services.retrieval_service import RetrievalService, get_retrieval_service
from scripts.retrieval import run_online_graphrag_blhs as response_mod


class ChatService:
    """Orchestrates retrieval, graph expansion, context assembly, and generation."""

    def __init__(
        self,
        retrieval_service: Optional[RetrievalService] = None,
        graph_service: Optional[GraphService] = None,
        llm_service: Optional[LLMService] = None,
    ) -> None:
        self.retrieval_service = retrieval_service or get_retrieval_service()
        self.graph_service = graph_service or get_graph_service()
        self.context_service = ContextService(self.retrieval_service.chunk_metadata)
        self.llm_service = llm_service or LLMService()

    async def run_chat(
        self,
        query: str,
        provider: str,
        model: str,
        max_chunks: int,
        stream: bool,
        debug: bool,
        temperature: float,
        max_tokens: int,
    ) -> ChatResponse:
        return await asyncio.to_thread(
            self._run_chat_sync,
            query,
            provider,
            model,
            max_chunks,
            stream,
            debug,
            temperature,
            max_tokens,
        )

    def _run_chat_sync(
        self,
        query: str,
        provider: str,
        model: str,
        max_chunks: int,
        stream: bool,
        debug: bool,
        temperature: float,
        max_tokens: int,
    ) -> ChatResponse:
        request_id = response_mod.generate_request_id()
        timings: Dict[str, float] = {}
        pipeline_start = time.perf_counter()
        failed_stage = "unknown"

        try:
            failed_stage = "hybrid_retrieval"
            t = time.perf_counter()
            retrieval = self.retrieval_service.retrieve(
                query=query,
                top_k=settings.DEFAULT_FINAL_TOP_K,
                bm25_top_n=settings.DEFAULT_BM25_TOP_N,
                dense_top_n=settings.DEFAULT_DENSE_TOP_N,
            )
            timings["retrieval_seconds"] = round(time.perf_counter() - t, 4)
            for key, value in (retrieval.get("timing") or {}).items():
                timings[f"retrieval_{key}"] = value

            seed_chunk_ids = [
                item["chunk_id"]
                for item in retrieval.get("results", [])[: settings.DEFAULT_GROUNDING_TOP_K]
                if item.get("chunk_id")
            ]

            failed_stage = "graph_grounding"
            t = time.perf_counter()
            grounding = self.graph_service.ground_chunks(seed_chunk_ids)
            timings["grounding_seconds"] = round(time.perf_counter() - t, 4)

            failed_stage = "graph_expansion"
            t = time.perf_counter()
            expansion = self.graph_service.expand(
                grounding=grounding,
                max_hops=settings.DEFAULT_MAX_HOPS,
            )
            timings["expansion_seconds"] = round(time.perf_counter() - t, 4)

            failed_stage = "collect_context"
            t = time.perf_counter()
            context = self.context_service.collect_context(
                query=query,
                expansion=expansion,
                max_chunks=max_chunks,
            )
            timings["collect_context_seconds"] = round(time.perf_counter() - t, 4)

            failed_stage = "organize_context"
            t = time.perf_counter()
            organized = self.context_service.organize_context(context)
            timings["organize_context_seconds"] = round(time.perf_counter() - t, 4)

            failed_stage = "answer_generation"
            t = time.perf_counter()
            answer = self.llm_service.generate(
                organized_context=organized,
                provider=provider,
                model=model,
                stream=stream,
                temperature=temperature,
                max_tokens=max_tokens,
                timeout=settings.DEFAULT_TIMEOUT,
            )
            timings["answer_generation_seconds"] = round(time.perf_counter() - t, 4)
            timings["total_seconds"] = round(time.perf_counter() - pipeline_start, 4)

            response_data = self._build_final_response(
                query=query,
                provider=provider,
                model=model,
                request_id=request_id,
                timings=timings,
                debug=debug,
                retrieval=retrieval,
                grounding=grounding,
                expansion=expansion,
                context=context,
                organized=organized,
                answer=answer,
            )
            return ChatResponse(**{k: v for k, v in response_data.items() if k in ChatResponse.model_fields})

        except Exception as exc:
            timings["total_seconds"] = round(time.perf_counter() - pipeline_start, 4)
            error_response = response_mod.build_error_response(
                query=query,
                request_id=request_id,
                runtime_dir=Path("<in-memory>"),
                provider=provider,
                model=model,
                failed_stage=failed_stage,
                error=str(exc),
                timings=timings,
                artifact_paths={},
            )
            return ChatResponse(**{k: v for k, v in error_response.items() if k in ChatResponse.model_fields})

    def _build_final_response(
        self,
        query: str,
        provider: str,
        model: str,
        request_id: str,
        timings: Dict[str, float],
        debug: bool,
        retrieval: Dict[str, Any],
        grounding: Dict[str, Any],
        expansion: Dict[str, Any],
        context: Dict[str, Any],
        organized: Dict[str, Any],
        answer: Dict[str, Any],
    ) -> Dict[str, Any]:
        answer_text = answer.get("answer", "") or ""
        citations = response_mod.build_citations(answer)
        focus_summary = response_mod.build_focus_summary(context, answer)
        selected_chunks = context.get("selected_chunks") or []

        response: Dict[str, Any] = {
            "success": True,
            "query": query,
            "answer": answer_text,
            "citations": citations,
            "focus_summary": focus_summary,
            "provider": provider,
            "model": model,
            "request_id": request_id,
            "timestamp": response_mod.now_iso(),
            "timing": timings,
            "selected_chunks": response_mod.compact_selected_chunks(selected_chunks),
            "artifact_paths": None,
        }

        if debug:
            response["organized_context"] = organized.get("organized_context", {})
            response["prompt_context"] = organized.get("prompt_context")
            response["answer_guidelines"] = organized.get("answer_guidelines")
            response["raw_answer_result"] = answer
            response["raw_context_stats"] = {
                **(context.get("stats") or {}),
                "retrieval_cache_hit": retrieval.get("cache_hit"),
                "grounding_stats": grounding.get("stats"),
                "expansion_stats": expansion.get("stats"),
            }
        else:
            response["organized_context"] = {
                "group_counts": (organized.get("stats") or {}).get("group_counts")
            }
            response["prompt_context"] = response_mod.compact_text(
                organized.get("prompt_context") or "",
                1200,
            )

        return response


_chat_service: ChatService | None = None


def get_chat_service() -> ChatService:
    global _chat_service
    if _chat_service is None:
        _chat_service = ChatService()
    return _chat_service


def close_chat_service() -> None:
    global _chat_service
    if _chat_service is not None:
        _chat_service.graph_service.close()
