"""Exploratory test of reordering existing candidates versus finding new ones."""

import argparse
import json
from collections import Counter
from pathlib import Path

from .consultations import load
from .controls import expand_units
from .release import Release
from .rubric import load_cases, score
from .search import CHANNELS, Search
from .transfer_scores import read_run


def restrict(engine, row, order):
    seed = row["seed"]
    if seed != order[0] or row["mode"] != "natural" or row["cap"] != 512:
        raise ValueError("Unexpected shortlist comparison")
    links = [e["target"] for e in engine.direct([seed])]
    if links != row["links"]:
        raise ValueError("Different direct links")
    kept = [k for k in links if k in order]
    if kept == links:
        return row["units"]["links"]
    paths, trace, _ = engine.pack([seed], kept + order, "text", 512)
    units = [e["unit"] for e in trace if e["kept"]]
    if expand_units(engine.docs, units) != paths or not set(units) <= set(order):
        raise ValueError("Restricted context is outside the pool")
    return units


def summarize(folder):
    meta, ranks, rows = read_run(folder)
    panel = meta["spec"]["panel"]
    engine = Search(Release(meta["spec"]["edition"]))
    if engine.release.release != meta["spec"]["release"]:
        raise ValueError("Changed corpus")
    if panel == "dependencies":
        cases = {c["id"]: c for c in load_cases(panel)}

        def hit(qid, units):
            cites = [
                engine.release.citation(p) for p in expand_units(engine.docs, units)
            ]
            return score(cases[qid], engine.release, cites, "evidence")[
                "complete_evidence"
            ]
    elif panel == "consultations":
        _, labels = load()

        def hit(qid, units):
            return any(k.partition("/")[0] == labels[qid].article for k in units)
    else:
        raise ValueError("Unexpected panel")
    rankings = {x["id"]: x["channels"] for x in ranks}
    out = {}
    for method in CHANNELS:
        chosen = [
            r
            for r in rows
            if (r["mode"], r["method"], r["cap"]) == ("natural", method, 512)
        ]
        if [r["id"] for r in chosen] != list(rankings):
            raise ValueError("Mismatched cases")
        count = Counter()
        deltas = {}
        for row in chosen:
            qid = row["id"]
            order = [k for k, _ in rankings[qid][method]["ranking"]]
            short = restrict(engine, row, order)
            full = row["units"]["links"]
            base = hit(qid, row["units"]["text"])
            before, after = hit(qid, full), hit(qid, short)
            count["n"] += 1
            count["text_hits"] += base
            count["full_hits"] += before
            count["restricted_hits"] += after
            count["promoted_outside_pool"] += bool(set(row["links"]) - set(order))
            count["accepted_outside_pool"] += bool(set(full) - set(order))
            count["changed_context"] += short != full
            count["linked_wins_vs_text"] += before and not base
            count["retained_wins"] += before and after and not base
            count["lost_to_restriction"] += before and not after
            count["gained_by_restriction"] += after and not before
            if short != full:
                deltas[qid] = short
        out[method] = {"counts": count, "changed_units": deltas}
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    options = parser.parse_args()
    results = summarize(options.folder)
    with (options.folder / "shortlist.json").open(
        "x", encoding="utf-8", newline="\n"
    ) as file:
        print(json.dumps(results, ensure_ascii=False, indent=2), file=file)
    for name, record in results.items():
        print(name, dict(record["counts"]))
