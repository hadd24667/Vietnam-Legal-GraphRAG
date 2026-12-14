"""Exploratory post-run audit of citation provenance and Atlas rendering on frozen selections."""
import sys
from dataclasses import asdict
from pathlib import Path

from .score import BENCH, read, rows, score, write


def main(run):
    sys.path.insert(0, "backend")
    from v2.answers import answer
    from v2.api import Request
    from v2.evidence import Evidence, Library
    from v2.composition import compose

    bench = read(BENCH)
    cases = {q["id"]: q for q in bench["cases"]}
    atlas = Library(dense=False)  # rendering uses only source, document membership and saved selections
    chunks = {x["chunk_id"]: x for x in rows(Path("data/processed/chunks/blhs_chunks_all.jsonl"))}
    original = rows(run / "qa/answers.jsonl")
    selections = {(x["id"], x["arm"]): x for x in rows(run / "ir/retrieval.jsonl") if x["id"].startswith("N")}
    results = []
    for r in original:
        key = r["id"]
        q = cases[key]
        record = dict(id=key, arm=r["arm"], citations=len(r["citations"]))
        results.append(record)
        if r["arm"] == "v1":
            record["verified"] = sum(c["text"] == chunks[c["chunk_id"]]["text"] for c in r["citations"])
            record["repeated_selection"] = set(c["chunk_id"] for c in r["citations"]) == set(selections[key, "v1"]["items"])
            continue
        record["verified"] = sum(atlas.source.verify(c) for c in r["citations"])
        evidence = Evidence(**r["evidence"])
        actual = [x.split(":")[1] for x in selections[key, "v21"]["items"]]
        record["repeated_selection"] = actual == evidence.paths
        if r["raw"].get("text"):
            try:
                outcome = compose(atlas.source, evidence, r["raw"]["text"], r["raw"]["model"])
                record["composition"] = outcome["status"]
            except ValueError as e:
                record["composition"] = str(e)
        if q["expected"] != "answer":
            continue
        for name in ["v21", "native_text"]:
            selection = selections[key, name]
            if selection["status"] == "search":
                item = Evidence(q["query"], "search", [k.split(":")[1] for k in selection["items"]],
                                seeds=selection["seeds"], promoted=selection.get("promoted", []))
            else:
                if selection["status"] != evidence.status:
                    raise ValueError("Cannot reconstruct non-search notice")
                item = evidence
            reply = answer(atlas, item, Request(query=q["query"], provider="local"))
            payload = [dict(article=c["article_no"], text=c["text"]) for c in reply.citations]
            record[name] = dict(response=asdict(reply), literal=score(q, bench["gold"], payload)["ok"])
    write(run / "qa/replay.json", results)
    for arm in ["v1", "v21"]:
        subset = [x for x in results if x["arm"] == arm]
        print(arm, sum(x["verified"] for x in subset), sum(x["citations"] for x in subset),
              [x["id"] for x in subset if not x["repeated_selection"]])
    for name in ["v21", "native_text"]:
        print(name, [x["id"] for x in results if name in x and x[name]["literal"]])


if __name__ == "__main__":
    main(Path(sys.argv[1]))
