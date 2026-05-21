#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Organize collected BLHS context into a prompt-ready legal context skeleton.

Purpose:
    Lightweight context organization after collect_context_blhs.py.
    This script does NOT retrieve more chunks and does NOT call an LLM.
    It only restructures selected evidence chunks into a clean, cited context.

Input:
    --input-json:
        Output from collect_context_blhs.py, usually:
        data/eval/context/Q02_context.json

Output:
    JSON file containing:
        - query
        - focus
        - organized_context grouped by legal role
        - citation_map
        - prompt_context ready for answer generation
        - answer_guidelines
        - stats

Example:
    python scripts/retrieval/organize_context_blhs.py ^
      --input-json data/eval/context/Q02_context.json ^
      --output-json data/eval/context/Q02_organized_context.json
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


# Fix Windows console encoding for Vietnamese text.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")


# ---------------------------------------------------------------------
# Basic IO
# ---------------------------------------------------------------------


def read_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def save_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)


def compact_text(text: Any, max_len: int = 1200) -> str:
    text = re.sub(r"\s+", " ", str(text or "")).strip()
    if len(text) <= max_len:
        return text
    return text[: max_len - 1].rstrip() + "…"


# ---------------------------------------------------------------------
# Role grouping
# ---------------------------------------------------------------------


ROLE_TO_GROUP = {
    "qualifying_circumstance": "qualifying_circumstance",
    "penalty_clause": "main_penalty_frame",
    "penalty_frame": "semantic_penalty_frame",
    "additional_penalty": "additional_penalty",
    "primary_article": "primary_article",
    "crime_summary": "crime_summary",
    "legal_point": "other_support",
    "semantic_support": "other_support",
    "related_context": "other_support",
}


GROUP_ORDER = [
    "qualifying_circumstance",
    "main_penalty_frame",
    "semantic_penalty_frame",
    "additional_penalty",
    "primary_article",
    "crime_summary",
    "other_support",
]


GROUP_TITLES = {
    "qualifying_circumstance": "Tình tiết định khung / điểm trọng tâm",
    "main_penalty_frame": "Khung hình phạt chính",
    "semantic_penalty_frame": "Diễn giải semantic từ KG",
    "additional_penalty": "Hình phạt bổ sung",
    "primary_article": "Điều luật gốc / ngữ cảnh toàn điều",
    "crime_summary": "Tóm tắt tội danh",
    "other_support": "Căn cứ hỗ trợ khác",
}


PROMPT_SECTION_TITLES = {
    "qualifying_circumstance": "[Tình tiết định khung]",
    "main_penalty_frame": "[Khung hình phạt chính]",
    "semantic_penalty_frame": "[Diễn giải KG]",
    "additional_penalty": "[Hình phạt bổ sung]",
    "primary_article": "[Điều luật gốc]",
    "crime_summary": "[Tóm tắt tội danh]",
    "other_support": "[Căn cứ hỗ trợ khác]",
}


def group_for_role(role: Optional[str]) -> str:
    return ROLE_TO_GROUP.get(role or "", "other_support")


def build_focus_summary(focus: Dict[str, Any]) -> Dict[str, Any]:
    article_no = focus.get("article_no")
    clause_no = focus.get("clause_no")
    point_no = focus.get("point_no")
    circumstance = focus.get("circumstance")
    circumstance_citation = focus.get("circumstance_citation")

    parts = []
    if article_no:
        parts.append(f"Điều {article_no}")
    if clause_no:
        parts.append(f"khoản {clause_no}")
    if point_no:
        parts.append(f"điểm {point_no}")

    legal_focus = " ".join(parts).strip()

    return {
        "article_no": article_no,
        "clause_no": clause_no,
        "point_no": point_no,
        "circumstance": circumstance,
        "circumstance_id": focus.get("circumstance_id"),
        "circumstance_citation": circumstance_citation,
        "legal_focus_label": legal_focus or None,
    }


# ---------------------------------------------------------------------
# Citation and organization
# ---------------------------------------------------------------------


def make_citation_id(index: int) -> str:
    return f"[{index}]"


def normalize_chunk_for_output(
    chunk: Dict[str, Any],
    citation_id: str,
    max_text_len: int,
) -> Dict[str, Any]:
    text = chunk.get("text") or chunk.get("text_preview") or ""

    return {
        "citation_id": citation_id,
        "chunk_id": chunk.get("chunk_id"),
        "role": chunk.get("role"),
        "chunk_type": chunk.get("chunk_type"),
        "article_no": chunk.get("article_no"),
        "clause_no": chunk.get("clause_no"),
        "point_no": chunk.get("point_no"),
        "citation_label": chunk.get("citation_label"),
        "source_id": chunk.get("source_id"),
        "selection_reason": chunk.get("selection_reason"),
        "score": chunk.get("score"),
        "adjusted_score": chunk.get("adjusted_score"),
        "relations": chunk.get("relations") or [],
        "target_labels": chunk.get("target_labels") or [],
        "target_canonical_ids": chunk.get("target_canonical_ids") or [],
        "text": compact_text(text, max_text_len),
        "text_preview": compact_text(text, 450),
    }


