#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Robust test script for scripts/retrieval/hybrid_retrieve_blhs.py.

Why this version exists:
- hybrid_retrieve_blhs.py does NOT use --top-k internally.
- It uses --bm25-top-n, --dense-top-n, --final-top-k.
- It prints human-readable logs to stdout, not pure JSON.
- It supports --output-json, so this test script asks the retriever to save JSON per query,
  then reads that JSON file for the report.

Usage from project root:
    & $PY scripts/retrieval/test_hybrid_retrieve_chunks.py `
      --retriever scripts/retrieval/hybrid_retrieve_blhs.py `
      --top-k 10

Optional debug:
    & $PY scripts/retrieval/test_hybrid_retrieve_chunks.py `
      --retriever scripts/retrieval/hybrid_retrieve_blhs.py `
      --top-k 10 `
      --show-intermediate
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional


SAMPLE_QUERIES: List[Dict[str, str]] = [
    {
        "id": "Q01",
        "query": "Trộm cắp tài sản bị phạt bao nhiêu năm?",
        "intent": "penalty_lookup",
        "expected_hint": "Điều 173, các khoản hình phạt chính",
    },
    {
        "id": "Q02",
        "query": "Trộm cắp có tổ chức thì bị xử lý thế nào?",
        "intent": "qualified_penalty_lookup",
        "expected_hint": "Điểm a khoản 2 Điều 173, phạt tù 02 đến 07 năm",
    },
    {
        "id": "Q03",
        "query": "Cướp tài sản bị phạt thế nào theo Bộ luật Hình sự?",
        "intent": "penalty_lookup",
        "expected_hint": "Điều 168",
    },
    {
        "id": "Q04",
        "query": "Lừa đảo chiếm đoạt tài sản bị phạt bao nhiêu năm?",
        "intent": "penalty_lookup",
        "expected_hint": "Điều 174",
    },
    {
        "id": "Q05",
        "query": "Tội lạm dụng tín nhiệm chiếm đoạt tài sản khác gì lừa đảo chiếm đoạt tài sản?",
        "intent": "comparison",
        "expected_hint": "Điều 175 và Điều 174",
    },
    {
        "id": "Q06",
        "query": "Tình tiết giảm nhẹ trách nhiệm hình sự gồm những gì?",
        "intent": "sentencing_circumstance_lookup",
        "expected_hint": "Điều 51",
    },
    {
        "id": "Q07",
        "query": "Tình tiết tăng nặng trách nhiệm hình sự gồm những gì?",
        "intent": "sentencing_circumstance_lookup",
        "expected_hint": "Điều 52",
    },
    {
        "id": "Q08",
        "query": "Người dưới 18 tuổi phạm tội có được giảm nhẹ hình phạt không?",
        "intent": "juvenile_rule_lookup",
        "expected_hint": "quy định đối với người dưới 18 tuổi phạm tội",
    },
    {
        "id": "Q09",
        "query": "Án treo được áp dụng khi nào?",
        "intent": "legal_rule_lookup",
        "expected_hint": "Điều 65 hoặc điều kiện hưởng án treo",
    },
    {
        "id": "Q10",
        "query": "Phạm tội nhiều lần có phải tình tiết tăng nặng không?",
        "intent": "circumstance_lookup",
        "expected_hint": "Điều 52 hoặc tình tiết tăng nặng liên quan phạm tội nhiều lần",
    },
]


def read_json_if_exists(path: Path) -> Optional[Any]:
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def run_retriever(
    retriever_path: Path,
    query: str,
    top_k: int,
    bm25_top_n: int,
    dense_top_n: int,
    python_executable: str,
    output_json: Path,
    show_intermediate: bool = False,
    extra_args: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Run hybrid retriever as subprocess and capture stdout/stderr."""

    cmd = [
        python_executable,
        str(retriever_path),
        "--query",
        query,
        "--bm25-top-n",
        str(bm25_top_n),
        "--dense-top-n",
        str(dense_top_n),
        "--final-top-k",
        str(top_k),
        "--output-json",
        str(output_json),
    ]

    if show_intermediate:
        cmd.append("--show-intermediate")

    if extra_args:
        cmd.extend(extra_args)

    completed = subprocess.run(
        cmd,
        text=True,
        encoding="utf-8",
        errors="replace",
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    parsed_json = read_json_if_exists(output_json)

    return {
        "returncode": completed.returncode,
        "stdout": completed.stdout.strip(),
        "stderr": completed.stderr.strip(),
        "parsed_json": parsed_json,
        "output_json": str(output_json),
        "cmd": cmd,
    }


def extract_top_chunks(result: Dict[str, Any], max_items: int = 5) -> List[Dict[str, Any]]:
    """Extract top chunks from retriever JSON file."""
    data = result.get("parsed_json")
    if data is None:
        return []

    if isinstance(data, list):
        rows = data
    elif isinstance(data, dict):
        rows = (
            data.get("results")
            or data.get("chunks")
            or data.get("retrieved_chunks")
            or data.get("fused_results")
            or data.get("final_results")
            or []
        )
    else:
        rows = []

    output = []
    for idx, row in enumerate(rows[:max_items], start=1):
        if not isinstance(row, dict):
            continue
        output.append(
            {
                "rank": row.get("rank") or idx,
                "chunk_id": row.get("chunk_id"),
                "chunk_type": row.get("chunk_type"),
                "article_no": row.get("article_no"),
                "clause_no": row.get("clause_no"),
                "point_no": row.get("point_no"),
                "citation_label": row.get("citation_label"),
                "score": row.get("score") or row.get("rrf_score"),
                "sources": row.get("sources") or row.get("source"),
                "text_preview": row.get("text_preview"),
            }
        )
    return output


def write_markdown_report(records: List[Dict[str, Any]], output_path: Path) -> None:
    lines: List[str] = []
    lines.append("# Hybrid Retrieval Test Report")
    lines.append("")
    lines.append(f"Generated at: `{datetime.now().isoformat(timespec='seconds')}`")
    lines.append("")

    ok_count = sum(1 for rec in records if rec["result"].get("returncode") == 0)
    lines.append(f"Summary: **{ok_count}/{len(records)}** queries succeeded.")
    lines.append("")

    for rec in records:
        q = rec["sample"]
        result = rec["result"]
        lines.append(f"## {q['id']} - {q['intent']}")
        lines.append("")
        lines.append(f"**Query:** {q['query']}")
        lines.append("")
        lines.append(f"**Expected hint:** {q['expected_hint']}")
        lines.append("")
        lines.append(f"**Return code:** `{result['returncode']}`")
        lines.append("")
        lines.append(f"**Output JSON:** `{result.get('output_json', '')}`")
        lines.append("")
        lines.append("**Command:**")
        lines.append("```text")
        lines.append(" ".join(str(x) for x in result["cmd"]))
        lines.append("```")
        lines.append("")

        top_chunks = rec.get("top_chunks", [])
        if top_chunks:
            lines.append("| Rank | Chunk ID | Type | Citation | Score | Sources |")
            lines.append("|---:|---|---|---|---:|---|")
            for item in top_chunks:
                lines.append(
                    f"| {item.get('rank') or ''} "
                    f"| `{item.get('chunk_id') or ''}` "
                    f"| {item.get('chunk_type') or ''} "
                    f"| {item.get('citation_label') or ''} "
                    f"| {item.get('score') or ''} "
                    f"| {item.get('sources') or ''} |"
                )
            lines.append("")
            lines.append("Top previews:")
            lines.append("")
            for item in top_chunks:
                preview = (item.get("text_preview") or "").replace("\n", " ")[:500]
                lines.append(f"- `{item.get('chunk_id')}`: {preview}")
        else:
            lines.append("No parsed JSON top chunks found. Raw stdout/stderr is shown below.")
            lines.append("")
            if result["stdout"]:
                lines.append("**stdout:**")
                lines.append("```text")
                lines.append(result["stdout"][:5000])
                lines.append("```")
            if result["stderr"]:
                lines.append("**stderr:**")
                lines.append("```text")
                lines.append(result["stderr"][:5000])
                lines.append("```")

        lines.append("")
        lines.append("---")
        lines.append("")

    output_path.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Test hybrid_retrieve_blhs.py with 10 sample queries.")
    parser.add_argument(
        "--retriever",
        type=Path,
        default=Path("scripts/retrieval/hybrid_retrieve_blhs.py"),
        help="Path to hybrid_retrieve_blhs.py",
    )
    parser.add_argument("--top-k", type=int, default=10, help="Final top-k chunks to retrieve per query")
    parser.add_argument("--bm25-top-n", type=int, default=20, help="BM25 first-stage top-n")
    parser.add_argument("--dense-top-n", type=int, default=20, help="Dense FAISS first-stage top-n")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("data/eval/hybrid_retrieval"),
        help="Directory to save test outputs",
    )
    parser.add_argument(
        "--python",
        default=sys.executable,
        help="Python executable used to run the retriever",
    )
    parser.add_argument(
        "--show-intermediate",
        action="store_true",
        help="Pass --show-intermediate to the retriever.",
    )
    parser.add_argument(
        "--extra-arg",
        action="append",
        default=[],
        help="Extra argument passed to retriever. Can be used multiple times, e.g. --extra-arg --device --extra-arg cpu",
    )
    args = parser.parse_args()

    if not args.retriever.exists():
        raise FileNotFoundError(f"Retriever file not found: {args.retriever}")

    args.output_dir.mkdir(parents=True, exist_ok=True)
    per_query_dir = args.output_dir / "per_query_json"
    per_query_dir.mkdir(parents=True, exist_ok=True)

    jsonl_path = args.output_dir / "hybrid_retrieval_test_results.jsonl"
    md_path = args.output_dir / "hybrid_retrieval_test_report.md"

    records: List[Dict[str, Any]] = []

    with jsonl_path.open("w", encoding="utf-8") as f:
        for i, sample in enumerate(SAMPLE_QUERIES, start=1):
            print(f"[{i}/{len(SAMPLE_QUERIES)}] Testing {sample['id']}: {sample['query']}")

            output_json = per_query_dir / f"{sample['id']}.json"
            if output_json.exists():
                output_json.unlink()

            result = run_retriever(
                retriever_path=args.retriever,
                query=sample["query"],
                top_k=args.top_k,
                bm25_top_n=args.bm25_top_n,
                dense_top_n=args.dense_top_n,
                python_executable=args.python,
                output_json=output_json,
                show_intermediate=args.show_intermediate,
                extra_args=args.extra_arg,
            )

            record = {
                "sample": sample,
                "result": result,
                "top_chunks": extract_top_chunks(result),
            }
            records.append(record)
            f.write(json.dumps(record, ensure_ascii=False) + "\n")

            if result["returncode"] != 0:
                print(f"  ERROR: return code {result['returncode']}")
                if result["stderr"]:
                    print("  stderr:")
                    print("  " + result["stderr"][:1200].replace("\n", "\n  "))
                if result["stdout"]:
                    print("  stdout:")
                    print("  " + result["stdout"][:1200].replace("\n", "\n  "))
            else:
                print("  OK")
                top_chunks = record["top_chunks"]
                if top_chunks:
                    first = top_chunks[0]
                    print(f"  Top1: {first.get('chunk_id')} | {first.get('citation_label')}")
                else:
                    print("  Note: retriever ran, but result JSON shape was unknown.")

    write_markdown_report(records, md_path)

    print("\nDone.")
    print(f"JSONL results : {jsonl_path}")
    print(f"Markdown report: {md_path}")
    print(f"Per-query JSON : {per_query_dir}")


if __name__ == "__main__":
    main()
