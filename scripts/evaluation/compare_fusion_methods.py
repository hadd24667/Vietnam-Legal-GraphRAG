#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Compare BM25 + FAISS fusion methods: weighted sum vs RRF."""

from __future__ import annotations

import argparse
import json
import logging
import pickle
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Sequence, Tuple

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

CURRENT_DIR = Path(__file__).resolve().parent
if str(CURRENT_DIR) not in sys.path:
    sys.path.insert(0, str(CURRENT_DIR))

from retrieval_eval_utils import (  # noqa: E402
    evaluate_retrieval,
    load_jsonl,
    metrics_for_prediction,
    min_max_normalize,
    save_csv,
    save_json,
)


DEFAULT_CHUNKS = Path("data/processed/legal_chunks.jsonl")
PROJECT_CHUNKS_HINT = Path("data/processed/chunks/blhs_chunks_all.jsonl")
DEFAULT_QUESTIONS = Path("data/eval/retrieval_questions.jsonl")
DEFAULT_BM25_INDEX = Path("data/indexes/blhs_bm25.pkl")
PROJECT_BM25_HINT = Path("data/indexes/bm25/blhs_bm25.pkl")
DEFAULT_FAISS_INDEX = Path("data/indexes/blhs_faiss.index")
PROJECT_FAISS_HINT = Path("data/indexes/faiss/blhs_faiss.index")
DEFAULT_OUTPUT_JSON = Path("data/eval/results/fusion_comparison.json")
DEFAULT_OUTPUT_CSV = Path("data/eval/results/fusion_comparison.csv")


def normalize_text(text: Any) -> str:
    if text is None:
        return ""
    text = unicodedata.normalize("NFC", str(text))
    text = text.replace("\u00a0", " ")
    return re.sub(r"\s+", " ", text).strip()


def tokenize_vi_legal(text: str) -> List[str]:
    text = normalize_text(text).lower()
    return [tok for tok in re.findall(r"\w+", text, flags=re.UNICODE) if tok.strip("_")]


def load_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def get_docs_from_mapping(payload: Any) -> List[Dict[str, Any]]:
    if isinstance(payload, dict) and isinstance(payload.get("docs"), list):
        return payload["docs"]
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        numeric_keys = [key for key in payload.keys() if str(key).isdigit()]
        if numeric_keys:
            return [payload[str(i)] for i in sorted(map(int, numeric_keys))]
    raise ValueError("Unsupported mapping format. Expected {'docs': [...]}, list, or numeric-key dict.")


def infer_mapping_path(index_path: Path, mapping_name: str) -> Path:
    return index_path.with_name(mapping_name)


def load_chunk_ids(path: Path) -> set[str]:
    ids: set[str] = set()
    for line_no, raw in enumerate(load_jsonl(path), start=1):
        metadata = raw.get("metadata") if isinstance(raw.get("metadata"), dict) else {}
        cid = normalize_text(raw.get("chunk_id") or raw.get("id") or metadata.get("chunk_id"))
        if not cid:
            raise ValueError(f"Missing chunk_id in {path}:{line_no}")
        if cid in ids:
            raise ValueError(f"Duplicate chunk_id in chunks: {cid}")
        ids.add(cid)
    return ids


def load_bm25(path: Path) -> Any:
    with path.open("rb") as f:
        obj = pickle.load(f)

    if hasattr(obj, "get_scores"):
        return obj
    if isinstance(obj, dict):
        if hasattr(obj.get("bm25"), "get_scores"):
            return obj["bm25"]
        for value in obj.values():
            if hasattr(value, "get_scores"):
                return value
    raise ValueError(f"Unsupported BM25 pickle format in {path}. Expected BM25Okapi or dict containing BM25 object.")


def load_bm25_docs(mapping_path: Path) -> List[Dict[str, Any]]:
    docs = get_docs_from_mapping(load_json(mapping_path))
    for i, doc in enumerate(docs):
        doc.setdefault("bm25_doc_id", i)
    return docs


def load_faiss(index_path: Path, mapping_path: Path) -> Tuple[Any, List[Dict[str, Any]], Dict[str, Any]]:
    try:
        import faiss  # type: ignore
    except ImportError as exc:
        raise ImportError("Missing dependency: faiss. Install faiss-cpu before running fusion evaluation.") from exc

    index = faiss.read_index(str(index_path))
    payload = load_json(mapping_path)
    docs = get_docs_from_mapping(payload)
    for i, doc in enumerate(docs):
        doc.setdefault("vector_id", i)
    metadata = payload if isinstance(payload, dict) else {}
    return index, docs, metadata


