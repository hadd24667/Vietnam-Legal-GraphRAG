#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Shared utilities for retrieval evaluation experiments."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Sequence


def load_jsonl(path: str | Path) -> List[Dict[str, Any]]:
    """Load a JSONL file into memory."""
    input_path = Path(path)
    rows: List[Dict[str, Any]] = []
    with input_path.open("r", encoding="utf-8") as f:
        for line_no, line in enumerate(f, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSON at {input_path}:{line_no}: {exc}") from exc
            if not isinstance(obj, dict):
                raise ValueError(f"Expected JSON object at {input_path}:{line_no}")
            rows.append(obj)
    return rows


def save_json(path: str | Path, data: Any) -> None:
    """Save data as pretty UTF-8 JSON."""
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def save_csv(path: str | Path, rows: Sequence[Mapping[str, Any]]) -> None:
    """Save rows to CSV. Complex values are JSON-encoded for report friendliness."""
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    fieldnames: List[str] = []
    seen = set()
    for row in rows:
        for key in row.keys():
            if key not in seen:
                fieldnames.append(str(key))
                seen.add(key)

    with output_path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: _csv_value(row.get(key)) for key in fieldnames})


def recall_at_k(pred_ids: Sequence[str], gold_ids: Iterable[str], k: int) -> float:
    """Recall@k = relevant retrieved in top-k / total relevant."""
    gold = set(gold_ids)
    if not gold:
        return 0.0
    pred = set(pred_ids[:k])
    return len(pred & gold) / len(gold)


def precision_at_k(pred_ids: Sequence[str], gold_ids: Iterable[str], k: int) -> float:
    """Precision@k = relevant retrieved in top-k / k."""
    if k <= 0:
        return 0.0
    gold = set(gold_ids)
    pred = list(pred_ids[:k])
    if not pred:
        return 0.0
    return len(set(pred) & gold) / k


def hit_at_k(pred_ids: Sequence[str], gold_ids: Iterable[str], k: int) -> int:
    """Hit@k is 1 if any relevant id appears in top-k, otherwise 0."""
    gold = set(gold_ids)
    return int(any(pred_id in gold for pred_id in pred_ids[:k]))


def mrr_at_k(pred_ids: Sequence[str], gold_ids: Iterable[str], k: int) -> float:
    """MRR@k using the rank of the first relevant result."""
    gold = set(gold_ids)
    for rank, pred_id in enumerate(pred_ids[:k], start=1):
        if pred_id in gold:
            return 1.0 / rank
    return 0.0


def evaluate_retrieval(
    predictions: Mapping[str, Mapping[str, Sequence[str]]],
    questions: Sequence[Mapping[str, Any]],
    ks: Sequence[int] = (5, 10),
) -> Dict[str, Any]:
    """
    Evaluate retrieval predictions.

    predictions format:
        {
          "BM25": {"Q001": ["chunk1", ...]},
          "TF-IDF": {"Q001": ["chunk2", ...]}
        }
    """
    question_by_id = {str(q["id"]): q for q in questions}
    summary: Dict[str, Dict[str, float]] = {}
    per_query: List[Dict[str, Any]] = []

    for method, method_predictions in predictions.items():
        metric_rows: List[Dict[str, float]] = []

        for qid, question in question_by_id.items():
            gold = [str(x) for x in question.get("relevant_chunk_ids", [])]
            pred_ids = [str(x) for x in method_predictions.get(qid, [])]
            metrics = _metrics_for_query(pred_ids, gold, ks)
            metric_rows.append(metrics)
            per_query.append(
                {
                    "method": method,
                    "id": qid,
                    "query": question.get("query", ""),
                    "gold": gold,
                    "top10": pred_ids[:10],
                    "metrics": metrics,
                }
            )

        summary[method] = _mean_metrics(metric_rows)

    return {"summary": summary, "per_query": per_query}


def min_max_normalize(scores: Sequence[float]) -> List[float]:
    """Normalize scores to [0, 1] with stable behavior for constant lists."""
    if not scores:
        return []
    values = [float(score) for score in scores]
    min_score = min(values)
    max_score = max(values)
    if max_score == min_score:
        return [1.0 for _ in values]
    span = max_score - min_score
    return [(score - min_score) / span for score in values]


def metrics_for_prediction(
    pred_ids: Sequence[str],
    gold_ids: Sequence[str],
    ks: Sequence[int] = (5, 10),
) -> Dict[str, float]:
    """Public helper for scripts that build custom per-query JSON payloads."""
    return _metrics_for_query(pred_ids, gold_ids, ks)


def _metrics_for_query(pred_ids: Sequence[str], gold_ids: Sequence[str], ks: Sequence[int]) -> Dict[str, float]:
    metrics: Dict[str, float] = {}
    for k in ks:
        metrics[f"recall@{k}"] = recall_at_k(pred_ids, gold_ids, k)
        metrics[f"precision@{k}"] = precision_at_k(pred_ids, gold_ids, k)
        metrics[f"hit@{k}"] = float(hit_at_k(pred_ids, gold_ids, k))
    if 10 in ks:
        metrics["mrr@10"] = mrr_at_k(pred_ids, gold_ids, 10)
    else:
        max_k = max(ks) if ks else 10
        metrics[f"mrr@{max_k}"] = mrr_at_k(pred_ids, gold_ids, max_k)
    return metrics


def _mean_metrics(metric_rows: Sequence[Mapping[str, float]]) -> Dict[str, float]:
    if not metric_rows:
        return {}
    keys = list(metric_rows[0].keys())
    return {
        key: sum(float(row.get(key, 0.0)) for row in metric_rows) / len(metric_rows)
        for key in keys
    }


def _csv_value(value: Any) -> Any:
    if isinstance(value, (dict, list, tuple, set)):
        return json.dumps(value, ensure_ascii=False)
    return value
