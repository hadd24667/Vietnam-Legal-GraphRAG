"""Publish portable evidence from a completed, isolated baseline run."""

import argparse
import hashlib
import json
import math
import re
import statistics
import subprocess
from pathlib import Path

from .baseline import BASE, QUESTIONS, RUNS, dump, read_rows, summarize


def sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def inputs():
    # Git blob IDs pin bytes before any platform-specific checkout conversions.
    areas = [
        "backend",
        "scripts",
        "data/indexes",
        "data/kg",
        "data/processed/chunks",
        "data/processed/blhs_full_text.txt",
        QUESTIONS.as_posix(),
        "ontology.yaml",
    ]
    return {
        path: subprocess.check_output(
            ["git", "rev-parse", f"{BASE}:{path}"], text=True
        ).strip()
        for path in areas
    }


def differences(rows):
    gains, losses = [], []
    for row in rows:
        before, after = [
            bool(set(row["gold"]) & set(row["rankings"][k])) for k in ("rrf4", "graph4")
        ]
        if before != after:
            (gains if after else losses).append(row["id"])
    return {"gains": gains, "losses": losses}


def latency(values):
    return {
        "n": len(values),
        "median": round(statistics.median(values), 4),
        "p95_nearest_rank": sorted(values)[math.ceil(0.95 * len(values)) - 1],
    }


def answer_record(r, expected):
    answer = r.get("answer") or ""
    markers = sorted({int(n) for n in re.findall(r"\[(\d+)\]", answer)})
    return {
        "id": r["id"],
        "ok": r["success"],
        "failed_stage": r["failed_stage"],
        "done_reason": r["done_reason"],
        "answer_sha256": sha(answer),
        "length": len(answer),
        "markers": markers,
        "out_of_range": [n for n in markers if not 1 <= n <= len(r["ids"])],
        "matches_context_order": r["ids"] == expected,
        "timing": r["timing"],
        "usage": r["usage"],
    }


def validate(r):
    rows = r["rows"]
    qs = read_rows(QUESTIONS)
    if [(q["id"], q["relevant_chunk_ids"]) for q in qs] != [
        (x["id"], x["gold"]) for x in rows
    ]:
        raise ValueError("Different questions or labels")
    if r["info"]["base"] != BASE or r["summary"] != summarize(rows):
        raise ValueError("Wrong snapshot or corrupted metrics")
    if len(rows) != 30 or len({x["id"] for x in rows}) != 30:
        raise ValueError("Incomplete run")
    for row in rows:
        rankings = row["rankings"]
        if rankings["rrf4"] != rankings["rrf5"][:4]:
            raise ValueError("Control is not the prefix of the actual seed ranking")
        for name, ids in rankings.items():
            depth = 4 if name.endswith("4") else 5
            if len(set(ids)) != len(ids) or not 0 < len(ids) <= depth:
                raise ValueError((name, ids))


def context_hashes(run, rows):
    result = {}
    for row in rows:
        context = json.loads((run / (row["id"] + ".json")).read_text("utf-8"))
        context.pop("source_chunks_jsonl")  # worktree-dependent absolute filename
        if [x["chunk_id"] for x in context["citation_map"]] != row["rankings"][
            "graph4"
        ]:
            raise ValueError("Selected IDs and citation map diverged for " + row["id"])
        result[row["id"]] = sha(json.dumps(context, sort_keys=True, ensure_ascii=False))
    return result


def publish(run, dest, repeat=None):
    data = json.loads((run / "baseline.json").read_text("utf-8"))
    validate(data)
    base = json.loads((run / "import.json").read_text("utf-8"))["database_counts"]
    graph = json.loads((run / "chunk-import.json").read_text("utf-8"))
    metadata = {
        "info": data["info"],
        "git_objects": inputs(),
        "database": base,
        "chunk_metadata": graph,
        "summary": data["summary"],
        "graph_vs_rrf4": differences(data["rows"]),
    }
    metadata["context_sha256"] = context_hashes(run, data["rows"])
    if repeat:
        if repeat.resolve() == run.resolve():
            raise ValueError("Expected an independent run")
        again = json.loads((repeat / "baseline.json").read_text("utf-8"))
        validate(again)
        other = context_hashes(repeat, again["rows"])
        metadata["repeat"] = {
            "matching_rankings": sum(
                a["rankings"] == b["rankings"]
                for a, b in zip(data["rows"], again["rows"])
            ),
            "matching_contexts": sum(
                v == other[k] for k, v in metadata["context_sha256"].items()
            ),
        }
    answers = []
    if (run / "generator.json").exists():
        generated = read_rows(run / "answers.jsonl")
        if [x["id"] for x in generated] != [x["id"] for x in data["rows"]]:
            raise ValueError("Incomplete answer run")
        answers = [
            answer_record(x, y["rankings"]["graph4"])
            for x, y in zip(generated, data["rows"])
        ]
        metadata["local_generator"] = json.loads(
            (run / "generator.json").read_text("utf-8")
        )
        metadata["answers"] = {
            "completed": sum(x["ok"] for x in answers),
            "stop": sum(x["done_reason"] == "stop" for x in answers),
            "missing_marker": [x["id"] for x in answers if not x["markers"]],
            "invalid_marker": [x["id"] for x in answers if x["out_of_range"]],
            "differing_citation_order": [
                x["id"] for x in answers if not x["matches_context_order"]
            ],
            "seconds": {
                key: latency([x["timing"][key] for x in answers if key in x["timing"]])
                for key in sorted(set().union(*(x["timing"] for x in answers)))
            },
        }
    dest.mkdir(exist_ok=False, parents=True)
    dump(dest / "manifest.json", metadata)
    for filename, rows in [("rankings", data["rows"]), ("answer-diagnostics", answers)]:
        if rows:
            with (dest / (filename + ".jsonl")).open(
                "x", encoding="utf-8", newline="\n"
            ) as f:
                for row in rows:
                    print(json.dumps(row, ensure_ascii=False), file=f)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_id")
    parser.add_argument("destination", type=Path)
    parser.add_argument("--compare", help="Second independent retrieval run name")
    args = parser.parse_args()
    if not re.fullmatch("[a-zA-Z0-9_-]+", args.run_id):
        parser.error("Invalid run name")
    if args.compare and not re.fullmatch("[a-zA-Z0-9_-]+", args.compare):
        parser.error("Invalid second run name")
    publish(
        RUNS / args.run_id,
        args.destination,
        RUNS / args.compare if args.compare else None,
    )