def load_embedding_model(model_name: str, device: str, max_seq_length: int) -> Any:
    try:
        from sentence_transformers import SentenceTransformer  # type: ignore
    except ImportError as exc:
        raise ImportError("Missing dependency: sentence-transformers. Install it before running fusion evaluation.") from exc

    model = SentenceTransformer(model_name, device=device)
    model.max_seq_length = max_seq_length
    return model


def format_query_for_model(query: str, model_name: str) -> str:
    query = normalize_text(query)
    return f"query: {query}" if "e5" in model_name.lower() else query


def retrieve_bm25(bm25: Any, docs: Sequence[Mapping[str, Any]], query: str, top_n: int) -> List[Dict[str, Any]]:
    scores = bm25.get_scores(tokenize_vi_legal(query))
    if len(scores) != len(docs):
        raise ValueError(f"BM25 score count {len(scores)} != mapping docs {len(docs)}")

    ranked = sorted(enumerate(scores), key=lambda item: (-float(item[1]), str(docs[item[0]].get("chunk_id", ""))))
    results: List[Dict[str, Any]] = []
    for rank, (doc_id, score) in enumerate(ranked[:top_n], start=1):
        cid = docs[doc_id].get("chunk_id")
        if cid:
            results.append({"chunk_id": str(cid), "rank": rank, "score": float(score)})
    return results


def retrieve_dense(
    model: Any,
    faiss_index: Any,
    docs: Sequence[Mapping[str, Any]],
    query: str,
    top_n: int,
    model_name: str,
) -> List[Dict[str, Any]]:
    formatted = format_query_for_model(query, model_name)
    query_embedding = model.encode(
        [formatted],
        convert_to_numpy=True,
        normalize_embeddings=True,
        show_progress_bar=False,
    ).astype("float32")

    scores, ids = faiss_index.search(query_embedding, min(top_n, len(docs)))
    results: List[Dict[str, Any]] = []
    for rank, (vector_id, score) in enumerate(zip(ids[0], scores[0]), start=1):
        vector_id = int(vector_id)
        if vector_id < 0:
            continue
        cid = docs[vector_id].get("chunk_id")
        if cid:
            results.append({"chunk_id": str(cid), "rank": rank, "score": float(score)})
    return results


def weighted_sum_fusion(
    bm25_results: Sequence[Mapping[str, Any]],
    dense_results: Sequence[Mapping[str, Any]],
    alpha: float,
    beta: float,
) -> List[Dict[str, Any]]:
    bm25_norm = min_max_normalize([float(item["score"]) for item in bm25_results])
    dense_norm = min_max_normalize([float(item["score"]) for item in dense_results])
    fused: Dict[str, Dict[str, Any]] = {}

    for item, norm_score in zip(bm25_results, bm25_norm):
        cid = str(item["chunk_id"])
        out = fused.setdefault(cid, _empty_fused_item(cid))
        out["weighted_score"] += alpha * norm_score
        out["source_ranks"]["bm25"] = int(item["rank"])
        out["raw_scores"]["bm25"] = float(item["score"])
        out["normalized_scores"]["bm25"] = norm_score
        out["sources"].append("bm25")

    for item, norm_score in zip(dense_results, dense_norm):
        cid = str(item["chunk_id"])
        out = fused.setdefault(cid, _empty_fused_item(cid))
        out["weighted_score"] += beta * norm_score
        out["source_ranks"]["dense"] = int(item["rank"])
        out["raw_scores"]["dense"] = float(item["score"])
        out["normalized_scores"]["dense"] = norm_score
        out["sources"].append("dense")

    return _sort_fused(fused.values(), score_key="weighted_score")


def rrf_fusion(
    bm25_results: Sequence[Mapping[str, Any]],
    dense_results: Sequence[Mapping[str, Any]],
    rrf_k: int,
) -> List[Dict[str, Any]]:
    fused: Dict[str, Dict[str, Any]] = {}

    for source_name, results in (("bm25", bm25_results), ("dense", dense_results)):
        for item in results:
            cid = str(item["chunk_id"])
            out = fused.setdefault(cid, _empty_fused_item(cid))
            rank = int(item["rank"])
            out["rrf_score"] += 1.0 / (rrf_k + rank)
            out["source_ranks"][source_name] = rank
            out["raw_scores"][source_name] = float(item["score"])
            out["sources"].append(source_name)

    return _sort_fused(fused.values(), score_key="rrf_score")


