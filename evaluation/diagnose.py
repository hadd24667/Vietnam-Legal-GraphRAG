"""Post hoc checks for corpus availability, graph mechanisms and failure attribution."""
import sys
from collections import Counter, defaultdict
from pathlib import Path
from .score import BENCH, article, issue_hits, matched, needs, read, rows, write


def locator_checks(bench, scored, catalog, chunks):
    """Sensitivity to metadata-only hits, order and non-equivalent evidence budgets."""
    checks = defaultdict(dict)
    for q in bench["cases"]:
        if q["panel"] != "external":
            continue
        for arm in ("v1", "v21", "native_text", "seeds", "weighted_512", "repo_512"):
            row = scored[q["id"]][arm]
            bodies, clauses = [], []
            for item in row["items"]:
                x = catalog[item]
                if x["article"] != q["article"]:
                    continue
                if "path" in x:
                    clause = (x["path"].split("#")[0].split("/") + [None])[1]
                    body = not x["path"].endswith("#heading")
                else:
                    clause = chunks[item]["clause_no"]
                    body = x["kind"] != "article"
                if body:
                    bodies.append(item)
                if q["clause"] and q["clause"] == clause:
                    clauses.append(item)
            checks[arm][q["id"]] = dict(first=int(row["article_rank"] == 1), body=int(bool(bodies)),
                                         clause=int(bool(clauses)) if q["clause"] else None)
    return {arm: {field: [k for k, x in records.items() if x[field]]
                  for field in ("first", "body", "clause")} for arm, records in checks.items()}


def classify(q, gold, chunks, scores):
    available = [x for a in set(map(article, needs(q))) for x in chunks[a]]
    found = matched(q, gold, available)
    result = dict(available=all(issue_hits(q, found)), absent=sorted(needs(q) - found))
    for name in ["v1", "v21"]:
        row = scores[name]
        result[name] = "covered" if row["ok"] else (
            "corpus" if name == "v1" and not result["available"] else
            row["status"] if not row["items"] else
            "within article" if row["articles"] else "missing article")
    for cap in [512, 1024]:
        left, right = scores[f"weighted_{cap}"], scores[f"links_{cap}"]
        added = [x["unit"] for x in right["insertions"] if x["kept"]]
        new_paths = set(right["recovered"]) - set(left["recovered"])
        rank = scores["weighted_512"]["rank"]
        result[str(cap)] = dict(added=added, changed=left["items"] != right["items"],
                                new_gold=sorted(new_paths),
                                rank20={unit: rank.index(unit) + 1 if unit in rank else None for unit in added},
                                delta=right["ok"] - left["ok"])
    return result


def main(path):
    data = read(BENCH)
    chunks = defaultdict(list)
    original = rows(Path("data/processed/chunks/blhs_chunks_all.jsonl"))
    for x in original:
        chunks[x["article_no"]].append(dict(article=x["article_no"], text=x["text"]))
    scored = defaultdict(dict)
    for row in rows(path / "scores/cases.jsonl"):
        scored[row["id"]][row["arm"]] = row
    catalog = read(path / "ir/catalog.json")
    locators = locator_checks(data, scored, catalog, {x["chunk_id"]: x for x in original})
    audit = read(path / "qa/audit.json")
    cases, counts = {}, {}
    for q in data["cases"]:
        key = q["id"]
        scores = scored[key]
        if q.get("expected") != "answer":
            continue
        cases[key] = classify(q, data["gold"], chunks, scores)
        for arm in ("v1", "v21"):
            if scores[arm]["ok"] and arm == "v1" and not cases[key]["available"]:
                raise ValueError(key)
    for panel in ["pilot", "dependencies", "audit"]:
        keys = [q["id"] for q in data["cases"] if q["panel"] == panel and q["id"] in cases]
        eligible = [k for k in keys if cases[k]["available"]]
        counts[panel] = dict(eligible=eligible, n=len(keys))
        for arm in ["v1", "v21"]:
            counts[panel][arm] = dict(recoverable_hits=sum(scored[k][arm]["ok"] for k in eligible),
                                      errors=dict(Counter(cases[k][arm] for k in keys)))
    qa = {}
    for arm in ["v1", "v21"]:
        qa[arm] = dict(Counter(f"evidence={scored[r['id']][arm]['ok']} strict={r['strict']}"
                               for r in audit[arm]["cases"] if "strict" in r))
    extra = {}
    for panel in ["external", "legacy", "dependencies", "pilot", "audit"]:
        ids = [q["id"] for q in data["cases"] if q["panel"] == panel]
        extra[panel] = dict(n=len(ids), statuses=dict(Counter(scored[k]["v21"]["status"] for k in ids)),
                            native_changed=[k for k in ids if scored[k]["v21"]["items"] != scored[k]["native_text"]["items"]],
                            seed_changes=sum(scored[k]["v1"]["items"] != scored[k]["seeds"]["items"] for k in ids),
                            fixed_changes={str(cap): sum(scored[k][f"weighted_{cap}"]["items"] !=
                                                       scored[k][f"links_{cap}"]["items"] for k in ids) for cap in [512, 1024]})
    write(path / "scores/diagnosis.json", dict(cases=cases, counts=counts, qa=qa, panels=extra, locators=locators,
                                               longest=max(len(x["text"]) for k,x in catalog.items() if k.startswith("CHUNK_"))))
    print(counts, qa, extra)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
