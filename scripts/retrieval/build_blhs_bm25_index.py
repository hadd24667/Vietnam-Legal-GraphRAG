#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Build BM25 index for BLHS GraphRAG chunks.

Input : data/processed/chunks/blhs_chunks_all.jsonl
Output: data/indexes/bm25/blhs_bm25.pkl
        data/indexes/bm25/blhs_bm25_mapping.json

Design:
- Full chunk text stays outside Neo4j.
- BM25 index returns bm25_doc_id -> chunk_id + lightweight metadata.
- BM25 text = title + citation_label + text, with optional legal field tokens.

Install:
    pip install rank-bm25 tqdm

Run:
    python scripts/retrieval/build_blhs_bm25_index.py \
      --input data/processed/chunks/blhs_chunks_all.jsonl \
      --output-dir data/indexes/bm25
"""

from __future__ import annotations

import argparse
import json
import pickle
import re
import sys
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

from rank_bm25 import BM25Okapi
from tqdm import tqdm


DEFAULT_INPUT = Path("data/processed/chunks/blhs_chunks_all.jsonl")
DEFAULT_OUTPUT_DIR = Path("data/indexes/bm25")


@dataclass
class ChunkRecord:
    chunk_id: str
    chunk_type: Optional[str]
    source_id: Optional[str]
    represents_type: Optional[str]
    article_no: Optional[str]
    clause_no: Optional[str]
    point_no: Optional[str]
    title: str
    text: str
    embedding_text: str
    citation_label: str
    metadata: Dict[str, Any]


def normalize_text(text: str) -> str:
    """Normalize Unicode and whitespace without removing Vietnamese diacritics."""
    if text is None:
        return ""
    text = unicodedata.normalize("NFC", str(text))
    text = text.replace("\u00a0", " ")
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def tokenize_vi_legal(text: str) -> List[str]:
    """
    Lightweight Vietnamese/legal tokenizer.

    Why not remove stopwords?
    - Legal expressions such as "có tổ chức", "từ ... đến ...", "không" are meaningful.
    - Article/clause/point numbers must be preserved.
    """
    text = normalize_text(text).lower()

    # Keep Vietnamese words, ASCII words, numbers. \w with re.UNICODE handles most
    # Vietnamese letters and digits, but we avoid returning pure underscores.
    raw_tokens = re.findall(r"\w+", text, flags=re.UNICODE)
    tokens = [tok for tok in raw_tokens if tok.strip("_")]
    return tokens


def read_jsonl(path: Path) -> Iterable[Tuple[int, Dict[str, Any]]]:
    with path.open("r", encoding="utf-8") as f:
        for line_no, line in enumerate(f, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                yield line_no, json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSON at line {line_no} in {path}: {exc}") from exc


def get_nested_metadata(raw: Dict[str, Any]) -> Dict[str, Any]:
    metadata = raw.get("metadata")
    return metadata if isinstance(metadata, dict) else {}


def first_non_empty(*values: Any) -> str:
    for value in values:
        value = normalize_text(value)
        if value:
            return value
    return ""


def parse_chunk(raw: Dict[str, Any], line_no: int) -> ChunkRecord:
    metadata = get_nested_metadata(raw)

    chunk_id = first_non_empty(raw.get("chunk_id"), raw.get("id"), metadata.get("chunk_id"))
    if not chunk_id:
        raise ValueError(f"Missing chunk_id at line {line_no}")

    return ChunkRecord(
        chunk_id=chunk_id,
        chunk_type=first_non_empty(raw.get("chunk_type"), metadata.get("chunk_type")) or None,
        source_id=first_non_empty(raw.get("source_id"), metadata.get("source_id")) or None,
        represents_type=first_non_empty(raw.get("represents_type"), metadata.get("represents_type")) or None,
        article_no=first_non_empty(raw.get("article_no"), metadata.get("article_no")) or None,
        clause_no=first_non_empty(raw.get("clause_no"), metadata.get("clause_no")) or None,
        point_no=first_non_empty(raw.get("point_no"), metadata.get("point_no")) or None,
        title=first_non_empty(raw.get("title"), metadata.get("title")),
        text=first_non_empty(raw.get("text"), raw.get("content"), metadata.get("text")),
        embedding_text=first_non_empty(raw.get("embedding_text"), metadata.get("embedding_text")),
        citation_label=first_non_empty(raw.get("citation_label"), metadata.get("citation_label")),
        metadata=metadata,
    )


def build_legal_field_tokens(chunk: ChunkRecord) -> str:
    """Add deterministic legal tokens to improve exact matching for Điều/Khoản/Điểm queries."""
    parts: List[str] = []
    if chunk.article_no:
        parts.extend([
            f"Điều {chunk.article_no}",
            f"dieu_{chunk.article_no}",
            f"article_{chunk.article_no}",
        ])
    if chunk.clause_no:
        parts.extend([
            f"Khoản {chunk.clause_no}",
            f"khoan_{chunk.clause_no}",
            f"clause_{chunk.clause_no}",
        ])
    if chunk.point_no:
        point = str(chunk.point_no).lower()
        parts.extend([
            f"Điểm {point}",
            f"diem_{point}",
            f"point_{point}",
        ])
    if chunk.chunk_type:
        parts.append(chunk.chunk_type)
    if chunk.represents_type:
        parts.append(chunk.represents_type)
    return " ".join(parts)


def build_bm25_text(chunk: ChunkRecord, add_legal_field_tokens: bool = True) -> str:
    """
    Recommended in project spec:
    BM25_text = title + citation_label + text.
    """
    fields = [chunk.title, chunk.citation_label, chunk.text]
    if add_legal_field_tokens:
        fields.append(build_legal_field_tokens(chunk))
    return normalize_text(". ".join(field for field in fields if field))


def mapping_item(doc_id: int, chunk: ChunkRecord, bm25_text: str, token_count: int) -> Dict[str, Any]:
    return {
        "bm25_doc_id": doc_id,
        "chunk_id": chunk.chunk_id,
        "chunk_type": chunk.chunk_type,
        "source_id": chunk.source_id,
        "represents_type": chunk.represents_type,
        "article_no": chunk.article_no,
        "clause_no": chunk.clause_no,
        "point_no": chunk.point_no,
        "title": chunk.title,
        "citation_label": chunk.citation_label,
        "token_count": token_count,
        "text_preview": normalize_text(chunk.text)[:300],
    }


def load_chunks(input_path: Path, add_legal_field_tokens: bool) -> Tuple[List[ChunkRecord], List[str], List[List[str]], List[Dict[str, Any]]]:
    chunks: List[ChunkRecord] = []
    bm25_texts: List[str] = []
    tokenized_corpus: List[List[str]] = []
    mapping_docs: List[Dict[str, Any]] = []

    seen_chunk_ids = set()
    skipped_empty_text = 0

    rows = list(read_jsonl(input_path))
    for line_no, raw in tqdm(rows, desc="Loading and tokenizing chunks"):
        chunk = parse_chunk(raw, line_no=line_no)

        if chunk.chunk_id in seen_chunk_ids:
            raise ValueError(f"Duplicate chunk_id found: {chunk.chunk_id} at line {line_no}")
        seen_chunk_ids.add(chunk.chunk_id)

        bm25_text = build_bm25_text(chunk, add_legal_field_tokens=add_legal_field_tokens)
        tokens = tokenize_vi_legal(bm25_text)

        if not tokens:
            skipped_empty_text += 1
            continue

        doc_id = len(chunks)
        chunks.append(chunk)
        bm25_texts.append(bm25_text)
        tokenized_corpus.append(tokens)
        mapping_docs.append(mapping_item(doc_id, chunk, bm25_text, len(tokens)))

    if skipped_empty_text:
        print(f"[WARN] Skipped {skipped_empty_text} chunks because BM25 text is empty.", file=sys.stderr)

    if not chunks:
        raise ValueError("No valid chunks found. Check input file and text/title/citation fields.")

    return chunks, bm25_texts, tokenized_corpus, mapping_docs


def save_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)


def save_pickle(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as f:
        pickle.dump(obj, f, protocol=pickle.HIGHEST_PROTOCOL)


def test_query(bm25: BM25Okapi, mapping_docs: List[Dict[str, Any]], query: str, top_k: int = 10) -> None:
    tokens = tokenize_vi_legal(query)
    if not tokens:
        print("[TEST] Query has no tokens after tokenization.")
        return

    scores = bm25.get_scores(tokens)
    ranked_ids = sorted(range(len(scores)), key=lambda i: float(scores[i]), reverse=True)[:top_k]

    print("\n[TEST QUERY]", query)
    for rank, doc_id in enumerate(ranked_ids, start=1):
        item = mapping_docs[doc_id]
        print(
            f"#{rank:<2} score={float(scores[doc_id]):.4f} "
            f"chunk_id={item.get('chunk_id')} citation={item.get('citation_label')}"
        )
        preview = item.get("text_preview") or ""
        if preview:
            print("    ", preview[:180].replace("\n", " "))


def main() -> None:
    parser = argparse.ArgumentParser(description="Build BM25 index for BLHS chunks.")
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT, help="Path to blhs_chunks_all.jsonl")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR, help="Output directory for BM25 files")
    parser.add_argument("--bm25-file", default="blhs_bm25.pkl", help="Output BM25 pickle filename")
    parser.add_argument("--mapping-file", default="blhs_bm25_mapping.json", help="Output mapping JSON filename")
    parser.add_argument(
        "--no-legal-field-tokens",
        action="store_true",
        help="Disable synthetic legal tokens such as dieu_173/khoan_2/diem_a",
    )
    parser.add_argument("--test-query", default="", help="Optional query to test the built BM25 index")
    parser.add_argument("--test-top-k", type=int, default=10, help="Top-k for optional test query")
    args = parser.parse_args()

    input_path = args.input
    output_dir = args.output_dir
    bm25_path = output_dir / args.bm25_file
    mapping_path = output_dir / args.mapping_file

    if not input_path.exists():
        raise FileNotFoundError(f"Input file not found: {input_path}")

    add_legal_field_tokens = not args.no_legal_field_tokens

    print("=" * 80)
    print("BUILD BLHS BM25 INDEX")
    print("=" * 80)
    print(f"Input      : {input_path}")
    print(f"Output BM25: {bm25_path}")
    print(f"Mapping    : {mapping_path}")
    print(f"Legal field tokens: {add_legal_field_tokens}")

    chunks, bm25_texts, tokenized_corpus, mapping_docs = load_chunks(
        input_path=input_path,
        add_legal_field_tokens=add_legal_field_tokens,
    )

    print(f"Valid chunks: {len(chunks)}")
    print("Building BM25Okapi...")
    bm25 = BM25Okapi(tokenized_corpus)

    bm25_payload = {
        "index_type": "BM25Okapi",
        "bm25": bm25,
        "tokenized_corpus": tokenized_corpus,
        "chunk_ids": [chunk.chunk_id for chunk in chunks],
        "config": {
            "input": str(input_path),
            "bm25_text_formula": "title + citation_label + text + optional legal field tokens",
            "tokenizer": "regex_unicode_words_no_stopword_removal",
            "add_legal_field_tokens": add_legal_field_tokens,
        },
    }

    mapping_payload = {
        "index_type": "bm25",
        "input": str(input_path),
        "bm25_file": str(bm25_path),
        "total_docs": len(mapping_docs),
        "text_formula": "title + citation_label + text",
        "add_legal_field_tokens": add_legal_field_tokens,
        "docs": mapping_docs,
    }

    save_pickle(bm25_path, bm25_payload)
    save_json(mapping_path, mapping_payload)

    print("Done.")
    print(f"BM25 index : {bm25_path}")
    print(f"Mapping    : {mapping_path}")

    if args.test_query:
        test_query(bm25, mapping_docs, args.test_query, top_k=args.test_top_k)


if __name__ == "__main__":
    main()
