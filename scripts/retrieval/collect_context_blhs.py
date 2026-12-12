#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Collect final context chunks for BLHS GraphRAG.

Purpose:
    Convert graph expansion output into a clean, ranked, deduplicated context
    list with full text, role, score, and citation labels.

Input:
    1) --expansion-json:
        Output from graph_expansion_blhs.py

    2) --chunks-jsonl:
        Full chunk store, usually:
        data/processed/chunks/blhs_chunks_all.jsonl

    3) --query:
        Original user question

Output:
    JSON file containing:
        - focus
        - selected_chunks
        - rejected_chunks
        - stats

Example:
    python scripts/retrieval/collect_context_blhs.py ^
      --query "Trộm cắp có tổ chức thì bị xử lý thế nào?" ^
      --expansion-json data/eval/graph_expansion/Q02_expansion.json ^
      --chunks-jsonl data/processed/chunks/blhs_chunks_all.jsonl ^
      --max-chunks 6 ^
      --output-json data/eval/context/Q02_context.json
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple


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


def iter_jsonl(path: Path) -> Iterable[Dict[str, Any]]:
    with path.open("r", encoding="utf-8") as f:
        for line_no, line in enumerate(f, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as e:
                raise ValueError(f"Invalid JSONL at {path}:{line_no}: {e}") from e
            if isinstance(row, dict):
                yield row


def load_chunk_store(path: Path) -> Dict[str, Dict[str, Any]]:
    """
    Load full chunks by chunk_id.

    This function is defensive because chunk schemas can vary:
        - chunk_id may be top-level
        - metadata may contain chunk_id
        - text can be text/content/chunk_text
    """
    store: Dict[str, Dict[str, Any]] = {}

    for row in iter_jsonl(path):
        metadata = row.get("metadata") if isinstance(row.get("metadata"), dict) else {}

        chunk_id = (
            row.get("chunk_id")
            or metadata.get("chunk_id")
            or row.get("id")
            or metadata.get("id")
        )

        if not chunk_id:
            continue

        merged = dict(metadata)
        merged.update(row)

        # Normalize full text field.
        text = (
            row.get("text")
            or row.get("content")
            or row.get("chunk_text")
            or row.get("page_content")
            or metadata.get("text")
            or metadata.get("content")
            or metadata.get("chunk_text")
            or ""
        )
        merged["text"] = text

        # Normalize common fields.
        for key in [
            "chunk_id",
            "chunk_type",
            "article_no",
            "clause_no",
            "point_no",
            "citation_label",
            "source_id",
            "article_id",
            "clause_id",
            "point_id",
        ]:
            if key not in merged or merged.get(key) in (None, ""):
                if key in metadata:
                    merged[key] = metadata[key]

        merged["chunk_id"] = str(chunk_id)
        store[str(chunk_id)] = merged

    return store


# ---------------------------------------------------------------------
# Text normalization
# ---------------------------------------------------------------------


def strip_accents(text: str) -> str:
    text = text.replace("đ", "d").replace("Đ", "D")
    text = unicodedata.normalize("NFD", text)
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Mn")
    return unicodedata.normalize("NFC", text)


def normalize_text(text: Any) -> str:
    if text is None:
        return ""
    text = str(text).lower().strip()
    text = strip_accents(text)
    text = re.sub(r"[^a-z0-9\s]+", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def compact_text(text: str, max_len: int = 500) -> str:
    text = re.sub(r"\s+", " ", text or "").strip()
    if len(text) <= max_len:
        return text
    return text[: max_len - 1].rstrip() + "…"


# ---------------------------------------------------------------------
# Expansion parsing
# ---------------------------------------------------------------------


def get_node_props(node: Dict[str, Any]) -> Dict[str, Any]:
    return node.get("properties") or {}


def get_node_labels(node: Dict[str, Any]) -> List[str]:
    labels = node.get("labels") or []
    return labels if isinstance(labels, list) else []


def get_canonical_id(node: Dict[str, Any]) -> Optional[str]:
    return node.get("canonical_id") or get_node_props(node).get("id") or get_node_props(node).get("kg_id")


def extract_candidate_chunks(expansion: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    """
    Extract candidate chunks from expansion["supporting_chunks"].

    Output:
        {
          chunk_id: {
            "chunk_id": ...,
            "neo4j_chunk": {...},
            "relations": [...],
            "target_nodes": [...],
            "target_labels": [...],
            "target_canonical_ids": [...]
          }
        }
    """
    candidates: Dict[str, Dict[str, Any]] = {}

    for item in expansion.get("supporting_chunks", []) or []:
        chunk_node = item.get("chunk") or {}
        chunk_props = get_node_props(chunk_node)
        chunk_id = (
            chunk_props.get("chunk_id")
            or chunk_node.get("canonical_id")
            or chunk_props.get("id")
        )

        if not chunk_id:
            continue

        chunk_id = str(chunk_id)
        relation_type = item.get("relation_type")
        target_node = item.get("target_node") or {}

        if chunk_id not in candidates:
            candidates[chunk_id] = {
                "chunk_id": chunk_id,
                "neo4j_chunk": chunk_node,
                "relations": [],
                "target_nodes": [],
                "target_labels": [],
                "target_canonical_ids": [],
            }

        if relation_type:
            candidates[chunk_id]["relations"].append(relation_type)

        if target_node:
            candidates[chunk_id]["target_nodes"].append(target_node)

            for label in get_node_labels(target_node):
                candidates[chunk_id]["target_labels"].append(label)

            canonical_id = get_canonical_id(target_node)
            if canonical_id:
                candidates[chunk_id]["target_canonical_ids"].append(str(canonical_id))

    # Deduplicate list fields.
    for candidate in candidates.values():
        for key in ["relations", "target_labels", "target_canonical_ids"]:
            candidate[key] = list(dict.fromkeys(candidate[key]))

    return candidates


# ---------------------------------------------------------------------
# Focus inference
# ---------------------------------------------------------------------


def extract_explicit_article_clause_point(query: str) -> Dict[str, Optional[str]]:
    """
    Extract explicit legal references from Vietnamese query.
    Examples:
        "Điều 173"
        "khoản 2"
        "điểm a"
    """
    q_norm = normalize_text(query)

    article_no = None
    clause_no = None
    point_no = None

    m = re.search(r"\bdieu\s+(\d{1,3})\b", q_norm)
    if m:
        article_no = m.group(1)

    m = re.search(r"\bkhoan\s+(\d{1,2})\b", q_norm)
    if m:
        clause_no = m.group(1)

    m = re.search(r"\bdiem\s+([a-z])\b", q_norm)
    if m:
        point_no = m.group(1)

    # Handle Vietnamese "điểm đ".
    if "diem d" in q_norm and "điểm đ" in query.lower():
        point_no = "đ"

    return {
        "article_no": article_no,
        "clause_no": clause_no,
        "point_no": point_no,
    }


def node_article_clause_point(node: Dict[str, Any]) -> Tuple[Optional[str], Optional[str], Optional[str]]:
    props = get_node_props(node)
    article_no = props.get("article_no")
    clause_no = props.get("clause_no")
    point_no = props.get("point_no")

    if not article_no:
        source_article_id = props.get("source_article_id") or props.get("article_id")
        if isinstance(source_article_id, str):
            m = re.search(r"DIEU_(\d+)", source_article_id)
            if m:
                article_no = m.group(1)

    if not clause_no:
        source_clause_id = props.get("source_clause_id") or props.get("clause_id")
        if isinstance(source_clause_id, str):
            m = re.search(r"KHOAN_(\d+)", source_clause_id)
            if m:
                clause_no = m.group(1)

    if not point_no:
        source_point_id = props.get("source_point_id") or props.get("point_id")
        if isinstance(source_point_id, str):
            m = re.search(r"DIEM_([^_]+)$", source_point_id)
            if m:
                point_no = m.group(1).lower()

    return (
        str(article_no) if article_no not in (None, "") else None,
        str(clause_no) if clause_no not in (None, "") else None,
        str(point_no).lower() if point_no not in (None, "") else None,
    )


def find_matching_circumstance_focus(query: str, nodes: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """
    Find QualifyingCircumstance / SentencingCircumstance node whose name matches query.
    This is important for questions like:
        "trộm cắp có tổ chức"
    """
    q_norm = normalize_text(query)
    best: Optional[Dict[str, Any]] = None
    best_score = 0

    for node in nodes:
        labels = set(get_node_labels(node))
        if not ({"QualifyingCircumstance", "SentencingCircumstance"} & labels):
            continue

        props = get_node_props(node)
        name = (
            props.get("canonical_name")
            or props.get("normalized_text")
            or props.get("text")
            or ""
        )
        name_norm = normalize_text(name)

        if not name_norm:
            continue

        score = 0

        # Strong phrase match.
        if name_norm in q_norm:
            score += 100 + len(name_norm)

        # Token overlap fallback.
        name_tokens = [t for t in name_norm.split() if len(t) >= 2]
        q_tokens = set(q_norm.split())
        overlap = sum(1 for t in name_tokens if t in q_tokens)
        if name_tokens:
            score += int(50 * overlap / len(name_tokens))

        if score > best_score:
            article_no, clause_no, point_no = node_article_clause_point(node)
            best_score = score
            best = {
                "node": node,
                "match_score": score,
                "article_no": article_no,
                "clause_no": clause_no,
                "point_no": point_no,
                "circumstance_name": props.get("canonical_name") or name,
                "circumstance_id": props.get("circumstance_id") or get_canonical_id(node),
                "citation_label": props.get("citation_label"),
            }

    if best and best_score >= 50:
        return best
    return None


def find_article_title_match(
    query: str, chunk_store: Dict[str, Dict[str, Any]]
) -> Optional[Dict[str, Any]]:
    normalized_query = f" {normalize_text(query)} "
    matches = []
    for chunk in chunk_store.values():
        if chunk.get("chunk_type") != "article" or not chunk.get("article_no"):
            continue
        title = re.sub(r"^dieu \d+[a-z]? ", "", normalize_text(chunk.get("title")))
        if title and f" {title} " in normalized_query:
            matches.append(chunk)
    return matches[0] if len(matches) == 1 else None


def infer_focus(
    query: str,
    expansion: Dict[str, Any],
    candidates: Dict[str, Dict[str, Any]],
    chunk_store: Optional[Dict[str, Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    seed_nodes = expansion.get("seed_nodes", []) or []
    expanded_nodes = expansion.get("expanded_nodes", []) or []
    all_nodes = seed_nodes + expanded_nodes

    explicit = extract_explicit_article_clause_point(query)
    article_lookup = query_intent(query)["article_lookup"]
    circumstance_focus = None if article_lookup else find_matching_circumstance_focus(query, all_nodes)

    article_counter: Counter[str] = Counter()
    clause_counter: Counter[str] = Counter()

    # Count from nodes.
    for node in all_nodes:
        article_no, clause_no, _ = node_article_clause_point(node)
        if article_no:
            article_counter[article_no] += 2
        if article_no and clause_no:
            clause_counter[f"{article_no}:{clause_no}"] += 2

    # Count from candidate chunk metadata.
    for cand in candidates.values():
        props = get_node_props(cand.get("neo4j_chunk") or {})
        article_no = props.get("article_no")
        clause_no = props.get("clause_no")

        if article_no:
            article_counter[str(article_no)] += 1
        if article_no and clause_no:
            clause_counter[f"{article_no}:{clause_no}"] += 1

    article_no = explicit.get("article_no")
    clause_no = explicit.get("clause_no")
    point_no = explicit.get("point_no")
    article_match = None
    if article_lookup and not article_no and chunk_store:
        article_match = find_article_title_match(query, chunk_store)
        if article_match:
            article_no = str(article_match["article_no"])

    if circumstance_focus:
        article_no = article_no or circumstance_focus.get("article_no")
        clause_no = clause_no or circumstance_focus.get("clause_no")
        point_no = point_no or circumstance_focus.get("point_no")

    if not article_no and article_counter:
        article_no = article_counter.most_common(1)[0][0]

    if not clause_no and not article_lookup:
        # Prefer clause under focused article.
        if article_no:
            filtered = Counter(
                {
                    key: count
                    for key, count in clause_counter.items()
                    if key.startswith(f"{article_no}:")
                }
            )
            if filtered:
                clause_no = filtered.most_common(1)[0][0].split(":")[1]
        elif clause_counter:
            clause_no = clause_counter.most_common(1)[0][0].split(":")[1]

    focus = {
        "article_no": article_no,
        "article_lookup": article_lookup,
        "clause_no": clause_no,
        "point_no": point_no,
        "circumstance": None,
        "circumstance_id": None,
        "circumstance_citation": None,
        "source": {
            "explicit_reference": explicit,
            "matched_article_chunk_id": article_match["chunk_id"] if article_match else None,
            "matched_circumstance": None,
        },
    }

    if circumstance_focus:
        focus["circumstance"] = circumstance_focus.get("circumstance_name")
        focus["circumstance_id"] = circumstance_focus.get("circumstance_id")
        focus["circumstance_citation"] = circumstance_focus.get("citation_label")
        focus["source"]["matched_circumstance"] = {
            "canonical_id": get_canonical_id(circumstance_focus["node"]),
            "match_score": circumstance_focus["match_score"],
        }

    return focus


# ---------------------------------------------------------------------
# Candidate enrichment and scoring
# ---------------------------------------------------------------------


PENALTY_INTENT_KEYWORDS = [
    "xử lý",
    "bị xử lý",
    "xử phạt",
    "bị phạt",
    "hình phạt",
    "khung phạt",
    "mức phạt",
    "phạt tù",
    "phạt tiền",
    "trách nhiệm hình sự",
]


OVERVIEW_INTENT_KEYWORDS = [
    "toàn bộ",
    "tất cả",
    "tổng quan",
    "các khung",
    "so sánh các khoản",
    "điều 173 gồm",
]


def _norm_text(s: Any) -> str:
    if s is None:
        return ""
    s = str(s).lower().strip()
    s = re.sub(r"\s+", " ", s)
    return s


def detect_query_intent(query: str) -> Dict[str, bool]:
    q = _norm_text(query)

    return {
        "penalty_lookup": any(k in q for k in PENALTY_INTENT_KEYWORDS),
        "overview": any(k in q for k in OVERVIEW_INTENT_KEYWORDS),
    }


def same_article(c: Dict[str, Any], focus: Dict[str, Any]) -> bool:
    return str(c.get("article_no")) == str(focus.get("article_no"))


def same_clause(c: Dict[str, Any], focus: Dict[str, Any]) -> bool:
    if focus.get("clause_no") is None:
        return False
    return str(c.get("clause_no")) == str(focus.get("clause_no"))


def exact_point(c: Dict[str, Any], focus: Dict[str, Any]) -> bool:
    if focus.get("point_no") is None:
        return False
    return _norm_text(c.get("point_no")) == _norm_text(focus.get("point_no"))


def is_focused_point(c: Dict[str, Any], focus: Dict[str, Any]) -> bool:
    return (
        same_article(c, focus)
        and same_clause(c, focus)
        and exact_point(c, focus)
        and c.get("role") == "qualifying_circumstance"
    )


def is_focused_penalty_clause(c: Dict[str, Any], focus: Dict[str, Any]) -> bool:
    return (
        same_article(c, focus)
        and same_clause(c, focus)
        and c.get("role") == "penalty_clause"
        and c.get("chunk_type") == "clause"
    )


def is_focused_penalty_frame(c: Dict[str, Any], focus: Dict[str, Any]) -> bool:
    return (
        same_article(c, focus)
        and same_clause(c, focus)
        and c.get("role") == "penalty_frame"
    )


def is_additional_penalty(c: Dict[str, Any], focus: Dict[str, Any]) -> bool:
    return (
        same_article(c, focus)
        and c.get("role") == "additional_penalty"
    )


def is_primary_article(c: Dict[str, Any], focus: Dict[str, Any]) -> bool:
    return (
        same_article(c, focus)
        and c.get("role") == "primary_article"
        and c.get("chunk_type") == "article"
    )


def evidence_dedup_key(c: Dict[str, Any]) -> Tuple[str, str]:
    """
    Dedup theo semantic target nếu có.
    Tránh chọn cả raw point và semantic paraphrase cho cùng một tình tiết.
    """
    role = c.get("role") or ""
    target_ids = c.get("target_canonical_ids") or []

    for tid in target_ids:
        tid = str(tid)
        if tid.startswith("QUAL_CIRC_"):
            return ("qualifying_circumstance", tid)
        if tid.startswith("penalty_"):
            return ("penalty", tid)

    source_id = c.get("source_id") or c.get("chunk_id")
    return (role, str(source_id))


def adjusted_context_score(
    c: Dict[str, Any],
    focus: Dict[str, Any],
    intent: Dict[str, bool],
) -> int:
    """
    Score mới vẫn giữ score cũ, nhưng chỉnh theo mục tiêu answer generation.
    """
    score = int(c.get("score", 0))

    role = c.get("role")
    chunk_type = c.get("chunk_type")

    # Ưu tiên đúng focus pháp lý
    if same_article(c, focus):
        score += 20

    if same_clause(c, focus):
        score += 30

    if exact_point(c, focus):
        score += 40

    # Với câu hỏi hình phạt/xử lý, cần lấy hình phạt bổ sung cùng điều luật
    if intent["penalty_lookup"]:
        if role == "additional_penalty":
            score += 100

        if role == "penalty_clause":
            score += 40

        if role == "penalty_frame":
            score += 40

    # Hạn chế full article khi đã xác định được clause/point cụ thể
    if (
        chunk_type == "article"
        and focus.get("clause_no")
        and not intent["overview"]
    ):
        score -= 120

    # Raw legal text thường đáng tin hơn semantic paraphrase
    if chunk_type in {"point", "clause"}:
        score += 15

    # Semantic penalty frame vẫn rất hữu ích cho LLM
    if chunk_type == "semantic_penalty_frame":
        score += 10

    return score

def merge_chunk_metadata(
    chunk_id: str,
    candidate: Dict[str, Any],
    chunk_store: Dict[str, Dict[str, Any]],
) -> Dict[str, Any]:
    """
    Merge Neo4j chunk properties with full chunk-store row.
    Full chunk-store row has priority for text.
    """
    neo4j_chunk = candidate.get("neo4j_chunk") or {}
    neo_props = get_node_props(neo4j_chunk)

    store_row = chunk_store.get(chunk_id, {})

    merged = dict(neo_props)
    merged.update(store_row)

    merged["chunk_id"] = chunk_id
    merged["text"] = (
        store_row.get("text")
        or store_row.get("content")
        or store_row.get("chunk_text")
        or neo_props.get("text")
        or neo_props.get("text_preview")
        or ""
    )

    # Normalize fields from Neo4j if missing in store.
    for key in [
        "chunk_type",
        "article_no",
        "clause_no",
        "point_no",
        "citation_label",
        "source_id",
    ]:
        if merged.get(key) in (None, ""):
            merged[key] = neo_props.get(key)

    return merged


def classify_role(chunk: Dict[str, Any], focus: Dict[str, Any], candidate: Dict[str, Any]) -> str:
    chunk_type = str(chunk.get("chunk_type") or "").lower()
    article_no = str(chunk.get("article_no") or "")
    clause_no = str(chunk.get("clause_no") or "")
    point_no = str(chunk.get("point_no") or "").lower()
    text_norm = normalize_text(chunk.get("text") or "")
    target_labels = set(candidate.get("target_labels") or [])

    focus_article = str(focus.get("article_no") or "")
    focus_clause = str(focus.get("clause_no") or "")
    focus_point = str(focus.get("point_no") or "").lower()

    if (
        point_no
        and article_no == focus_article
        and clause_no == focus_clause
        and (not focus_point or point_no == focus_point)
    ):
        return "qualifying_circumstance"

    if "semantic_penalty_frame" in chunk_type:
        return "penalty_frame"

    if "PenaltyFrame" in target_labels:
        if "semantic" in chunk_type:
            return "penalty_frame"
        if clause_no == focus_clause:
            return "penalty_clause"

    if "point" in chunk_type or point_no:
        if "QualifyingCircumstance" in target_labels:
            return "qualifying_circumstance"
        return "legal_point"

    if "clause" in chunk_type or clause_no:
        if clause_no == "5" or "con co the bi phat" in text_norm or "phat tien" in text_norm:
            if "bo sung" in text_norm or "con co the" in text_norm or clause_no == "5":
                return "additional_penalty"
        return "penalty_clause"

    if "article" in chunk_type:
        return "primary_article"

    if "semantic_crime" in chunk_type:
        return "crime_summary"

    if "semantic" in chunk_type:
        return "semantic_support"

    return "related_context"


def query_intent(query: str) -> Dict[str, bool]:
    q = normalize_text(query)

    asks_penalty = any(
        phrase in q
        for phrase in [
            "phat",
            "bao nhieu nam",
            "xu ly",
            "khung hinh phat",
            "muc an",
            "tu bao lau",
        ]
    )

    asks_additional = any(
        phrase in q
        for phrase in [
            "bo sung",
            "phat them",
            "phat tien",
            "ngoai ra",
            "co the bi phat tien",
        ]
    )

    asks_circumstance = any(
        phrase in q
        for phrase in [
            "co to chuc",
            "tinh tiet",
            "dinh khung",
            "truong hop",
        ]
    )

    return {
        "asks_penalty": asks_penalty,
        "asks_additional": asks_additional,
        "asks_circumstance": asks_circumstance,
        "article_lookup": (
            bool(re.search(r"\bdieu (?:luat )?(?:nao|may|bao nhieu)\b", q))
            and not re.search(r"\b(?:khoan|diem)\b", q)
            and not (asks_penalty or asks_additional or asks_circumstance)
        ),
    }


def lexical_overlap_score(query: str, text: str) -> int:
    q_tokens = [t for t in normalize_text(query).split() if len(t) >= 2]
    t_tokens = set(normalize_text(text).split())

    if not q_tokens or not t_tokens:
        return 0

    overlap = sum(1 for token in q_tokens if token in t_tokens)
    return min(30, int(40 * overlap / max(1, len(q_tokens))))


def score_candidate(
    chunk: Dict[str, Any],
    candidate: Dict[str, Any],
    focus: Dict[str, Any],
    query: str,
) -> Tuple[int, List[str], str]:
    reasons: List[str] = []
    intent = query_intent(query)

    role = classify_role(chunk, focus, candidate)
    chunk_type = str(chunk.get("chunk_type") or "").lower()

    article_no = str(chunk.get("article_no") or "")
    clause_no = str(chunk.get("clause_no") or "")
    point_no = str(chunk.get("point_no") or "").lower()

    focus_article = str(focus.get("article_no") or "")
    focus_clause = str(focus.get("clause_no") or "")
    focus_point = str(focus.get("point_no") or "").lower()

    score = 0

    role_base = {
        "qualifying_circumstance": 85,
        "penalty_clause": 80,
        "penalty_frame": 78,
        "additional_penalty": 60,
        "primary_article": 55,
        "crime_summary": 45,
        "legal_point": 45,
        "semantic_support": 35,
        "related_context": 25,
    }
    score += role_base.get(role, 25)
    reasons.append(f"role_base:{role}={role_base.get(role, 25)}")

    relations = candidate.get("relations") or []
    if "REPRESENTS" in relations:
        score += 12
        reasons.append("+12 represents")
    if "MENTIONS" in relations:
        score += 5
        reasons.append("+5 mentions")

    # Focus article.
    if focus_article:
        if article_no == focus_article:
            score += 35
            reasons.append(f"+35 same_article:{focus_article}")
        elif article_no:
            score -= 100
            reasons.append(f"-100 different_article:{article_no}")

    # Focus clause.
    if focus_clause and article_no == focus_article:
        if clause_no == focus_clause:
            score += 45
            reasons.append(f"+45 same_clause:{focus_clause}")
        elif clause_no:
            score -= 25
            reasons.append(f"-25 different_clause:{clause_no}")

    # Focus point.
    if focus_point and article_no == focus_article and clause_no == focus_clause:
        if point_no == focus_point:
            score += 80
            reasons.append(f"+80 exact_point:{focus_point}")
        elif point_no:
            score -= 35
            reasons.append(f"-35 different_point:{point_no}")

    # Query phrase/circumstance match.
    circumstance = focus.get("circumstance")
    if circumstance:
        circ_norm = normalize_text(circumstance)
        text_norm = normalize_text(chunk.get("text") or "")
        preview_norm = normalize_text(chunk.get("text_preview") or "")
        if circ_norm and (circ_norm in text_norm or circ_norm in preview_norm):
            score += 50
            reasons.append(f"+50 contains_circumstance:{circumstance}")

    # Intent bonus.
    if intent["asks_penalty"] and role in {"penalty_clause", "penalty_frame"}:
        score += 25
        reasons.append("+25 penalty_intent")

    if intent["asks_circumstance"] and role == "qualifying_circumstance":
        score += 25
        reasons.append("+25 circumstance_intent")

    if intent["asks_additional"] and role == "additional_penalty":
        score += 30
        reasons.append("+30 additional_penalty_intent")

    # Keep additional penalty lower if not explicitly asked, but not removed.
    if role == "additional_penalty" and not intent["asks_additional"]:
        score -= 10
        reasons.append("-10 additional_not_explicit")

    # Penalize semantic chunks slightly, except useful semantic penalty frames.
    if "semantic" in chunk_type and role != "penalty_frame":
        score -= 10
        reasons.append("-10 generic_semantic")

    # Lexical overlap.
    overlap = lexical_overlap_score(query, chunk.get("text") or chunk.get("text_preview") or "")
    if overlap:
        score += overlap
        reasons.append(f"+{overlap} lexical_overlap")

    return score, reasons, role


def build_candidate_records(
    candidates: Dict[str, Dict[str, Any]],
    chunk_store: Dict[str, Dict[str, Any]],
    focus: Dict[str, Any],
    query: str,
) -> List[Dict[str, Any]]:
    records: List[Dict[str, Any]] = []
    article_chunk_id = (focus.get("source") or {}).get("matched_article_chunk_id")
    if article_chunk_id and article_chunk_id not in candidates:
        candidates = {**candidates, article_chunk_id: {"chunk_id": article_chunk_id}}

    for chunk_id, candidate in candidates.items():
        chunk = merge_chunk_metadata(chunk_id, candidate, chunk_store)
        found_full_text = chunk_id in chunk_store and bool(chunk.get("text"))

        score, reasons, role = score_candidate(chunk, candidate, focus, query)
        intent = detect_query_intent(query)

        record = {
            "chunk_id": chunk_id,
            "chunk_type": chunk.get("chunk_type"),
            "article_no": chunk.get("article_no"),
            "clause_no": chunk.get("clause_no"),
            "point_no": chunk.get("point_no"),
            "citation_label": chunk.get("citation_label"),
            "source_id": chunk.get("source_id"),
            "role": role,
            "score": score,
            "adjusted_score": adjusted_context_score(
                {
                    "score": score,
                    "role": role,
                    "chunk_type": chunk.get("chunk_type"),
                    "article_no": chunk.get("article_no"),
                    "clause_no": chunk.get("clause_no"),
                    "point_no": chunk.get("point_no"),
                    "text": chunk.get("text") or chunk.get("text_preview") or "",
                    "target_canonical_ids": candidate.get("target_canonical_ids") or [],
                    "source_id": chunk.get("source_id"),
                    "chunk_id": chunk_id,
                },
                focus,
                intent,
            ),
            "score_reasons": reasons,
            "relations": candidate.get("relations") or [],
            "target_labels": candidate.get("target_labels") or [],
            "target_canonical_ids": candidate.get("target_canonical_ids") or [],
            "found_full_text": found_full_text,
            "text": chunk.get("text") or chunk.get("text_preview") or "",
            "text_preview": compact_text(chunk.get("text") or chunk.get("text_preview") or "", 450),
        }

        records.append(record)

    records.sort(
        key=lambda x: (
            x.get("adjusted_score", x.get("score", 0)),
            x.get("score", 0),
            role_priority(x.get("role")),
            len(x.get("text") or ""),
        ),
        reverse=True,
    )

    return records


def role_priority(role: Optional[str]) -> int:
    order = {
        "qualifying_circumstance": 100,
        "penalty_clause": 95,
        "penalty_frame": 90,
        "primary_article": 80,
        "additional_penalty": 70,
        "crime_summary": 60,
        "legal_point": 50,
        "semantic_support": 40,
        "related_context": 30,
    }
    return order.get(role or "", 0)


# ---------------------------------------------------------------------
# Selection and rejection
# ---------------------------------------------------------------------


def dedupe_records(records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    seen = set()
    output = []

    for rec in records:
        chunk_id = rec.get("chunk_id")
        if not chunk_id or chunk_id in seen:
            continue
        seen.add(chunk_id)
        output.append(rec)

    return output


def is_same_focus(rec: Dict[str, Any], focus: Dict[str, Any]) -> bool:
    focus_article = str(focus.get("article_no") or "")
    if not focus_article:
        return True
    return str(rec.get("article_no") or "") == focus_article


def select_context_chunks(
    records: List[Dict[str, Any]],
    focus: Dict[str, Any],
    max_chunks: int,
    query: str = "",
    include_additional_penalty: bool = True,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """
    Slot-based final context selection.

    Legal QA should not simply take top-score chunks. It should cover the
    legally required evidence roles for answer generation.

    Priority for focused penalty/circumstance questions:
        1. exact point / qualifying circumstance
        2. focused penalty clause
        3. semantic penalty frame
        4. additional penalty under the same article, if penalty intent exists
        5. primary article fallback, mainly for overview questions or missing slots
        6. fill by adjusted score

    Why additional penalty before primary article?
        For questions like "bị xử lý thế nào?", the answer usually needs both
        the main penalty frame and any additional penalty. A full article chunk
        is useful but long and can introduce noise from other clauses.
    """
    records = dedupe_records(records)

    selected: List[Dict[str, Any]] = []
    selected_ids = set()

    def add_first(predicate, reason: str) -> None:
        nonlocal selected
        if len(selected) >= max_chunks:
            return

        for rec in records:
            if rec["chunk_id"] in selected_ids:
                continue
            if predicate(rec):
                rec = dict(rec)
                rec["selection_reason"] = reason
                selected.append(rec)
                selected_ids.add(rec["chunk_id"])
                return

    focus_article = str(focus.get("article_no") or "")
    focus_clause = str(focus.get("clause_no") or "")
    focus_point = str(focus.get("point_no") or "").lower()

    intent = detect_query_intent(query)
    article_lookup = focus.get("article_lookup", False)
    should_include_additional_penalty = (
        include_additional_penalty
        and not article_lookup
        and bool(focus_article)
        and (intent.get("penalty_lookup") or not intent.get("overview"))
    )
    should_include_primary_article = bool(focus_article) and (
        intent.get("overview")
        or max_chunks > 4
        or not focus_clause
    )

    # 1. Exact point/circumstance chunk.
    if focus_point:
        add_first(
            lambda r: (
                r.get("role") == "qualifying_circumstance"
                and str(r.get("article_no") or "") == focus_article
                and str(r.get("clause_no") or "") == focus_clause
                and str(r.get("point_no") or "").lower() == focus_point
            ),
            "exact focused point / qualifying circumstance",
        )

    # 2. Focused penalty clause.
    if focus_clause:
        add_first(
            lambda r: (
                r.get("role") == "penalty_clause"
                and str(r.get("article_no") or "") == focus_article
                and str(r.get("clause_no") or "") == focus_clause
            ),
            "focused penalty clause",
        )

    # 3. Semantic penalty frame under same article/clause.
    if focus_clause:
        add_first(
            lambda r: (
                r.get("role") == "penalty_frame"
                and str(r.get("article_no") or "") == focus_article
                and str(r.get("clause_no") or "") == focus_clause
            ),
            "focused semantic penalty frame",
        )

    # 4. Additional penalty under the same article.
    # For penalty/xử lý questions, this must be preferred over the full article
    # when max_chunks is small, because the full article is long and may include
    # unrelated penalty frames from other clauses.
    if should_include_additional_penalty:
        add_first(
            lambda r: (
                r.get("role") == "additional_penalty"
                and str(r.get("article_no") or "") == focus_article
            ),
            "same article additional penalty",
        )

    # 5. Primary article fallback.
    # Only force it for overview questions, non-focused questions, or when the
    # context budget is large enough after core legal slots are already covered.
    if should_include_primary_article:
        add_first(
            lambda r: (
                r.get("role") == "primary_article"
                and str(r.get("article_no") or "") == focus_article
            ),
            "primary article fallback",
        )

    # 6. Fill by adjusted score, but avoid low-quality unrelated chunks.
    for rec in records:
        if article_lookup and selected:
            break
        if len(selected) >= max_chunks:
            break
        if rec["chunk_id"] in selected_ids:
            continue

        if focus_article and str(rec.get("article_no") or "") != focus_article:
            continue

        # Avoid bringing many unrelated clauses/points from the same article
        # when a focused clause exists.
        if focus_clause and rec.get("clause_no"):
            same_clause = str(rec.get("clause_no") or "") == focus_clause
            allowed_roles = {
                "primary_article",
                "additional_penalty",
                "penalty_frame",
                "penalty_clause",
                "qualifying_circumstance",
            }
            if not same_clause and rec.get("role") not in {"primary_article", "additional_penalty"}:
                continue
            if not same_clause and rec.get("role") not in allowed_roles:
                continue

        if rec.get("score", 0) < 30:
            continue

        rec = dict(rec)
        rec["selection_reason"] = "score fill"
        selected.append(rec)
        selected_ids.add(rec["chunk_id"])

    rejected: List[Dict[str, Any]] = []
    for rec in records:
        if rec["chunk_id"] in selected_ids:
            continue

        reason = "not selected"
        if focus_article and str(rec.get("article_no") or "") != focus_article:
            reason = "different article from focus"
        elif focus_clause and rec.get("clause_no") and str(rec.get("clause_no")) != focus_clause:
            reason = "same article but different clause from focus"
        elif rec.get("score", 0) < 30:
            reason = "low score"

        rejected.append(
            {
                "chunk_id": rec.get("chunk_id"),
                "chunk_type": rec.get("chunk_type"),
                "article_no": rec.get("article_no"),
                "clause_no": rec.get("clause_no"),
                "point_no": rec.get("point_no"),
                "citation_label": rec.get("citation_label"),
                "role": rec.get("role"),
                "score": rec.get("score"),
                "adjusted_score": rec.get("adjusted_score"),
                "reason": reason,
                "text_preview": rec.get("text_preview"),
            }
        )

    return selected, rejected


# ---------------------------------------------------------------------
# Reporting
# ---------------------------------------------------------------------


def build_context_payload(
    query: str,
    expansion_json: Path,
    chunks_jsonl: Path,
    expansion: Dict[str, Any],
    focus: Dict[str, Any],
    candidate_records: List[Dict[str, Any]],
    selected_chunks: List[Dict[str, Any]],
    rejected_chunks: List[Dict[str, Any]],
) -> Dict[str, Any]:
    return {
        "query": query,
        "source_expansion_json": str(expansion_json),
        "source_chunks_jsonl": str(chunks_jsonl),
        "focus": focus,
        "selected_chunks": selected_chunks,
        "rejected_chunks": rejected_chunks,
        "candidate_chunks_preview": [
            {
                "chunk_id": r.get("chunk_id"),
                "chunk_type": r.get("chunk_type"),
                "article_no": r.get("article_no"),
                "clause_no": r.get("clause_no"),
                "point_no": r.get("point_no"),
                "role": r.get("role"),
                "score": r.get("score"),
                "adjusted_score": r.get("adjusted_score"),
                "citation_label": r.get("citation_label"),
                "text_preview": r.get("text_preview"),
            }
            for r in candidate_records[:30]
        ],
        "stats": {
            "supporting_chunk_count": len(expansion.get("supporting_chunks", []) or []),
            "candidate_count": len(candidate_records),
            "selected_count": len(selected_chunks),
            "rejected_count": len(rejected_chunks),
            "expanded_node_count": len(expansion.get("expanded_nodes", []) or []),
            "expanded_edge_count": len(expansion.get("expanded_edges", []) or []),
        },
    }


def print_summary(payload: Dict[str, Any]) -> None:
    print("=" * 80)
    print("COLLECT CONTEXT BLHS")
    print("=" * 80)

    focus = payload.get("focus") or {}
    stats = payload.get("stats") or {}

    print(f"Query              : {payload.get('query')}")
    print(f"Focus article_no   : {focus.get('article_no')}")
    print(f"Focus clause_no    : {focus.get('clause_no')}")
    print(f"Focus point_no     : {focus.get('point_no')}")
    print(f"Focus circumstance : {focus.get('circumstance')}")
    print()
    print(f"Candidates         : {stats.get('candidate_count')}")
    print(f"Selected           : {stats.get('selected_count')}")
    print(f"Rejected           : {stats.get('rejected_count')}")

    print("\nSelected chunks:")
    for i, ch in enumerate(payload.get("selected_chunks", []), start=1):
        print(
            f"  {i}. {ch.get('chunk_id')} "
            f"| role={ch.get('role')} "
            f"| score={ch.get('score')} "
            f"| adjusted={ch.get('adjusted_score')} "
            f"| {ch.get('citation_label')}"
        )
        print(f"     reason: {ch.get('selection_reason')}")
        print(f"     preview: {ch.get('text_preview')}")


# ---------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Collect final full-text context chunks from BLHS graph expansion output."
    )

    parser.add_argument("--query", required=True, help="Original user question.")
    parser.add_argument("--expansion-json", type=Path, required=True, help="Output from graph_expansion_blhs.py.")
    parser.add_argument(
        "--chunks-jsonl",
        type=Path,
        default=Path("data/processed/chunks/blhs_chunks_all.jsonl"),
        help="Full chunk store JSONL.",
    )
    parser.add_argument("--max-chunks", type=int, default=6, help="Max selected chunks.")
    parser.add_argument(
        "--no-additional-penalty",
        action="store_true",
        help="Do not force include additional penalty chunk.",
    )
    parser.add_argument(
        "--output-json",
        type=Path,
        default=Path("data/eval/context/context_result.json"),
    )

    args = parser.parse_args()

    if not args.expansion_json.exists():
        raise FileNotFoundError(f"Expansion JSON not found: {args.expansion_json}")

    if not args.chunks_jsonl.exists():
        raise FileNotFoundError(f"Chunks JSONL not found: {args.chunks_jsonl}")

    expansion = read_json(args.expansion_json)
    chunk_store = load_chunk_store(args.chunks_jsonl)

    candidates = extract_candidate_chunks(expansion)
    if not candidates:
        raise ValueError(
            "No candidate chunks found in expansion['supporting_chunks']. "
            "Check graph_expansion_blhs.py output."
        )

    focus = infer_focus(
        query=args.query,
        expansion=expansion,
        candidates=candidates,
        chunk_store=chunk_store,
    )

    candidate_records = build_candidate_records(
        candidates=candidates,
        chunk_store=chunk_store,
        focus=focus,
        query=args.query,
    )

    selected_chunks, rejected_chunks = select_context_chunks(
        records=candidate_records,
        focus=focus,
        max_chunks=args.max_chunks,
        query=args.query,
        include_additional_penalty=not args.no_additional_penalty,
    )

    payload = build_context_payload(
        query=args.query,
        expansion_json=args.expansion_json,
        chunks_jsonl=args.chunks_jsonl,
        expansion=expansion,
        focus=focus,
        candidate_records=candidate_records,
        selected_chunks=selected_chunks,
        rejected_chunks=rejected_chunks,
    )

    save_json(args.output_json, payload)
    print_summary(payload)
    print(f"\nSaved context JSON: {args.output_json}")


if __name__ == "__main__":
    main()