def _empty_fused_item(chunk_id: str) -> Dict[str, Any]:
    return {
        "chunk_id": chunk_id,
        "weighted_score": 0.0,
        "rrf_score": 0.0,
        "source_ranks": {},
        "raw_scores": {},
        "normalized_scores": {},
        "sources": [],
    }


def _sort_fused(items: Iterable[Dict[str, Any]], score_key: str) -> List[Dict[str, Any]]:
    normalized = []
    for item in items:
        item["sources"] = sorted(set(item["sources"]))
        normalized.append(item)
    return sorted(
        normalized,
        key=lambda item: (
            -float(item.get(score_key, 0.0)),
            min(item["source_ranks"].values()) if item["source_ranks"] else 10**9,
            item["chunk_id"],
        ),
    )


def validate_question_gold(questions: Sequence[Mapping[str, Any]], chunk_ids: set[str]) -> None:
    for question in questions:
        missing = [cid for cid in question.get("relevant_chunk_ids", []) if cid not in chunk_ids]
        if missing:
            logging.warning("Question %s has missing relevant_chunk_ids: %s", question.get("id"), missing)


def build_payload(
    questions: Sequence[Mapping[str, Any]],
    predictions: Mapping[str, Mapping[str, Sequence[str]]],
    top10_by_method: Mapping[str, Mapping[str, Sequence[str]]],
    config: Mapping[str, Any],
) -> Dict[str, Any]:
    eval_result = evaluate_retrieval(predictions, questions, ks=(5, 10))
    per_query: List[Dict[str, Any]] = []

    for question in questions:
        qid = str(question["id"])
        row: Dict[str, Any] = {
            "id": qid,
            "query": question.get("query", ""),
            "query_type": question.get("query_type", ""),
            "gold": question.get("relevant_chunk_ids", []),
        }
        for method in predictions:
            pred_ids = list(predictions[method].get(qid, []))
            row[f"{method}_top10"] = list(top10_by_method[method].get(qid, []))
            row[f"{method}_metrics"] = metrics_for_prediction(pred_ids, row["gold"], ks=(5, 10))
        per_query.append(row)

    return {
        "config": dict(config),
        "summary": eval_result["summary"],
        "per_query": per_query,
    }


def build_csv_rows(payload: Mapping[str, Any]) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    summary = payload["summary"]
    for method, metrics in summary.items():
        row = {"row_type": "summary", "method": method, "id": "", "query": "", "query_type": ""}
        row.update(metrics)
        rows.append(row)

    for item in payload["per_query"]:
        for method in summary.keys():
            row = {
                "row_type": "per_query",
                "method": method,
                "id": item["id"],
                "query": item["query"],
                "query_type": item["query_type"],
                "gold": item["gold"],
                "top10": item[f"{method}_top10"],
            }
            row.update(item[f"{method}_metrics"])
            rows.append(row)
    return rows


