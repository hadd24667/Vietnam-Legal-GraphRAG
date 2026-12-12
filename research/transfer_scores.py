"""Score saved candidates offline. The public locator labels stay local."""

import argparse
import json
import statistics
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from .baseline import BASE, read_rows
from .compare import check_ranks
from .consultations import SHA, load
from .controls import expand_units
from .index import documents
from .legacy_transfer import CHUNKS
from .release import Release
from .rubric import FIXTURES, load_cases, score, validate_cases
from .search import CHANNELS, unit_of
from .sources import REPO, VN, digest

SEED = 20261213
DRAWS = 10000
POLICIES = ("text", "feedback", "links", "unrelated")


def paired(controls, treatment, families):
    """Paired percentage points. Resample families, weight cases within a draw."""
    if (
        not controls
        or len(controls) != len(treatment)
        or len(controls) != len(families)
    ):
        raise ValueError("Missing paired observations")
    groups = sorted(set(families))
    counts = Counter(families)
    deltas = [int(b) - int(a) for a, b in zip(controls, treatment)]
    by_family = Counter()
    for g, d in zip(families, deltas):
        by_family[g] += d
    size = np.array([counts[g] for g in groups])
    change = np.array([by_family[g] for g in groups])
    draws = np.random.default_rng(SEED).integers(len(groups), size=(DRAWS, len(groups)))
    effects = 100 * change[draws].sum(axis=1) / size[draws].sum(axis=1)
    return {
        "families": len(groups),
        "gains": deltas.count(1),
        "losses": deltas.count(-1),
        "delta_pp": round(100 * sum(deltas) / len(deltas), 2),
        "family_interval_pp": np.round(np.percentile(effects, [2.5, 97.5]), 2).tolist(),
    }


def describe(values):
    return {
        "n": len(values),
        "median": round(statistics.median(values), 2),
        "p95": float(np.percentile(values, 95, method="inverted_cdf")),
    }


def product_metrics(folder, labels):
    meta = json.loads((folder / "input.json").read_text("utf-8"))
    if meta["base"] != BASE or meta["source_sha256"] != SHA:
        raise ValueError("Unmatched original pipeline")
    rows = read_rows(folder / "product.jsonl")
    if [r["id"] for r in rows] != list(labels):
        raise ValueError("Unmatched product cases")
    chunks = {c["chunk_id"]: str(c["article_no"]) for c in read_rows(CHUNKS)}
    hits = {}
    for name, source, limit in [
        ("seed1", "initial", 1),
        ("seed4", "initial", 4),
        ("seed5", "initial", 5),
        ("selected1", "final", 1),
        ("selected4", "final", 4),
    ]:
        hits[name] = [
            labels[row["id"]].article in [chunks[k] for k in row[source][:limit]]
            for row in rows
        ]
    return {
        "n": len(rows),
        "hit_counts": {k: sum(values) for k, values in hits.items()},
        "selected_vs_seed4": paired(
            hits["seed4"], hits["selected4"], [g.article for g in labels.values()]
        ),
        "service_ms": describe([row["service_ms"] for row in rows]),
    }


def label_metrics(ranks, labels):
    scores = {}
    for method in CHANNELS:
        positions = []
        for row in ranks:
            target = labels[row["id"]].article
            order = [
                unit.split("/")[0] for unit, _ in row["channels"][method]["ranking"]
            ]
            positions.append(order.index(target) + 1 if target in order else 0)
        scores[method] = {
            "hit1": positions.count(1),
            "hit5": sum(0 < n <= 5 for n in positions),
            "hit20": sum(n > 0 for n in positions),
            "mrr20": round(statistics.mean(1 / n if n else 0 for n in positions), 5),
        }
    return scores


def measure(group, docs, release, labels=None, cases=None):
    external = labels is not None
    families = [
        labels[x["id"]].article if external else cases[x["id"]]["family"] for x in group
    ]
    result = {"n": len(group), "eligible": sum(bool(x["links"]) for x in group)}
    if not external:
        result["source_first"] = sum(
            r["seed"] == unit_of(cases[r["id"]]["source"]) for r in group
        )
    if external:
        result["available_clauses"] = sum(
            t.clause is not None and t.article + "/" + t.clause in docs
            for t in (labels[x["id"]] for x in group)
        )
    responses = {}
    for arm in POLICIES:
        success = []
        correct_clauses = []
        issues_met = issues_required = 0
        for row in group:
            units = row["units"][arm]
            if external:
                target = labels[row["id"]]
                success.append(target.article in {k.split("/")[0] for k in units})
                if target.clause is not None:
                    correct_clauses.append(
                        target.article + "/" + target.clause in units
                    )
            else:
                cites = [release.citation(k) for k in expand_units(docs, units)]
                result_case = score(cases[row["id"]], release, cites, "evidence")
                issues_met += result_case["issues_met"]
                issues_required += result_case["issues_required"]
                success.append(result_case["complete_evidence"])
        responses[arm] = success
        result[arm] = {
            "hits": sum(success),
            "avg_tokens": round(statistics.mean(x["tokens"][arm] for x in group), 2),
            "empty": sum(not x["units"][arm] for x in group),
        }
        if external:
            result[arm]["clause_hits"] = sum(correct_clauses)
            result[arm]["clause_n"] = len(correct_clauses)
        else:
            result[arm].update(issues_met=issues_met, issues_required=issues_required)
            result[arm]["misses"] = [x["id"] for x, ok in zip(group, success) if not ok]
    for control in ("text", "feedback"):
        result["links_vs_" + control] = paired(
            responses[control], responses["links"], families
        )
    return result


