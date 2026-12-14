"""Locate losses on the paired development cases using their frozen support sets."""

import argparse
import json
from collections import Counter
from pathlib import Path

from .controls import expand_units
from .release import Release
from .router import gold
from .rubric import load_cases, validate_cases
from .search import Search, unit_of
from .sources import VN
from .transfer_scores import read_run


def lengths(engine, case):
    """Diagnostic packing bounds. Both use the one listed set per issue."""
    if any(len(issue["any_of"]) != 1 for issue in case["issues"]):
        raise ValueError("Expected a single tested support set")
    paths = gold(case, engine.release)
    # The shared lead of an article accompanies each of its numbered clauses.
    units = list(dict.fromkeys(unit_of(p) for p in paths if unit_of(p) in engine.docs))
    full = expand_units(engine.docs, units)
    if not set(paths) <= set(full) or unit_of(case["source"]) not in units:
        raise ValueError("Check grouping for " + case["id"])
    return {
        "required": units,
        "minimal_tokens": engine.count(engine.serialize(paths)),
        "clause_tokens": engine.count(engine.serialize(full)),
    }


def outcomes(row, case, bounds, direct):
    needed = set(bounds["required"])
    supplied = set(row["units"]["links"])
    seed = unit_of(case["source"])
    if needed <= supplied:
        return "complete"
    if row["seed"] != seed:
        return "other_first"
    if not supplied:
        return "first_too_long"
    if bounds["clause_tokens"] > row["cap"]:
        return "support_too_long"
    if needed - {seed} - direct:
        return "outside_graph"
    if needed - {seed} - set(row["links"]):
        return "promotion_limit"
    return "displaced"


def audit(engine, rows):
    cases = {case["id"]: case for case in load_cases("dependencies")}
    validate_cases(engine.release, cases.values())
    sizes = {qid: lengths(engine, case) for qid, case in cases.items()}
    result = {"cases": sizes, "counts": {}}
    for row in rows:
        case = cases[row["id"]]
        if case["stratum"] != "dependency" or row["method"] not in (
            "cross",
            "weighted",
        ):
            continue
        key = f"{row['mode']}-{row['method']}-{row['cap']}"
        direct = {
            edge["target"]
            for p in engine.docs[unit_of(case["source"])]
            for edge in engine.edges.get(p, [])
            if edge["resolved"]
        }
        status = outcomes(row, case, sizes[row["id"]], direct)
        result["counts"].setdefault(key, Counter())[status] += 1
        if row["cap"] == 512:
            sizes[row["id"]][key] = status
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    opts = parser.parse_args()
    meta, _, rows = read_run(opts.folder)
    release = Release(VN)
    if (
        meta["spec"]["panel"] != "dependencies"
        or meta["spec"]["release"] != release.release
    ):
        raise ValueError("Unexpected panel or release")
    diagnosis = audit(Search(release), rows)
    with (opts.folder / "diagnosis.json").open(
        "x", encoding="utf8", newline="\n"
    ) as file:
        print(json.dumps(diagnosis, ensure_ascii=False, indent=2), file=file)
    print(json.dumps(diagnosis["counts"], indent=2))