def build_citation_map(normalized_chunks: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    citation_map = []

    for chunk in normalized_chunks:
        citation_map.append(
            {
                "citation_id": chunk.get("citation_id"),
                "chunk_id": chunk.get("chunk_id"),
                "role": chunk.get("role"),
                "citation_label": chunk.get("citation_label"),
                "source_id": chunk.get("source_id"),
                "article_no": chunk.get("article_no"),
                "clause_no": chunk.get("clause_no"),
                "point_no": chunk.get("point_no"),
                "text": chunk.get("text"),
                "text_preview": chunk.get("text_preview"),
            }
        )

    return citation_map


def organize_chunks(
    selected_chunks: List[Dict[str, Any]],
    max_text_len: int,
) -> Tuple[Dict[str, List[Dict[str, Any]]], List[Dict[str, Any]]]:
    """
    Preserve selected chunk order for citation numbering, then group by legal role.
    """
    organized = {group: [] for group in GROUP_ORDER}
    normalized_chunks: List[Dict[str, Any]] = []

    for idx, chunk in enumerate(selected_chunks, start=1):
        citation_id = make_citation_id(idx)
        normalized = normalize_chunk_for_output(chunk, citation_id, max_text_len)
        normalized_chunks.append(normalized)

        group = group_for_role(normalized.get("role"))
        organized.setdefault(group, []).append(normalized)

    return organized, normalized_chunks


# ---------------------------------------------------------------------
# Prompt context
# ---------------------------------------------------------------------


def format_focus_for_prompt(focus_summary: Dict[str, Any]) -> str:
    lines = []

    legal_focus = focus_summary.get("legal_focus_label")
    circumstance = focus_summary.get("circumstance")
    circumstance_citation = focus_summary.get("circumstance_citation")

    if legal_focus:
        lines.append(f"- Trọng tâm điều/khoản/điểm: {legal_focus}")
    if circumstance:
        lines.append(f"- Tình tiết/cụm pháp lý trọng tâm: {circumstance}")
    if circumstance_citation:
        lines.append(f"- Citation tình tiết: {circumstance_citation}")

    if not lines:
        lines.append("- Chưa xác định được focus pháp lý cụ thể từ context.")

    return "\n".join(lines)


def format_group_items_for_prompt(items: List[Dict[str, Any]]) -> str:
    lines = []

    for item in items:
        citation_id = item.get("citation_id")
        citation_label = item.get("citation_label") or "Không rõ citation"
        text = item.get("text") or ""
        role = item.get("role") or "unknown"

        lines.append(f"{citation_id} {citation_label} | role={role}")
        lines.append(f"Nội dung: {text}")

    return "\n".join(lines)


def build_prompt_context(
    query: str,
    focus_summary: Dict[str, Any],
    organized_context: Dict[str, List[Dict[str, Any]]],
    include_generation_instructions: bool = True,
) -> str:
    blocks = []

    blocks.append("[Câu hỏi]")
    blocks.append(query.strip())

    blocks.append("\n[Trọng tâm pháp lý đã grounding]")
    blocks.append(format_focus_for_prompt(focus_summary))

    for group in GROUP_ORDER:
        items = organized_context.get(group) or []
        if not items:
            continue

        blocks.append(f"\n{PROMPT_SECTION_TITLES[group]}")
        blocks.append(format_group_items_for_prompt(items))

    if include_generation_instructions:
        blocks.append("\n[Yêu cầu khi sinh câu trả lời]")
        blocks.append(
            "- Chỉ dùng các căn cứ trong context trên.\n"
            "- Trả lời ngắn gọn, dễ hiểu bằng tiếng Việt.\n"
            "- Nêu rõ căn cứ điều/khoản/điểm nếu có.\n"
            "- Mỗi kết luận pháp lý quan trọng phải gắn citation dạng [1], [2], ...\n"
            "- Nếu context không đủ dữ kiện để kết luận, phải nói rõ là chưa đủ căn cứ.\n"
            "- Không khẳng định thay thế tư vấn chính thức của luật sư/cơ quan có thẩm quyền."
        )

    return "\n".join(blocks).strip() + "\n"


def build_answer_guidelines() -> Dict[str, Any]:
    return {
        "recommended_answer_format": [
            "Tóm tắt trả lời",
            "Căn cứ pháp lý",
            "Phân tích ngắn",
            "Hình phạt chính / bổ sung nếu có",
            "Lưu ý giới hạn",
        ],
        "rules": [
            "Only answer using organized_context and citation_map.",
            "Every important legal claim should cite evidence with citation_id.",
            "Do not infer facts not present in the context.",
            "If evidence is missing, state that the context is insufficient.",
            "Prefer clause-level evidence over article-level evidence for specific penalty questions.",
        ],
    }


# ---------------------------------------------------------------------
# Payload and reporting
# ---------------------------------------------------------------------


def build_payload(
    input_payload: Dict[str, Any],
    input_json: Path,
    focus_summary: Dict[str, Any],
    organized_context: Dict[str, List[Dict[str, Any]]],
    normalized_chunks: List[Dict[str, Any]],
    prompt_context: str,
) -> Dict[str, Any]:
    citation_map = build_citation_map(normalized_chunks)

    group_counts = {
        group: len(organized_context.get(group) or [])
        for group in GROUP_ORDER
    }

    return {
        "query": input_payload.get("query"),
        "source_context_json": str(input_json),
        "source_expansion_json": input_payload.get("source_expansion_json"),
        "source_chunks_jsonl": input_payload.get("source_chunks_jsonl"),
        "focus": input_payload.get("focus") or {},
        "focus_summary": focus_summary,
        "organized_context": organized_context,
        "citation_map": citation_map,
        "prompt_context": prompt_context,
        "answer_guidelines": build_answer_guidelines(),
        "stats": {
            "selected_chunk_count": len(input_payload.get("selected_chunks") or []),
            "citation_count": len(citation_map),
            "group_counts": group_counts,
            "input_stats": input_payload.get("stats") or {},
        },
    }


def print_summary(payload: Dict[str, Any]) -> None:
    print("=" * 80)
    print("ORGANIZE CONTEXT BLHS")
    print("=" * 80)

    print(f"Query        : {payload.get('query')}")

    focus_summary = payload.get("focus_summary") or {}
    print(f"Focus        : {focus_summary.get('legal_focus_label')}")
    print(f"Circumstance : {focus_summary.get('circumstance')}")
    print()

    stats = payload.get("stats") or {}
    print(f"Citations    : {stats.get('citation_count')}")
    print("Groups:")
    for group, count in (stats.get("group_counts") or {}).items():
        if count:
            print(f"  - {group}: {count}")

    print("\nCitation map:")
    for item in payload.get("citation_map", []):
        print(
            f"  {item.get('citation_id')} {item.get('chunk_id')} "
            f"| role={item.get('role')} "
            f"| {item.get('citation_label')}"
        )


# ---------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Organize collected BLHS context into a prompt-ready cited skeleton."
    )

    parser.add_argument(
        "--input-json",
        type=Path,
        required=True,
        help="Output JSON from collect_context_blhs.py.",
    )
    parser.add_argument(
        "--output-json",
        type=Path,
        required=True,
        help="Path to save organized context JSON.",
    )
    parser.add_argument(
        "--max-text-len",
        type=int,
        default=4000,
        help="Max characters per evidence item in prompt_context.",
    )
    parser.add_argument(
        "--no-generation-instructions",
        action="store_true",
        help="Do not append generation instructions to prompt_context.",
    )
    parser.add_argument(
        "--print-prompt",
        action="store_true",
        help="Print prompt_context to console after summary.",
    )

    args = parser.parse_args()

    if not args.input_json.exists():
        raise FileNotFoundError(f"Input context JSON not found: {args.input_json}")

    input_payload = read_json(args.input_json)
    selected_chunks = input_payload.get("selected_chunks") or []

    if not selected_chunks:
        raise ValueError(
            "No selected_chunks found in input JSON. "
            "Run collect_context_blhs.py first and check its output."
        )

    query = input_payload.get("query") or ""
    focus = input_payload.get("focus") or {}
    focus_summary = build_focus_summary(focus)

    organized_context, normalized_chunks = organize_chunks(
        selected_chunks=selected_chunks,
        max_text_len=args.max_text_len,
    )

    prompt_context = build_prompt_context(
        query=query,
        focus_summary=focus_summary,
        organized_context=organized_context,
        include_generation_instructions=not args.no_generation_instructions,
    )

    payload = build_payload(
        input_payload=input_payload,
        input_json=args.input_json,
        focus_summary=focus_summary,
        organized_context=organized_context,
        normalized_chunks=normalized_chunks,
        prompt_context=prompt_context,
    )

    save_json(args.output_json, payload)
    print_summary(payload)
    print(f"\nSaved organized context JSON: {args.output_json}")

    if args.print_prompt:
        print("\n" + "=" * 80)
        print("PROMPT CONTEXT")
        print("=" * 80)
        print(prompt_context)


if __name__ == "__main__":
    main()