def check_input_file(path: Path, label: str) -> None:
    if path.exists():
        return
    hint = ""
    if label == "chunks" and path == DEFAULT_CHUNKS and PROJECT_CHUNKS_HINT.exists():
        hint = f" Existing project chunks file found at {PROJECT_CHUNKS_HINT}; pass it via --chunks."
    elif label == "bm25-index" and path == DEFAULT_BM25_INDEX and PROJECT_BM25_HINT.exists():
        hint = f" Existing project BM25 index found at {PROJECT_BM25_HINT}; pass it via --bm25-index."
    elif label == "faiss-index" and path == DEFAULT_FAISS_INDEX and PROJECT_FAISS_HINT.exists():
        hint = f" Existing project FAISS index found at {PROJECT_FAISS_HINT}; pass it via --faiss-index."
    raise FileNotFoundError(f"{label} file not found: {path}.{hint}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Compare weighted-sum and RRF fusion for BM25 + FAISS.")
    parser.add_argument("--chunks", type=Path, default=DEFAULT_CHUNKS)
    parser.add_argument("--questions", type=Path, default=DEFAULT_QUESTIONS)
    parser.add_argument("--bm25-index", type=Path, default=DEFAULT_BM25_INDEX)
    parser.add_argument("--bm25-mapping", type=Path, default=None)
    parser.add_argument("--faiss-index", type=Path, default=DEFAULT_FAISS_INDEX)
    parser.add_argument("--faiss-mapping", type=Path, default=None)
    parser.add_argument("--embedding-model", default="BAAI/bge-m3")
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--max-seq-length", type=int, default=512)
    parser.add_argument("--bm25-top-n", type=int, default=50)
    parser.add_argument("--dense-top-n", type=int, default=50)
    parser.add_argument("--final-top-k", type=int, default=10)
    parser.add_argument("--alpha", type=float, default=0.5)
    parser.add_argument("--beta", type=float, default=0.5)
    parser.add_argument("--rrf-k", type=int, default=60)
    parser.add_argument("--output-json", type=Path, default=DEFAULT_OUTPUT_JSON)
    parser.add_argument("--output-csv", type=Path, default=DEFAULT_OUTPUT_CSV)
    parser.add_argument("--log-level", default="INFO")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    logging.basicConfig(level=getattr(logging, args.log_level.upper(), logging.INFO), format="[%(levelname)s] %(message)s")

    bm25_mapping = args.bm25_mapping or infer_mapping_path(args.bm25_index, "blhs_bm25_mapping.json")
    faiss_mapping = args.faiss_mapping or infer_mapping_path(args.faiss_index, "blhs_faiss_mapping.json")

    for label, path in (
        ("chunks", args.chunks),
        ("questions", args.questions),
        ("bm25-index", args.bm25_index),
        ("bm25-mapping", bm25_mapping),
        ("faiss-index", args.faiss_index),
        ("faiss-mapping", faiss_mapping),
    ):
        check_input_file(path, label)

    logging.info("Loading chunks for gold validation: %s", args.chunks)
    chunk_ids = load_chunk_ids(args.chunks)

    logging.info("Loading questions: %s", args.questions)
    questions = load_jsonl(args.questions)
    validate_question_gold(questions, chunk_ids)

    logging.info("Loading BM25 index: %s", args.bm25_index)
    bm25 = load_bm25(args.bm25_index)
    bm25_docs = load_bm25_docs(bm25_mapping)
    logging.info("Loaded %d BM25 docs", len(bm25_docs))

    logging.info("Loading FAISS index: %s", args.faiss_index)
    faiss_index, faiss_docs, faiss_metadata = load_faiss(args.faiss_index, faiss_mapping)
    if faiss_index.ntotal != len(faiss_docs):
        raise ValueError(f"FAISS ntotal {faiss_index.ntotal} != mapping docs {len(faiss_docs)}")
    logging.info("Loaded %d FAISS docs", len(faiss_docs))

    model_name = args.embedding_model or faiss_metadata.get("model_name")
    logging.info("Loading embedding model: %s on %s", model_name, args.device)
    model = load_embedding_model(model_name, args.device, args.max_seq_length)

    predictions: Dict[str, Dict[str, List[str]]] = {"Weighted Sum": {}, "RRF": {}}
    top10_by_method: Dict[str, Dict[str, List[str]]] = {"Weighted Sum": {}, "RRF": {}}

    for i, question in enumerate(questions, start=1):
        qid = str(question["id"])
        query = str(question["query"])
        logging.info("Retrieving %s/%s: %s", i, len(questions), qid)

        bm25_results = retrieve_bm25(bm25, bm25_docs, query, args.bm25_top_n)
        dense_results = retrieve_dense(model, faiss_index, faiss_docs, query, args.dense_top_n, model_name)

        weighted = weighted_sum_fusion(bm25_results, dense_results, alpha=args.alpha, beta=args.beta)
        rrf = rrf_fusion(bm25_results, dense_results, rrf_k=args.rrf_k)

        predictions["Weighted Sum"][qid] = [item["chunk_id"] for item in weighted[: args.final_top_k]]
        predictions["RRF"][qid] = [item["chunk_id"] for item in rrf[: args.final_top_k]]
        top10_by_method["Weighted Sum"][qid] = predictions["Weighted Sum"][qid][:10]
        top10_by_method["RRF"][qid] = predictions["RRF"][qid][:10]

    config = {
        "chunks": str(args.chunks),
        "questions": str(args.questions),
        "bm25_index": str(args.bm25_index),
        "bm25_mapping": str(bm25_mapping),
        "faiss_index": str(args.faiss_index),
        "faiss_mapping": str(faiss_mapping),
        "embedding_model": model_name,
        "device": args.device,
        "bm25_top_n": args.bm25_top_n,
        "dense_top_n": args.dense_top_n,
        "final_top_k": args.final_top_k,
        "alpha": args.alpha,
        "beta": args.beta,
        "rrf_k": args.rrf_k,
    }
    payload = build_payload(questions, predictions, top10_by_method, config)

    logging.info("Saving JSON: %s", args.output_json)
    save_json(args.output_json, payload)
    logging.info("Saving CSV: %s", args.output_csv)
    save_csv(args.output_csv, build_csv_rows(payload))
    logging.info("Done")


if __name__ == "__main__":
    main()
