"""Join the independent reading notes with mechanical citation and completeness checks."""
import re
import statistics as st
import sys
from collections import Counter
from pathlib import Path

from .score import BENCH, read, rows, score, write, percentile, digest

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


def main(path):
    bench = read(BENCH)
    cases = {q["id"]: q for q in bench["cases"] if q["panel"] == "audit"}
    answers = rows(path / "answers.jsonl")
    reviews = read(path / "review.json")
    if reviews["answers_sha256"] != digest(path / "answers.jsonl"):
        raise ValueError("Review must correspond to these answers")
    out = {}
    for arm in sorted({r["arm"] for r in answers}):
        evaluated = [inspect(cases[r["id"]], bench["gold"], r, reviews[r["id"]][arm])
                     for r in answers if r["arm"] == arm]
        if len(evaluated) != len(cases) or {r["id"] for r in evaluated} != cases.keys():
            raise ValueError("Unpaired audit")
        out[arm] = dict(cases=evaluated, totals=summarize(evaluated))
        print(arm, out[arm]["totals"])
    write(path / "audit.json", out)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
