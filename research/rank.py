"""Record local first-stage rankings once, for reuse by every paired arm."""

import argparse
import json
import os
import platform
import re
import time
from importlib.metadata import version
from pathlib import Path

from .baseline import capture
from .consultations import SHA, Question, load
from .index import Encoder, directory
from .release import Release
from .reranker import REV, Reranker
from .resolve import Plan, resolve
from .rubric import FIXTURES, load_cases, validate_cases
from .search import CHANNELS, Search
from .sources import REPO, ROOT, digest


def input_rows(panel, fetch=False):
    if panel == "consultations":
        return REPO, SHA, load(fetch)[0]
    cases = load_cases(panel)
    doc = Release(cases[0]["edition"])
    validate_cases(doc, cases)
    if any(c["prior"] or c["disposition"] != "answer" for c in cases):
        raise ValueError("Expected standalone research questions")
    return (
        doc.edition,
        digest((FIXTURES / f"{panel}.json").read_text("utf-8").encode()),
        [Question(c["id"], c["query"]) for c in cases],
    )


def plan_for(panel, release, q):
    if panel == "consultations":
        return Plan("search", "raw_retrieval")
    return resolve(release, q.query)


def timed_rank(engine, plan, q):
    t0 = time.perf_counter()
    scores = engine.scores(q.query)
    t1 = time.perf_counter()
    pairs = engine.rerank(q.query, plan, scores)
    t2 = time.perf_counter()
    channels = {}
    for name in CHANNELS:
        seeds, _, trace = engine.rank(plan, scores, name)
        channels[name] = {
            "seeds": seeds,
            "ranking": [[e["unit"], e["score"]] for e in trace],
        }
    if {k for k, v in channels["rrf"]["ranking"]} != {
        k for k, v in channels["cross"]["ranking"]
    }:
        raise ValueError("Reranker changed the global candidate pool")
    return {
        "id": q.id,
        "reason": plan.reason,
        "pairs": pairs,
        "search_ms": round(1000 * (t1 - t0), 3),
        "rerank_ms": round(1000 * (t2 - t1), 3),
        "channels": channels,
    }


def job(panel, run_id, fetch=False):
    edition, source, questions = input_rows(panel, fetch)
    out = ROOT / "rankings" / run_id
    out.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()
    engine = Search(Release(edition), dense=True)
    meta = {
        "panel": panel,
        "source_sha256": source,
        "edition": edition,
        "release": engine.release.release,
        "query_count": len(questions),
        "rankers": list(CHANNELS),
        "encoder": engine.info["revision"],
        "cross": REV,
        "threads": 4,
        "device": "cpu",
        "python": platform.python_version(),
        "packages": {
            n: version(n)
            for n in (
                "torch",
                "sentence-transformers",
                "transformers",
                "tokenizers",
                "numpy",
                "rank-bm25",
            )
        },
        "vectors": json.loads(
            (directory(engine.info) / "manifest.json").read_text("utf-8")
        )["sha256"],
        "sources": {
            name: digest((Path("research") / name).read_text("utf-8").encode())
            for name in (
                "rank.py",
                "consultations.py",
                "index.py",
                "search.py",
                "reranker.py",
                "resolve.py",
            )
        },
    }
    record = out / "input.json"
    if record.exists():
        previous = json.loads(record.read_text("utf-8"))
        if previous["spec"] != meta:
            raise ValueError("Changed input or code. Choose a fresh ID.")
    else:
        with record.open("x", encoding="utf-8", newline="\n") as f:
            json.dump(
                {"code": capture("git", "rev-parse", "HEAD"), "spec": meta}, f, indent=2
            )
            f.write("\n")
    engine.encoder = Encoder()
    engine.reranker = Reranker(threads=4)
    cold = time.perf_counter() - started
    print("ready", len(questions), round(cold, 2), flush=True)
    written = 0
    for i, q in enumerate(questions, 1):
        file = out / f"{q.id}.json"
        if file.exists():
            if json.loads(file.read_text("utf-8"))["id"] != q.id:
                raise ValueError("Wrong checkpoint")
            continue
        stage = file.with_suffix(".partial")
        row = timed_rank(engine, plan_for(panel, engine.release, q), q)
        stage.write_bytes((json.dumps(row, ensure_ascii=False) + "\n").encode())
        stage.replace(file)
        written += 1
        if i == 1 or i % 5 == 0 or i == len(questions):
            print(
                i,
                "of",
                len(questions),
                round(time.perf_counter() - started, 1),
                flush=True,
            )
    with (out / "sessions.jsonl").open("a", encoding="utf-8", newline="\n") as f:
        print(
            json.dumps(
                {
                    "completed": written,
                    "init_s": round(cold, 4),
                    "total_s": round(time.perf_counter() - started, 4),
                }
            ),
            file=f,
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel", choices=["consultations", "dependencies"])
    parser.add_argument("run_id")
    parser.add_argument("--fetch", action="store_true")
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9_-]+", args.run_id):
        parser.error("Use an alphanumeric run name")
    os.environ.update(
        HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", TOKENIZERS_PARALLELISM="false"
    )
    job(args.panel, args.run_id, args.fetch)
