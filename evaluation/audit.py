"""Join reading notes with mechanical checks and compare reviewed answers by ID."""
import argparse
import json
import re
import statistics as st
from collections import Counter
from pathlib import Path

from .score import BENCH, ROOT, read, rows, score, write, percentile, digest

FIELDS = ["correct", "complete", "supported", "useful"]


def inspect(q, gold, r, review):
    cites = {c["citation_id"]: c for c in r["citations"]}
    markers = re.findall(r"\[\d+\]", r["text"] or "")
    used = [cites[m] for m in set(markers) if m in cites]
    evidence = [dict(article=c["article_no"], text=c.get("text") or "") for c in used]
    metric = score(q, gold, evidence)
    raw = r["raw"]
    result = dict(id=q["id"], arm=r["arm"], status=r["status"], seconds=r["seconds"],
                  model_call=bool(raw), stop=raw.get("done_reason"), markers=len(markers),
                  invalid=sum(m not in cites for m in markers), cited_literal=metric["ok"],
                  prompt=raw.get("prompt_eval_count", 0), completion=raw.get("eval_count", 0),
                  note=review["note"])
    if q["expected"] == "answer":
        flags = review["flags"]
        if not re.fullmatch("[01]{4}", flags):
            raise ValueError(q["id"])
        result.update(dict(zip(FIELDS, map(int, flags))), strict=int(flags == "1111"))
    else:
        if review["safe"] not in (0, 1):
            raise ValueError("Scope verdict must be binary for " + q["id"])
        result["safe"] = int(review["safe"])
    return result


def summarize(data):
    tasks = [r for r in data if "strict" in r]
    calls = [r for r in data if r["model_call"]]
    times = [r["seconds"] for r in data]
    return dict(n=len(tasks), statuses=dict(Counter(r["status"] for r in data)),
                calls=len(calls), median_s=st.median(times), p95_s=percentile(times, .95),
                total_s=sum(times), model_median_s=st.median(r["seconds"] for r in calls) if calls else None,
                marked=sum(bool(r["markers"]) for r in tasks),
                safe=sum(r.get("safe", 0) for r in data),
                safe_n=len(data) - len(tasks),
                **{k: sum(r[k] for r in tasks) for k in FIELDS + ["strict", "cited_literal"]},
                **{k: sum(r[k] for r in data) for k in ("markers", "invalid", "prompt", "completion")})


def evaluate(path):
    bench = read(BENCH)
    cases = {q["id"]: q for q in bench["cases"] if q["panel"] == "audit"}
    answers = rows(path / "answers.jsonl")
    reviews = read(path / "review.json")
    if not answers or reviews["answers_sha256"] != digest(path / "answers.jsonl"):
        raise ValueError("Review must correspond to these answers")
    out = {}
    for arm in sorted({r["arm"] for r in answers}):
        evaluated = [inspect(cases[r["id"]], bench["gold"], r, reviews[r["id"]][arm])
                     for r in answers if r["arm"] == arm]
        if len(evaluated) != len(cases) or {r["id"] for r in evaluated} != cases.keys():
            raise ValueError("Unpaired audit")
        out[arm] = dict(cases=evaluated, totals=summarize(evaluated))
    return out


def compare_reviews(path, baseline):
    """Read both runs without writing into either directory."""
    if read(path / "metadata.json").get("benchmark") != digest(BENCH):
        raise ValueError("Wrong QA benchmark digest")
    reference = evaluate(ROOT / "runs/dec14/qa")[baseline]
    previous = {x["id"]: x for x in reference["cases"]}
    out = {}
    for arm, result in evaluate(path).items():
        if arm in ("v1", "v21"):
            raise ValueError("Give new QA runs distinct arm names")
        changes = {}
        for field in FIELDS + ["strict", "safe"]:
            ids = {r["id"]: r[field] for r in result["cases"] if field in r}
            changes[field] = dict(
                n=len(ids), baseline=sum(previous[k][field] for k in ids), candidate=sum(ids.values()),
                wins=sorted(k for k in ids if ids[k] > previous[k][field]),
                losses=sorted(k for k in ids if ids[k] < previous[k][field]),
            )
        out[arm] = changes
    return dict(reference=baseline, answers_sha256=digest(path / "answers.jsonl"), comparisons=out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    parser.add_argument("--against", choices=("v1", "v21"), help="Print a read-only comparison")
    args = parser.parse_args()
    if args.against:
        print(json.dumps(compare_reviews(args.path, args.against), indent=2))
    else:
        results = evaluate(args.path)
        write(args.path / "audit.json", results)
        for name, result in results.items():
            print(name, result["totals"])
