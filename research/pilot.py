"""Development-only comparison of evidence coverage, independent of generation."""

import argparse
import json
import os
import platform
import re
import statistics
import subprocess
import time
from collections import Counter
from importlib.metadata import version

from .corpus import write_rows
from .index import Encoder, directory
from .release import ROOT, Release, digest
from .reranker import REV
from .resolve import resolve
from .rubric import FIXTURES, load_cases, score, validate_cases
from .search import ARMS, CHANNELS, Search, top

CAPS = (256, 512, 1024)


def trace(case, engine, scores, channel, arm, budget):
    start = time.perf_counter()
    evidence = engine.evidence(
        case["query"], case["prior"], channel, arm, budget, scores=scores
    )
    elapsed = time.perf_counter() - start
    if evidence["tokens"] > budget:
        raise ValueError("Context overflow")
    cites = evidence.pop("citations")
    evidence["paths"] = [c["id"].split(":")[1] for c in cites]
    evidence["context_sha256"] = digest(evidence.pop("context").encode())
    expected = case["disposition"]
    metrics = score(case, engine.release, cites, evidence["status"])
    if metrics["invalid_citations"]:
        raise ValueError("Invalid evidence")
    if expected == "answer":
        # We return evidence, never a generated answer in this diagnostic.
        metrics["right_disposition"] = None
    return {
        **evidence,
        **metrics,
        "stratum": case["stratum"],
        "expected": expected,
        "rank_and_pack_ms": round(1000 * elapsed, 3),
    }


def report(rows):
    arms = {}
    base = {
        r["id"]
        for r in rows
        if r["arm"] == "text" and r["expected"] == "answer" and r["complete_evidence"]
    }
    for key in ARMS:
        sample = [r for r in rows if r["arm"] == key]
        answers = [r for r in sample if r["expected"] == "answer"]
        held = [r for r in sample if r["expected"] != "answer"]
        full = [r["id"] for r in answers if r["complete_evidence"]]
        wins = set(full) - base
        losses = base - set(full)
        arms[key] = {
            "answers": len(answers),
            "complete": len(full),
            "misses": [r["id"] for r in answers if not r["complete_evidence"]],
            "mean_tokens": round(statistics.mean(r["tokens"] for r in answers), 2),
            "right_nonanswer": sum(r["right_disposition"] for r in held),
            "nonanswer": len(held),
            "repeal_with_correct_notice": sum(
                bool(r["complete_evidence"] and r["right_disposition"])
                for r in held
                if r["expected"] == "repeal"
            ),
            "gains": sorted(wins),
            "losses": sorted(losses),
            "insufficient_budget": [
                r["id"] for r in answers if r["status"] == "insufficient_budget"
            ],
            "by_stratum": {
                s: [
                    sum(r["complete_evidence"] for r in answers if r["stratum"] == s),
                    n,
                ]
                for s, n in Counter(r["stratum"] for r in answers).items()
            },
        }
    return arms


def run(panel, run_id, lexical=False, cross=False):
    cases = load_cases(panel)
    r = Release(cases[0]["edition"])
    validate_cases(r, cases)
    out = ROOT / "pilots" / run_id
    out.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    engine = Search(r, dense=not lexical)
    channels = ["bm25"] if lexical else list(CHANNELS)
    if "cross" in channels and not cross:
        channels.remove("cross")
    cross_cost = []
    vectors = [None] * len(cases)
    if not lexical:
        vectors = Encoder().encode([c["query"] for c in cases])
    all_rows = []
    rankings = []
    for i, (case, vector) in enumerate(zip(cases, vectors)):
        scores = engine.scores(case["query"], vector)
        plan = resolve(r, case["query"], case["prior"])
        if "cross" in channels and plan.status == "search":
            t = time.perf_counter()
            pairs = engine.rerank(case["query"], plan, scores)
            cross_cost.append(
                {
                    "id": case["id"],
                    "pairs": pairs,
                    "seconds": round(time.perf_counter() - t, 4),
                }
            )
        rankings.append(
            {
                "id": case["id"],
                "channels": {
                    k: [[engine.keys[n], float(values[n])] for n in top(values)]
                    for k, values in scores.items()
                },
            }
        )
        arms = ARMS[i % len(ARMS) :] + ARMS[: i % len(ARMS)]
        for channel in channels:
            for cap in CAPS:
                all_rows.extend(
                    trace(case, engine, scores, channel, arm, cap) for arm in arms
                )
        print(case["id"], round(time.perf_counter() - started, 1), flush=True)
    results = {}
    for channel in channels:
        for cap in CAPS:
            subset = [
                r for r in all_rows if r["budget"] == cap and r["channel"] == channel
            ]
            if len(subset) != len(ARMS) * len(cases):
                raise ValueError("Incomplete comparison")
            for c in cases:
                group = [row for row in subset if row["id"] == c["id"]]
                if any(
                    row["seeds"] != group[0]["seeds"]
                    or row["ranking"] != group[0]["ranking"]
                    for row in group
                ):
                    raise ValueError("Unmatched candidate pool")
            stats = report(subset)
            results[f"{channel}-{cap}"] = stats
            print(channel, cap, [s["complete"] for s in stats.values()])
    links = [e for group in engine.edges.values() for e in group]
    write_rows(out / "trace.jsonl", all_rows)
    write_rows(out / "rankings.jsonl", rankings)
    write_rows(out / "links.jsonl", links)
    # Portable results omit scores, timings and the full rejected-candidate log.
    fields = [
        "id",
        "budget",
        "channel",
        "arm",
        "status",
        "seeds",
        "paths",
        "tokens",
        "context_sha256",
        "issues_met",
        "issues_required",
        "complete_evidence",
        "right_disposition",
    ]
    compact = [{k: row[k] for k in fields} for row in all_rows]
    write_rows(out / "cases.jsonl", compact)
    info = {
        "code": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], text=True
        ).strip(),
        "worktree_changes": bool(
            subprocess.check_output(["git", "status", "--porcelain", "--", "research"])
        ),
        "panel": panel,
        "edition": r.edition,
        "release": r.release,
        "cases_sha256": digest(
            (FIXTURES / (panel + ".json")).read_text("utf-8").encode()
        ),
        "initial_settings": "286051c",
        "python": platform.python_version(),
        "packages": {
            key: version(key)
            for key in (
                "numpy",
                "torch",
                "transformers",
                "sentence-transformers",
                "rank-bm25",
            )
        },
        "index": None
        if lexical
        else json.loads((directory(engine.info) / "manifest.json").read_text("utf-8")),
        "reranker": {"revision": REV, "times": cross_cost} if cross_cost else None,
        "comparisons": len(all_rows),
        "links": len(links),
        "unresolved": sum(not e["resolved"] for e in links),
        "evidence_results_sha256": digest((out / "cases.jsonl").read_bytes()),
        "seconds": round(time.perf_counter() - started, 3),
        "results": results,
    }
    (out / "report.json").write_bytes(
        (json.dumps(info, ensure_ascii=False, indent=2) + "\n").encode()
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel", choices=("pilot", "legacy"))
    parser.add_argument("run_id")
    parser.add_argument("--lexical", action="store_true")
    parser.add_argument("--cross", action="store_true")
    args = parser.parse_args()
    if not re.fullmatch("[a-zA-Z0-9_-]+", args.run_id):
        parser.error("Invalid run name")
    os.environ.update(
        HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", TOKENIZERS_PARALLELISM="false"
    )
    run(args.panel, args.run_id, args.lexical, args.cross)
