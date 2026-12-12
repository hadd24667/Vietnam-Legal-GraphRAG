# -*- coding: utf-8 -*-
"""Context collection and organization service for BLHS GraphRAG."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict

from app.config import settings
from app.utils.paths import project_path
from scripts.retrieval import collect_context_blhs as collect_mod
from scripts.retrieval import organize_context_blhs as organize_mod


class ContextService:
    """Build selected evidence chunks and prompt-ready organized context."""

    def __init__(
        self,
        chunk_store: Dict[str, Dict[str, Any]],
        chunks_jsonl: Path | None = None,
    ) -> None:
        self.chunk_store = chunk_store
        self.chunks_jsonl = project_path(chunks_jsonl or settings.CHUNKS_JSONL)

    def collect_context(
        self,
        query: str,
        expansion: Dict[str, Any],
        max_chunks: int,
        include_additional_penalty: bool = True,
    ) -> Dict[str, Any]:
        candidates = collect_mod.extract_candidate_chunks(expansion)
        if not candidates:
            raise ValueError(
                "No candidate chunks found in expansion['supporting_chunks']. "
                "Check graph expansion output."
            )

        focus = collect_mod.infer_focus(
            query=query,
            expansion=expansion,
            candidates=candidates,
            chunk_store=self.chunk_store,
        )
        candidate_records = collect_mod.build_candidate_records(
            candidates=candidates,
            chunk_store=self.chunk_store,
            focus=focus,
            query=query,
        )
        selected_chunks, rejected_chunks = collect_mod.select_context_chunks(
            records=candidate_records,
            focus=focus,
            max_chunks=max_chunks,
            query=query,
            include_additional_penalty=include_additional_penalty,
        )
        return collect_mod.build_context_payload(
            query=query,
            expansion_json=Path("<in-memory-expansion>"),
            chunks_jsonl=self.chunks_jsonl,
            expansion=expansion,
            focus=focus,
            candidate_records=candidate_records,
            selected_chunks=selected_chunks,
            rejected_chunks=rejected_chunks,
        )

    def organize_context(
        self,
        context_payload: Dict[str, Any],
        max_text_len: int | None = None,
        include_generation_instructions: bool = True,
    ) -> Dict[str, Any]:
        selected_chunks = context_payload.get("selected_chunks") or []
        if not selected_chunks:
            raise ValueError("No selected_chunks found in context payload.")

        max_text_len = max_text_len or settings.DEFAULT_CONTEXT_TEXT_LEN
        focus_summary = organize_mod.build_focus_summary(context_payload.get("focus") or {})
        organized_context, normalized_chunks = organize_mod.organize_chunks(
            selected_chunks=selected_chunks,
            max_text_len=max_text_len,
        )
        prompt_context = organize_mod.build_prompt_context(
            query=context_payload.get("query") or "",
            focus_summary=focus_summary,
            organized_context=organized_context,
            include_generation_instructions=include_generation_instructions,
        )
        return organize_mod.build_payload(
            input_payload=context_payload,
            input_json=Path("<in-memory-context>"),
            focus_summary=focus_summary,
            organized_context=organized_context,
            normalized_chunks=normalized_chunks,
            prompt_context=prompt_context,
        )
