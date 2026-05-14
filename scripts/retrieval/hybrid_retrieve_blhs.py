#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Hybrid retrieval for BLHS GraphRAG.

Flow:
    query
      -> BM25 top_n
      -> FAISS dense top_n
      -> RRF fusion
      -> final seed chunk_ids

Install:
    pip install rank-bm25 sentence-transformers faiss-cpu numpy tqdm

PowerShell example:
    python scripts/retrieval/hybrid_retrieve_blhs.py `
      --query "Trộm cắp có tổ chức bị phạt bao nhiêu năm?" `
      --show-intermediate
"""

from __future__ import annotations

import argparse
import json
import pickle
import re
import unicodedata
from pathlib import Path
from typing import Any, Dict, Iterable, List, Tuple

import faiss
import numpy as np
from sentence_transformers import SentenceTransformer
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

DEFAULT_CHUNKS = Path("data/processed/chunks/blhs_chunks_all.jsonl")
DEFAULT_BM25_INDEX = Path("data/indexes/bm25/blhs_bm25.pkl")
DEFAULT_BM25_MAPPING = Path("data/indexes/bm25/blhs_bm25_mapping.json")
DEFAULT_FAISS_INDEX = Path("data/indexes/faiss/blhs_faiss.index")
DEFAULT_FAISS_MAPPING = Path("data/indexes/faiss/blhs_faiss_mapping.json")


def normalize_text(text: Any) -> str:
    if text is None:
        return ""
    text = unicodedata.normalize("NFC", str(text))
    text = text.replace("\u00a0", " ")
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def simple_vi_tokenize(text: str) -> List[str]:
    """Fallback tokenizer. Ideally this matches build_blhs_bm25_index.py."""
    text = normalize_text(text).lower()
    text = re.sub(r"điều\s+(\d+)", r"điều_\1", text)
    text = re.sub(r"khoản\s+(\d+)", r"khoản_\1", text)
    text = re.sub(r"điểm\s+([a-zA-Z])", lambda m: f"điểm_{m.group(1).lower()}", text)
    tokens = re.findall(r"[0-9]+(?:[.\-/][0-9]+)*|[a-zA-ZÀ-ỹĐđ_]+", text, flags=re.UNICODE)
    return [tok for tok in tokens if tok]


def is_e5_model(model_name: str) -> bool:
    return "e5" in model_name.lower()


def format_query_for_model(query: str, model_name: str) -> str:
    query = normalize_text(query)
    return "query: " + query if is_e5_model(model_name) else query


def read_jsonl(path: Path) -> Iterable[Tuple[int, Dict[str, Any]]]:
    with path.open("r", encoding="utf-8") as f:
        for line_no, line in enumerate(f, start=1):
            line = line.strip()
            if line:
                yield line_no, json.loads(line)


def load_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def get_docs_from_mapping(payload: Any) -> List[Dict[str, Any]]:
    if isinstance(payload, dict) and isinstance(payload.get("docs"), list):
        return payload["docs"]
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        numeric_keys = [k for k in payload.keys() if str(k).isdigit()]
        if numeric_keys:
            return [payload[str(i)] for i in sorted(map(int, numeric_keys))]
    raise ValueError("Unsupported mapping format. Expected {'docs': [...]}, list, or numeric-key dict.")


def load_chunk_store(path: Path) -> Dict[str, Dict[str, Any]]:
    store: Dict[str, Dict[str, Any]] = {}
    for line_no, raw in read_jsonl(path):
        metadata = raw.get("metadata") if isinstance(raw.get("metadata"), dict) else {}
        chunk_id = normalize_text(raw.get("chunk_id") or raw.get("id") or metadata.get("chunk_id"))
        if not chunk_id:
            raise ValueError(f"Missing chunk_id at line {line_no}")
        if chunk_id in store:
            raise ValueError(f"Duplicate chunk_id: {chunk_id}")
        store[chunk_id] = raw
    return store


def load_bm25(path: Path) -> Any:
    with path.open("rb") as f:
        obj = pickle.load(f)

    # Case 1: saved directly as BM25Okapi
    if hasattr(obj, "get_scores"):
        return obj

    # Case 2: saved as payload dict
    if isinstance(obj, dict):
        if "bm25" in obj:
            return obj["bm25"]

        # fallback scan
        for value in obj.values():
            if hasattr(value, "get_scores"):
                return value

    raise ValueError(
        f"Unsupported BM25 pickle format in {path}. "
        "Expected BM25Okapi or dict containing BM25 object."
    )


def load_bm25_docs(mapping_path: Path) -> List[Dict[str, Any]]:
    docs = get_docs_from_mapping(load_json(mapping_path))
    for i, doc in enumerate(docs):
        doc.setdefault("bm25_doc_id", i)
    return docs


def load_faiss_and_docs(index_path: Path, mapping_path: Path):
    index = faiss.read_index(str(index_path))
    payload = load_json(mapping_path)
    docs = get_docs_from_mapping(payload)
    for i, doc in enumerate(docs):
        doc.setdefault("vector_id", i)
    return index, docs, payload if isinstance(payload, dict) else {}


def retrieve_bm25(bm25: Any, bm25_docs: List[Dict[str, Any]], query: str, top_n: int) -> List[Dict[str, Any]]:
    tokens = simple_vi_tokenize(query)
    scores = np.asarray(bm25.get_scores(tokens), dtype=np.float32)

    if scores.shape[0] != len(bm25_docs):
        raise ValueError(f"BM25 score count {scores.shape[0]} != mapping docs {len(bm25_docs)}")

    top_n = min(top_n, len(bm25_docs))
    if top_n <= 0:
        return []

    candidate_ids = np.argpartition(-scores, top_n - 1)[:top_n]
    candidate_ids = candidate_ids[np.argsort(-scores[candidate_ids])]

    results = []
    for rank, doc_id in enumerate(candidate_ids, start=1):
        doc_id = int(doc_id)
        doc = bm25_docs[doc_id]
        chunk_id = doc.get("chunk_id")
        if chunk_id:
            results.append({"chunk_id": chunk_id, "rank": rank, "score": float(scores[doc_id]), "doc": doc})
    return results


def retrieve_dense(
    model: SentenceTransformer,
    faiss_index: faiss.Index,
    faiss_docs: List[Dict[str, Any]],
    query: str,
    top_n: int,
    model_name: str,
) -> List[Dict[str, Any]]:
    formatted_query = format_query_for_model(query, model_name)
    q_emb = model.encode(
        [formatted_query],
        convert_to_numpy=True,
        normalize_embeddings=True,
        show_progress_bar=False,
    ).astype("float32")

    top_n = min(top_n, len(faiss_docs))
    scores, ids = faiss_index.search(q_emb, top_n)

    results = []
    for rank, (vector_id, score) in enumerate(zip(ids[0], scores[0]), start=1):
        if vector_id < 0:
            continue
        vector_id = int(vector_id)
        doc = faiss_docs[vector_id]
        chunk_id = doc.get("chunk_id")
        if chunk_id:
            results.append({"chunk_id": chunk_id, "rank": rank, "score": float(score), "doc": doc})
    return results


def rrf_fusion(
    bm25_results: List[Dict[str, Any]],
    dense_results: List[Dict[str, Any]],
    rrf_k: int,
    bm25_weight: float = 1.0,
    dense_weight: float = 1.0,
) -> List[Dict[str, Any]]:
    fused: Dict[str, Dict[str, Any]] = {}

    def ensure(chunk_id: str) -> Dict[str, Any]:
        if chunk_id not in fused:
            fused[chunk_id] = {
                "chunk_id": chunk_id,
                "rrf_score": 0.0,
                "sources": [],
                "source_ranks": {},
                "raw_scores": {},
                "doc": {},
            }
        return fused[chunk_id]

    for item in bm25_results:
        out = ensure(item["chunk_id"])
        out["rrf_score"] += bm25_weight * (1.0 / (rrf_k + item["rank"]))
        out["sources"].append("bm25")
        out["source_ranks"]["bm25"] = item["rank"]
        out["raw_scores"]["bm25"] = item["score"]
        out["doc"].update(item.get("doc") or {})

    for item in dense_results:
        out = ensure(item["chunk_id"])
        out["rrf_score"] += dense_weight * (1.0 / (rrf_k + item["rank"]))
        out["sources"].append("dense")
        out["source_ranks"]["dense"] = item["rank"]
        out["raw_scores"]["dense"] = item["score"]
        out["doc"].update(item.get("doc") or {})

    for out in fused.values():
        out["sources"] = sorted(set(out["sources"]))

    return sorted(
        fused.values(),
        key=lambda x: (-x["rrf_score"], min(x["source_ranks"].values()), x["chunk_id"]),
    )


def chunk_preview(chunk: Dict[str, Any], fallback_doc: Dict[str, Any], max_chars: int = 280) -> str:
    text = normalize_text(
        chunk.get("text")
        or chunk.get("content")
        or fallback_doc.get("text_preview")
        or fallback_doc.get("embedding_text_preview")
    )
    return text[:max_chars]


def get_field(chunk: Dict[str, Any], doc: Dict[str, Any], key: str) -> Any:
    metadata = chunk.get("metadata") if isinstance(chunk.get("metadata"), dict) else {}
    return doc.get(key) or chunk.get(key) or metadata.get(key)


def enrich_results(fused_results: List[Dict[str, Any]], chunk_store: Dict[str, Dict[str, Any]], final_top_k: int):
    final = []
    for rank, item in enumerate(fused_results[:final_top_k], start=1):
        chunk_id = item["chunk_id"]
        doc = item.get("doc") or {}
        chunk = chunk_store.get(chunk_id, {})
        final.append({
            "rank": rank,
            "chunk_id": chunk_id,
            "rrf_score": round(float(item["rrf_score"]), 8),
            "sources": item["sources"],
            "source_ranks": item["source_ranks"],
            "raw_scores": item["raw_scores"],
            "chunk_type": get_field(chunk, doc, "chunk_type"),
            "source_id": get_field(chunk, doc, "source_id"),
            "represents_type": get_field(chunk, doc, "represents_type"),
            "article_no": get_field(chunk, doc, "article_no"),
            "clause_no": get_field(chunk, doc, "clause_no"),
            "point_no": get_field(chunk, doc, "point_no"),
            "title": get_field(chunk, doc, "title"),
            "citation_label": get_field(chunk, doc, "citation_label"),
            "text_preview": chunk_preview(chunk, doc),
        })
    return final


def print_results(title: str, results: List[Dict[str, Any]], chunk_store: Dict[str, Dict[str, Any]], top_k: int = 10) -> None:
    print(f"\n{title}")
    print("=" * len(title))
    for i, item in enumerate(results[:top_k], start=1):
        chunk_id = item["chunk_id"]
        doc = item.get("doc", item)
        chunk = chunk_store.get(chunk_id, {})
        citation = get_field(chunk, doc, "citation_label") or ""
        score = item.get("score", item.get("rrf_score", 0.0))
        print(f"#{i:<2} score={float(score):.6f} chunk_id={chunk_id} citation={citation}")
        preview = chunk_preview(chunk, doc)
        if preview:
            print("    " + preview.replace("\n", " ")[:280])


def save_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)


def main() -> None:
    parser = argparse.ArgumentParser(description="Hybrid BM25 + FAISS retrieval for BLHS GraphRAG.")
    parser.add_argument("--query", required=True, help="Vietnamese legal query")
    parser.add_argument("--chunks", type=Path, default=DEFAULT_CHUNKS)
    parser.add_argument("--bm25-index", type=Path, default=DEFAULT_BM25_INDEX)
    parser.add_argument("--bm25-mapping", type=Path, default=DEFAULT_BM25_MAPPING)
    parser.add_argument("--faiss-index", type=Path, default=DEFAULT_FAISS_INDEX)
    parser.add_argument("--faiss-mapping", type=Path, default=DEFAULT_FAISS_MAPPING)
    parser.add_argument("--model", default=None, help="Embedding model name. Default: read from FAISS mapping.")
    parser.add_argument("--device", default="cpu", help="Device for query embedding: cpu or cuda")
    parser.add_argument("--max-seq-length", type=int, default=512)
    parser.add_argument("--bm25-top-n", type=int, default=20)
    parser.add_argument("--dense-top-n", type=int, default=20)
    parser.add_argument("--rrf-k", type=int, default=60)
    parser.add_argument("--bm25-weight", type=float, default=1.0)
    parser.add_argument("--dense-weight", type=float, default=1.0)
    parser.add_argument("--final-top-k", type=int, default=10)
    parser.add_argument("--show-intermediate", action="store_true")
    parser.add_argument("--output-json", type=Path, default=None)
    args = parser.parse_args()

    for p in [args.chunks, args.bm25_index, args.bm25_mapping, args.faiss_index, args.faiss_mapping]:
        if not p.exists():
            raise FileNotFoundError(f"File not found: {p}")

    print("=" * 80)
    print("HYBRID RETRIEVE BLHS")
    print("=" * 80)
    print("Query:", args.query)

    chunk_store = load_chunk_store(args.chunks)
    bm25 = load_bm25(args.bm25_index)
    bm25_docs = load_bm25_docs(args.bm25_mapping)
    faiss_index, faiss_docs, faiss_payload = load_faiss_and_docs(args.faiss_index, args.faiss_mapping)

    if faiss_index.ntotal != len(faiss_docs):
        raise ValueError(f"FAISS ntotal {faiss_index.ntotal} != FAISS mapping docs {len(faiss_docs)}")

    model_name = args.model or faiss_payload.get("model_name")
    if not model_name:
        raise ValueError("Embedding model name not provided and not found in FAISS mapping. Use --model.")

    print(f"Chunk store : {len(chunk_store):,}")
    print(f"BM25 docs   : {len(bm25_docs):,}")
    print(f"FAISS docs  : {len(faiss_docs):,}")
    print(f"Model       : {model_name}")
    print(f"Device      : {args.device}")

    bm25_results = retrieve_bm25(bm25, bm25_docs, args.query, args.bm25_top_n)

    model = SentenceTransformer(model_name, device=args.device)
    model.max_seq_length = args.max_seq_length

    dense_results = retrieve_dense(model, faiss_index, faiss_docs, args.query, args.dense_top_n, model_name)

    fused = rrf_fusion(
        bm25_results=bm25_results,
        dense_results=dense_results,
        rrf_k=args.rrf_k,
        bm25_weight=args.bm25_weight,
        dense_weight=args.dense_weight,
    )
    final_results = enrich_results(fused, chunk_store, args.final_top_k)

    if args.show_intermediate:
        print_results("[BM25 RESULTS]", bm25_results, chunk_store, top_k=min(10, args.bm25_top_n))
        print_results("[DENSE RESULTS]", dense_results, chunk_store, top_k=min(10, args.dense_top_n))

    print("\n[FUSED RRF RESULTS]")
    print("===================")
    for item in final_results:
        print(
            f"#{item['rank']:<2} rrf={item['rrf_score']:.6f} "
            f"sources={','.join(item['sources'])} ranks={item['source_ranks']} "
            f"chunk_id={item['chunk_id']} citation={item.get('citation_label')}"
        )
        if item.get("text_preview"):
            print("    " + item["text_preview"].replace("\n", " ")[:280])

    payload = {
        "query": args.query,
        "config": {
            "bm25_top_n": args.bm25_top_n,
            "dense_top_n": args.dense_top_n,
            "rrf_k": args.rrf_k,
            "bm25_weight": args.bm25_weight,
            "dense_weight": args.dense_weight,
            "final_top_k": args.final_top_k,
            "model_name": model_name,
        },
        "results": final_results,
    }

    if args.output_json:
        save_json(args.output_json, payload)
        print(f"\nSaved result JSON: {args.output_json}")


if __name__ == "__main__":
    main()
