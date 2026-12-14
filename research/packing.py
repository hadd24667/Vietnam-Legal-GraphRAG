"""Explore whole-unit versus point fallback using immutable, previously ranked candidates."""

import argparse
import json
import math
import re
from collections import Counter

from .baseline import capture
from .consultations import load
from .controls import Controls, expand_units
from .rank import input_rows
from .release import Release
from .router import DIR
from .rubric import load_cases, score
from .search import Search, terms, unit_of
from .sources import ROOT, digest
from .transfer_scores import paired, read_run

ARMS = ("text", "feedback", "links", "shortlist", "unrelated")
METHODS = ("weighted", "cross")


class PointFallback:
    def __init__(self, engine):
        self.engine = engine
        self.lexicon = {
            p: set(terms(engine.text[p]))
            for p, s in engine.release.spans.items()
            if s["kind"] == "point"
            and not s.get("repeal_marker")
            and unit_of(p) in engine.docs
            and p in engine.docs[unit_of(p)]
        }
        freq = Counter(t for bag in self.lexicon.values() for t in bag)
        self.idf = {t: math.log(len(self.lexicon) / n) for t, n in freq.items()}

    def prioritize(self, bag, unit):
        def relevance(key):
            shared = bag & self.lexicon[key]
            return math.fsum(self.idf[t] for t in sorted(shared))

        choices = [
            (p, relevance(p)) for p in self.engine.docs[unit] if p in self.lexicon
        ]
        return [p for p, w in sorted(choices, key=lambda pair: -pair[1]) if w > 0]

    def pack(self, query, ranking, cap, use_points):
        chosen, markers, cost = [], [], 0
        bag = set(terms(query)) if use_points else set()

        def try_candidate(candidate):
            proposal = list(dict.fromkeys(chosen + self.engine.source_paths(candidate)))
            total = self.engine.count(self.engine.serialize(proposal))
            return (proposal, total) if total <= cap else None

        for idx, unit in enumerate(dict.fromkeys(ranking)):
            part = unit
            result = try_candidate(unit)
            if result is None and use_points:
                for point in self.prioritize(bag, unit):
                    result = try_candidate(point)
                    if result:
                        part = point
                        break
            if result:
                chosen, cost = result
                markers.append(part)
            elif not idx:
                break
        return markers, chosen, cost


def generate(panel, folder):
    meta, ranks, selections = read_run(folder)
    edition, sha, qs = input_rows(panel)
    engine = Search(Release(edition))
    spec = meta["spec"]
    if (panel, sha, engine.release.release) != (
        spec["panel"],
        spec["source_sha256"],
        spec["release"],
    ):
        raise ValueError("Incompatible inputs")
    if [r["id"] for r in ranks] != [q.id for q in qs]:
        raise ValueError("Inconsistent questions")
    fallback = PointFallback(engine)
    by_key = {
        (r["id"], r["method"]): r
        for r in selections
        if r["mode"] == "natural" and r["cap"] == 512
    }
    scan = Controls(engine)
    short = json.loads((folder / "shortlist.json").read_text("utf8"))
    for q, rank in zip(qs, ranks):
        for method in METHODS:
            base = by_key[q.id, method]
            order = [k for k, _ in rank["channels"][method]["ranking"]]
            seed = order[0]
            refs = engine.direct([seed])
            if (
                seed != base["seed"]
                or scan.scan(seed) != base["links"]
                or [e["target"] for e in refs] != base["links"]
            ):
                raise ValueError("Seed or promotion mismatch")
            for arm in ARMS:
                if arm == "shortlist":
                    extra = [k for k in base["links"] if k in order]
                    expected = short[method]["changed_units"].get(
                        q.id, base["units"]["links"]
                    )
                else:
                    extra = [] if arm == "text" else base[arm]
                    expected = base["units"][arm]
                ordered = [seed] + extra + order
                old, original, tokens = fallback.pack(q.query, ordered, 512, False)
                if old != expected or original != expand_units(engine.docs, old):
                    raise ValueError("Original selection mismatch")
                if arm != "shortlist" and tokens != base["tokens"][arm]:
                    raise ValueError("Original cost mismatch")
                new, changed, cost = fallback.pack(q.query, ordered, 512, True)
                if not cost <= 512 or (new and unit_of(new[0]) != seed):
                    raise ValueError("Invalid fallback")
                if arm in ("links", "shortlist"):
                    missing_source = [
                        e["target"]
                        for e in refs
                        if e["target"] in extra
                        and e["source"] not in changed
                        and new
                        and new[0].count("/") == 2
                    ]
                else:
                    missing_source = []
                yield {
                    "id": q.id,
                    "method": method,
                    "arm": arm,
                    "old": old,
                    "new": new,
                    "tokens": [tokens, cost],
                    "omitted_reference_sources": missing_source,
                }


