#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Compare lexical retrieval methods: TF-IDF vs BM25."""

from __future__ import annotations

import argparse
import logging
import math
import re
import sys
import unicodedata
from collections import Counter, defaultdict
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
    save_csv,
    save_json,
)


DEFAULT_CHUNKS = Path("data/processed/legal_chunks.jsonl")
PROJECT_CHUNKS_HINT = Path("data/processed/chunks/blhs_chunks_all.jsonl")
DEFAULT_QUESTIONS = Path("data/eval/retrieval_questions.jsonl")
DEFAULT_OUTPUT_JSON = Path("data/eval/results/lexical_comparison.json")
DEFAULT_OUTPUT_CSV = Path("data/eval/results/lexical_comparison.csv")


def normalize_text(text: Any) -> str:
    if text is None:
        return ""
    text = unicodedata.normalize("NFC", str(text))
    text = text.replace("\u00a0", " ")
    return re.sub(r"\s+", " ", text).strip()


def tokenize_vi_legal(text: str) -> List[str]:
    text = normalize_text(text).lower()
    return [tok for tok in re.findall(r"\w+", text, flags=re.UNICODE) if tok.strip("_")]


def chunk_id(raw: Mapping[str, Any]) -> str:
    metadata = raw.get("metadata") if isinstance(raw.get("metadata"), dict) else {}
    return normalize_text(raw.get("chunk_id") or raw.get("id") or metadata.get("chunk_id"))


def chunk_text(raw: Mapping[str, Any]) -> str:
    metadata = raw.get("metadata") if isinstance(raw.get("metadata"), dict) else {}
    return normalize_text(
        raw.get("text")
        or raw.get("content")
        or raw.get("embedding_text")
        or metadata.get("text")
        or raw.get("title")
        or ""
    )


def load_chunks(path: Path) -> Tuple[List[str], List[str]]:
    rows = load_jsonl(path)
    ids: List[str] = []
    texts: List[str] = []
    seen = set()

    for line_no, raw in enumerate(rows, start=1):
        cid = chunk_id(raw)
        if not cid:
            raise ValueError(f"Missing chunk_id in {path}:{line_no}")
        if cid in seen:
            raise ValueError(f"Duplicate chunk_id in chunks: {cid}")
        text = chunk_text(raw)
        if not text:
            logging.warning("Skipping empty-text chunk: %s", cid)
            continue
        seen.add(cid)
        ids.append(cid)
        texts.append(text)

    if not ids:
        raise ValueError(f"No valid chunks loaded from {path}")
    return ids, texts


class TfidfIndex:
    def __init__(self, chunk_ids: Sequence[str], tokenized_docs: Sequence[Sequence[str]]) -> None:
        self.chunk_ids = list(chunk_ids)
        self.doc_vectors: List[Dict[str, float]] = []
        self.inverted: Dict[str, List[Tuple[int, float]]] = defaultdict(list)
        self.idf = self._compute_idf(tokenized_docs)

        for doc_id, tokens in enumerate(tokenized_docs):
            weights = self._vectorize_tokens(tokens)
            norm = math.sqrt(sum(weight * weight for weight in weights.values())) or 1.0
            normalized = {term: weight / norm for term, weight in weights.items()}
            self.doc_vectors.append(normalized)
            for term, weight in normalized.items():
                self.inverted[term].append((doc_id, weight))

    def retrieve(self, query: str, top_k: int) -> List[Tuple[str, float]]:
        query_weights = self._vectorize_tokens(tokenize_vi_legal(query))
        norm = math.sqrt(sum(weight * weight for weight in query_weights.values())) or 1.0
        query_vector = {term: weight / norm for term, weight in query_weights.items()}

        scores: Dict[int, float] = defaultdict(float)
        for term, q_weight in query_vector.items():
            for doc_id, d_weight in self.inverted.get(term, []):
                scores[doc_id] += q_weight * d_weight

        ranked = sorted(scores.items(), key=lambda item: (-item[1], self.chunk_ids[item[0]]))
        return [(self.chunk_ids[doc_id], float(score)) for doc_id, score in ranked[:top_k]]

    def _compute_idf(self, tokenized_docs: Sequence[Sequence[str]]) -> Dict[str, float]:
        doc_count = len(tokenized_docs)
        df: Counter[str] = Counter()
        for tokens in tokenized_docs:
            df.update(set(tokens))
        return {term: math.log((doc_count + 1) / (freq + 1)) + 1.0 for term, freq in df.items()}

    def _vectorize_tokens(self, tokens: Sequence[str]) -> Dict[str, float]:
        counts = Counter(tokens)
        total = sum(counts.values()) or 1
        return {
            term: (count / total) * self.idf.get(term, 0.0)
            for term, count in counts.items()
            if term in self.idf
        }


