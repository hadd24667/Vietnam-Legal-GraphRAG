"""Materialize judgments separately from the adapter input stream."""
import hashlib
import json
import re
import sys
from pathlib import Path

from research import consultations
from research.release import Release, REPO, VN
from research.resolve import ARTICLE, fold
from .runtime import QUESTIONS, baseline, dump

FIXTURES = Path("research/fixtures")


def build():
    questions, labels = consultations.load()
    cases = []
    prompts = {}
    for q in questions:
        label = labels[q.id]
        prompts[q.id] = q.query
        cases.append(dict(id=q.id, panel="external", family=label.article, article=label.article,
                          clause=label.clause, category="numbered" if ARTICLE.search(fold(q.query)) else "implicit"))
    for q in baseline.read_rows(baseline.QUESTIONS):
        article = re.match(r"CHUNK_BLHS_(\d+)_", q["relevant_chunk_ids"][0])[1]
        cases.append(dict(id=q["id"], panel="legacy", family=article, article=article,
                          query=q["query"], category=q["query_type"]))
    for panel in ("dependencies", "pilot"):
        for q in json.loads((FIXTURES / (panel + ".json")).read_text("utf8"))["cases"]:
            if q["prior"]:
                continue
            cases.append(dict(id=q["id"], panel=panel, family=q["family"], query=q["query"],
                              category=q["stratum"], expected=q["disposition"], issues=q["issues"],
                              prohibited=q["prohibited"]))
    for q in baseline.read_rows(QUESTIONS):
        paths = q["paths"]
        cases.append(dict(**q, panel="audit", family=q["id"],
                          expected="answer" if paths else "out_of_scope" if q["id"] == "N15" else "unavailable",
                          issues=[dict(any_of=[[p]]) for p in paths]))
    target, old = Release(VN), Release(REPO)
    gold = {}
    for q in cases:
        if "query" in q:
            prompts[q["id"]] = q["query"]
        q["sha256"] = hashlib.sha256(prompts[q["id"]].encode()).hexdigest()
        for issue in q.get("issues", []):
            for option in issue["any_of"]:
                for path in option:
                    gold[path] = target.citation(path)
                    gold[path]["older"] = old.citation(path)["text"] if path in old.spans else None
    assert len(prompts) == len(cases) == 260
    return dict(version="1.0", external=consultations.SHA, target=target.release,
                older=old.release, cases=cases, gold=gold), prompts


if __name__ == "__main__":
    benchmark, queries = build()
    dump(Path(sys.argv[1]), benchmark)
    if len(sys.argv) > 2:
        dump(Path(sys.argv[2]), queries)  # local use only, includes public consultations