def evaluate(panel, rows):
    if panel == "consultations":
        _, labels = load()
        families = [v.article for v in labels.values()]

        def hit(qid, markers):
            return labels[qid].article in {k.partition("/")[0] for k in markers}

        def clause(qid, markers):
            label = labels[qid]
            return (
                label.clause is not None
                and label.article + "/" + label.clause in markers
            )
    elif panel == "dependencies":
        from .index import documents

        cases = {c["id"]: c for c in load_cases(panel)}
        r = Release(next(iter(cases.values()))["edition"])
        docs = documents(r)
        families = [c["family"] for c in cases.values()]

        def hit(qid, markers):
            paths = {}
            for k in markers:
                unit = unit_of(k)
                for p in docs[unit]:
                    if unit == k or p.count("/") < 2 or p == k:
                        paths[p] = r.citation(p)
            return score(cases[qid], r, list(paths.values()), "evidence")[
                "complete_evidence"
            ]
    else:
        raise ValueError("Unknown panel")
    out = {}
    for method in METHODS:
        results = {}
        for arm in ARMS:
            group = [r for r in rows if (r["method"], r["arm"]) == (method, arm)]
            ids = [r["id"] for r in group]
            if ids != list(labels if panel == "consultations" else cases):
                raise ValueError("Unexpected panel order")
            before, after = (
                [hit(r["id"], r[key]) for r in group] for key in ("old", "new")
            )
            results[arm] = after
            summary = {
                "n": len(ids),
                "hits": [sum(before), sum(after)],
                "change": paired(before, after, families),
                "avg_tokens": [
                    round(sum(r["tokens"][k] for r in group) / len(ids), 2)
                    for k in (0, 1)
                ],
                "empty": [sum(not r[k] for r in group) for k in ("old", "new")],
                "partial_seed": sum(
                    bool(r["new"]) and r["new"][0].count("/") == 2 for r in group
                ),
                "any_partial": sum(
                    any(k.count("/") == 2 for k in r["new"]) for r in group
                ),
                "omitted_ref": sum(bool(r["omitted_reference_sources"]) for r in group),
                "vs_new_text": paired(results["text"], after, families),
            }
            if panel == "consultations":
                summary["whole_clause"] = [
                    sum(clause(r["id"], r[k]) for r in group) for k in ("old", "new")
                ]
            else:
                summary["won"] = [
                    k for k, t, u in zip(ids, before, after) if u and not t
                ]
                summary["lost"] = [
                    k for k, t, u in zip(ids, before, after) if t and not u
                ]
                summary["dependency_hits"] = sum(
                    ok
                    for k, ok in zip(ids, after)
                    if cases[k]["stratum"] == "dependency"
                )
            out[method + "-" + arm] = summary
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_id")
    args = parser.parse_args()
    if not re.fullmatch(r"[a-zA-Z0-9_-]+", args.run_id):
        parser.error("Invalid run name")
    out = ROOT / "packing" / args.run_id
    out.mkdir(parents=True, exist_ok=False)
    for name in ("dependencies", "consultations"):
        src = DIR / "transfer" / name
        rows = list(generate(name, src))
        raw = "".join(
            json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n"
            for row in rows
        ).encode()
        (out / (name + ".jsonl")).write_bytes(raw)
        report = {
            "code": capture("git", "rev-parse", "HEAD"),
            "parent_sha256": digest((src / "manifest.json").read_text("utf8").encode()),
            "rows_sha256": digest(raw),
            "results": evaluate(name, rows),
        }
        (out / (name + ".json")).write_bytes(
            (json.dumps(report, ensure_ascii=False, indent=2) + "\n").encode()
        )
        for key, value in report["results"].items():
            print(
                name,
                key,
                value["hits"],
                value.get("whole_clause", value.get("won")),
                value.get("lost"),
                flush=True,
            )