def read_run(folder):
    meta = json.loads((folder / "manifest.json").read_text("utf-8"))
    if set(meta["replay"]["files"]) != {"selections.jsonl", "ranks.jsonl"}:
        raise ValueError("Expected complete replay manifest")
    for name, expected in meta["replay"]["files"].items():
        if digest((folder / name).read_text("utf-8").encode()) != expected:
            raise ValueError("Receipt hash mismatch")
    ranks = read_rows(folder / "ranks.jsonl")
    rows = read_rows(folder / "selections.jsonl")
    return meta, ranks, rows


def evaluate(folder, product=None):
    meta, ranks, rows = read_run(folder)
    spec = meta["spec"]
    panel = spec["panel"]
    r = Release(spec["edition"])
    docs = documents(r)
    if spec["release"] != r.release:
        raise ValueError("Wrong corpus")
    labels = cases = None
    out = {
        "release": r.release,
        "panel": panel,
        "bootstrap": {"seed": SEED, "draws": DRAWS},
        "timings_ms": {
            "lookup": describe([x["search_ms"] for x in ranks]),
            "cross": describe([x["rerank_ms"] for x in ranks]),
            "pairs": sum(x["pairs"] for x in ranks),
        },
    }
    if panel == "consultations":
        if spec["source_sha256"] != SHA or r.edition != REPO:
            raise ValueError("Wrong public file")
        _, labels = load()
        expected = list(labels)
        caps = (512,)
        modes = ("natural",)
        out["initial"] = label_metrics(ranks, labels)
        if product:
            out["baseline"] = product_metrics(product, labels)
    elif panel == "dependencies":
        if (
            r.edition != VN
            or digest((FIXTURES / "dependencies.json").read_text("utf-8").encode())
            != spec["source_sha256"]
        ):
            raise ValueError("Wrong fixture panel")
        cases = {c["id"]: c for c in load_cases("dependencies")}
        validate_cases(r, cases.values())
        expected = list(cases)
        caps = (256, 512, 1024)
        modes = ("natural", "given_source")
    else:
        raise ValueError(panel)
    if [row["id"] for row in ranks] != expected or spec["query_count"] != len(expected):
        raise ValueError("Unexpected ranking rows")
    for row in ranks:
        check_ranks(row, row["id"], docs)
    by_id = {row["id"]: row for row in ranks}
    expected_groups = {(m, k, c) for m in modes for k in CHANNELS for c in caps}
    groups = defaultdict(list)
    for row in rows:
        groups[row["mode"], row["method"], row["cap"]].append(row)
        seed = (
            by_id[row["id"]]["channels"][row["method"]]["seeds"][0]
            if row["mode"] == "natural"
            else unit_of(cases[row["id"]]["source"])
        )
        if row["seed"] != seed:
            raise ValueError("Wrong first unit")
        for arm in POLICIES:
            units = row["units"][arm]
            if (
                (units and units[0] != seed)
                or len(units) != len(set(units))
                or not set(units) <= docs.keys()
            ):
                raise ValueError("Invalid evidence selection")
            if not 0 <= row["tokens"][arm] <= row["cap"] or (not units) != (
                row["tokens"][arm] == 0
            ):
                raise ValueError("Invalid evidence cost")
    if (
        set(groups) != expected_groups
        or len(rows) != meta["replay"]["matched_contexts"]
    ):
        raise ValueError("Selection coverage mismatch")
    out["results"] = {}
    for (mode, method, cap), group in sorted(groups.items()):
        if [row["id"] for row in group] != expected:
            raise ValueError("Omitted or reordered case")
        strata = ["all"] if labels else ["all", "dependency", "distractor"]
        for s in strata:
            selected = (
                group
                if s == "all"
                else [x for x in group if cases[x["id"]]["stratum"] == s]
            )
            out["results"][f"{mode}-{method}-{cap}-{s}"] = measure(
                selected, docs, r, labels, cases
            )
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--product", type=Path)
    args = parser.parse_args()
    result = evaluate(args.folder, args.product)
    with (args.folder / "scores.json").open("x", encoding="utf-8", newline="\n") as f:
        print(json.dumps(result, ensure_ascii=False, indent=2), file=f)
    for k, v in result["results"].items():
        if k.startswith("natural") and k.endswith("512-all"):
            print(k, v["n"], {p: v[p]["hits"] for p in POLICIES})
