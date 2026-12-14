"""Replay search and adjacency controls on the same saved candidates."""

import argparse
import json
import math
import os
import re
from pathlib import Path

from .baseline import capture, read_rows
from .controls import POLICIES, Controls, expand_units
from .index import directory
from .rank import input_rows
from .release import Release
from .rubric import load_cases
from .search import CHANNELS, Search, unit_of
from .sources import ROOT, digest


def check_ranks(row, qid, docs):
    if row["id"] != qid or set(row["channels"]) != set(CHANNELS):
        raise ValueError("Mismatched saved ranking")
    for channel in row["channels"].values():
        order = [key for key, _ in channel["ranking"]]
        if (
            not order
            or len(order) > 20
            or len(set(order)) != len(order)
            or not set(order) <= docs.keys()
        ):
            raise ValueError("Invalid candidates")
        if not all(math.isfinite(score) for _, score in channel["ranking"]):
            raise ValueError("Non-finite ranking score")
        if channel["seeds"] != order[:1]:
            raise ValueError("A forced anchor would invalidate this comparison")
    rr, cross = [
        {key for key, _ in row["channels"][c]["ranking"]} for c in ["rrf", "cross"]
    ]
    if rr != cross:
        raise ValueError("RRF and cross-encoder pools differ")


def compare_one(ctl, q, rankings, case=None):
    """Run the natural retrieval arms before adding a separate perfect-start diagnostic."""
    engine = ctl.engine
    check_ranks(rankings, q.id, engine.docs)
    budgets = (256, 512, 1024) if case else (512,)
    extra_cache = {}
    for mode in ("natural", "given_source") if case else ("natural",):
        for method, info in rankings["channels"].items():
            order = [k for k, _ in info["ranking"]]
            seed = order[0] if mode == "natural" else unit_of(case["source"])
            if seed not in extra_cache:
                extra_cache[seed] = ctl.promotions(q.query, seed)
            extra, second = extra_cache[seed]
            for cap in budgets:
                units, costs, traces = {}, {}, {}
                for policy in POLICIES:
                    kept, paths, used, events = ctl.packed(
                        seed, order, extra[policy], cap
                    )
                    if used > cap or expand_units(engine.docs, kept) != paths:
                        raise ValueError("Failed context validation")
                    if policy == "scan":
                        if kept != units["links"] or used != costs["links"]:
                            raise ValueError("On-demand and stored references diverged")
                        continue
                    units[policy] = kept
                    costs[policy] = used
                    traces[policy] = events
                row = {
                    "id": q.id,
                    "mode": mode,
                    "method": method,
                    "cap": cap,
                    "seed": seed,
                    "links": extra["links"],
                    "feedback": extra["feedback"],
                    "unrelated": extra["unrelated"],
                    "units": units,
                    "tokens": costs,
                }
                yield row, {"packing": traces, "second_query_ranking": second}


def check_input(folder, panel, sha, release, questions):
    meta = json.loads((folder / "input.json").read_text("utf-8"))
    spec = meta["spec"]
    if (spec["panel"], spec["source_sha256"], spec["release"], spec["query_count"]) != (
        panel,
        sha,
        release,
        len(questions),
    ):
        raise ValueError("Wrong source, edition or question count")
    for filename, expected in spec["sources"].items():
        if (
            digest((Path("research") / filename).read_text("utf-8").encode())
            != expected
        ):
            raise ValueError("Input code changed since ranking: " + filename)
    return meta


def run(panel, source, run_id):
    folder = ROOT / "rankings" / source
    edition, sha, queries = input_rows(panel)
    r = Release(edition)
    meta = check_input(folder, panel, sha, r.release, queries)
    cases = {c["id"]: c for c in load_cases(panel)} if panel == "dependencies" else {}
    engine = Search(r)
    vectors = json.loads((directory(engine.info) / "manifest.json").read_text("utf-8"))
    if meta["spec"]["vectors"] != vectors["sha256"]:
        raise ValueError("Unexpected embedding matrix")
    for q in queries:
        if not (folder / (q.id + ".json")).is_file():
            raise ValueError("Incomplete ranking job")
    ctl = Controls(engine)
    out = ROOT / "comparisons" / run_id
    out.mkdir(parents=True, exist_ok=False)
    n = 0
    with (
        (out / "ranks.jsonl").open("xb") as ranks,
        (out / "selections.jsonl").open("xb") as results,
        (out / "events.jsonl").open("xb") as traces,
    ):
        for i, q in enumerate(queries, 1):
            raw = (folder / (q.id + ".json")).read_bytes()
            ranks.write(raw)
            for row, trace in compare_one(ctl, q, json.loads(raw), cases.get(q.id)):
                results.write(
                    (
                        json.dumps(row, ensure_ascii=False, separators=(",", ":"))
                        + "\n"
                    ).encode()
                )
                traces.write(
                    (json.dumps({**row, **trace}, ensure_ascii=False) + "\n").encode()
                )
                n += 1
            if i % 10 == 0 or i == len(queries):
                print(i, "of", len(queries), flush=True)
    meta["replay"] = {
        "code": capture("git", "rev-parse", "HEAD"),
        "matched_contexts": n,
        "scan_equal": True,
        "sessions": read_rows(folder / "sessions.jsonl"),
        "files": {
            name: digest((out / name).read_bytes())
            for name in ("selections.jsonl", "ranks.jsonl")
        },
    }
    (out / "manifest.json").write_bytes((json.dumps(meta, indent=2) + "\n").encode())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel", choices=["consultations", "dependencies"])
    parser.add_argument("ranking")
    parser.add_argument("run_id")
    args = parser.parse_args()
    if not all(re.fullmatch(r"[a-zA-Z0-9_-]+", s) for s in (args.run_id, args.ranking)):
        parser.error("Invalid run identifier")
    os.environ.update(
        HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", TOKENIZERS_PARALLELISM="false"
    )
    run(args.panel, args.ranking, args.run_id)