class BM25Index:
    def __init__(
        self,
        chunk_ids: Sequence[str],
        tokenized_docs: Sequence[Sequence[str]],
        k1: float = 1.5,
        b: float = 0.75,
    ) -> None:
        self.chunk_ids = list(chunk_ids)
        self.doc_lengths = [len(tokens) for tokens in tokenized_docs]
        self.avgdl = sum(self.doc_lengths) / len(self.doc_lengths)
        self.k1 = k1
        self.b = b
        self.idf = self._compute_idf(tokenized_docs)
        self.inverted: Dict[str, List[Tuple[int, int]]] = defaultdict(list)

        for doc_id, tokens in enumerate(tokenized_docs):
            for term, tf in Counter(tokens).items():
                self.inverted[term].append((doc_id, tf))

    def retrieve(self, query: str, top_k: int) -> List[Tuple[str, float]]:
        scores: Dict[int, float] = defaultdict(float)
        for term in tokenize_vi_legal(query):
            idf = self.idf.get(term)
            if idf is None:
                continue
            for doc_id, tf in self.inverted.get(term, []):
                dl = self.doc_lengths[doc_id]
                denom = tf + self.k1 * (1.0 - self.b + self.b * dl / self.avgdl)
                scores[doc_id] += idf * (tf * (self.k1 + 1.0)) / denom

        ranked = sorted(scores.items(), key=lambda item: (-item[1], self.chunk_ids[item[0]]))
        return [(self.chunk_ids[doc_id], float(score)) for doc_id, score in ranked[:top_k]]

    def _compute_idf(self, tokenized_docs: Sequence[Sequence[str]]) -> Dict[str, float]:
        doc_count = len(tokenized_docs)
        df: Counter[str] = Counter()
        for tokens in tokenized_docs:
            df.update(set(tokens))
        return {
            term: math.log(1.0 + (doc_count - freq + 0.5) / (freq + 0.5))
            for term, freq in df.items()
        }


def validate_question_gold(questions: Sequence[Mapping[str, Any]], chunk_ids: Sequence[str]) -> None:
    available = set(chunk_ids)
    for question in questions:
        missing = [cid for cid in question.get("relevant_chunk_ids", []) if cid not in available]
        if missing:
            logging.warning("Question %s has missing relevant_chunk_ids: %s", question.get("id"), missing)


def build_payload(
    questions: Sequence[Mapping[str, Any]],
    predictions: Mapping[str, Mapping[str, Sequence[str]]],
    top10_by_method: Mapping[str, Mapping[str, Sequence[str]]],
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
            metrics = metrics_for_prediction(pred_ids, row["gold"], ks=(5, 10))
            row[f"{method}_top10"] = list(top10_by_method[method].get(qid, []))
            row[f"{method}_metrics"] = metrics
        per_query.append(row)

    return {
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
            metrics = item[f"{method}_metrics"]
            row = {
                "row_type": "per_query",
                "method": method,
                "id": item["id"],
                "query": item["query"],
                "query_type": item["query_type"],
                "gold": item["gold"],
                "top10": item[f"{method}_top10"],
            }
            row.update(metrics)
            rows.append(row)
    return rows


def check_input_file(path: Path, label: str) -> None:
    if path.exists():
        return
    hint = ""
    if label == "chunks" and path == DEFAULT_CHUNKS and PROJECT_CHUNKS_HINT.exists():
        hint = f" Existing project chunks file found at {PROJECT_CHUNKS_HINT}; pass it via --chunks."
    raise FileNotFoundError(f"{label} file not found: {path}.{hint}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Compare TF-IDF and BM25 retrieval on BLHS chunks.")
    parser.add_argument("--chunks", type=Path, default=DEFAULT_CHUNKS)
    parser.add_argument("--questions", type=Path, default=DEFAULT_QUESTIONS)
    parser.add_argument("--output-json", type=Path, default=DEFAULT_OUTPUT_JSON)
    parser.add_argument("--output-csv", type=Path, default=DEFAULT_OUTPUT_CSV)
    parser.add_argument("--top-k", type=int, default=10, help="Top-k retrieved per method for evaluation output.")
    parser.add_argument("--log-level", default="INFO")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    logging.basicConfig(level=getattr(logging, args.log_level.upper(), logging.INFO), format="[%(levelname)s] %(message)s")

    check_input_file(args.chunks, "chunks")
    check_input_file(args.questions, "questions")

    logging.info("Loading chunks: %s", args.chunks)
    chunk_ids, texts = load_chunks(args.chunks)
    logging.info("Loaded %d chunks", len(chunk_ids))

    logging.info("Loading questions: %s", args.questions)
    questions = load_jsonl(args.questions)
    validate_question_gold(questions, chunk_ids)
    logging.info("Loaded %d questions", len(questions))

    logging.info("Tokenizing corpus")
    tokenized_docs = [tokenize_vi_legal(text) for text in texts]

    logging.info("Building TF-IDF index")
    tfidf = TfidfIndex(chunk_ids, tokenized_docs)

    logging.info("Building BM25 index")
    bm25 = BM25Index(chunk_ids, tokenized_docs)

    predictions: Dict[str, Dict[str, List[str]]] = {"TF-IDF": {}, "BM25": {}}
    top10_by_method: Dict[str, Dict[str, List[str]]] = {"TF-IDF": {}, "BM25": {}}
    top_k = max(args.top_k, 10)

    for question in questions:
        qid = str(question["id"])
        query = str(question["query"])
        tfidf_results = tfidf.retrieve(query, top_k=top_k)
        bm25_results = bm25.retrieve(query, top_k=top_k)
        predictions["TF-IDF"][qid] = [cid for cid, _score in tfidf_results]
        predictions["BM25"][qid] = [cid for cid, _score in bm25_results]
        top10_by_method["TF-IDF"][qid] = predictions["TF-IDF"][qid][:10]
        top10_by_method["BM25"][qid] = predictions["BM25"][qid][:10]

    payload = build_payload(questions, predictions, top10_by_method)

    logging.info("Saving JSON: %s", args.output_json)
    save_json(args.output_json, payload)
    logging.info("Saving CSV: %s", args.output_csv)
    save_csv(args.output_csv, build_csv_rows(payload))
    logging.info("Done")


if __name__ == "__main__":
    main()
