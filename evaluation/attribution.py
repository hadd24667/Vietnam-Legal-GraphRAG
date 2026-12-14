"""Reproduce the post-run breakdown in section 7 using archived case IDs only."""
import json
from collections import defaultdict

from .score import BENCH, ROOT, read, rows


def breakdown(run):
    by_id = defaultdict(dict)
    for row in rows(run / "scores/cases.jsonl"):
        by_id[row["id"]][row["arm"]] = row
    availability = read(run / "scores/diagnosis.json")["cases"]
    catalog = read(run / "ir/catalog.json")
    gains = defaultdict(lambda: defaultdict(list))
    transitions = defaultdict(list)
    for q in read(BENCH)["cases"]:
        key, panel = q["id"], q["panel"]
        arms = by_id[key]
        v1, atlas = arms["v1"], arms["v21"]
        if panel == "external":
            if v1["ok"] and not atlas["ok"]:
                transitions["loss " + atlas["status"]].append(key)
            if atlas["ok"] and not v1["ok"]:
                if arms["seeds"]["ok"]:
                    bucket = "gain in first four"
                elif any(catalog[x]["article"] == q["article"] for x in v1["seeds"][4:]):
                    bucket = "gain in fifth seed"
                else:
                    bucket = "gain outside five seeds"
                transitions[bucket].append(key)
            if arms["seeds"]["article_rank"] == 1 and not v1["ok"]:
                transitions["first-ranked article dropped"].append(key)
        if key in availability and atlas["ok"] and not v1["ok"]:
            if availability[key]["available"]:
                reason = "available in V1 chunks"
            elif v1["same"]:
                reason = "same source text missing from chunks"
            else:
                reason = "different or missing source text"
            gains[panel][reason].append(key)
    return {"external": transitions, "full evidence gains": gains}


if __name__ == "__main__":
    print(json.dumps(breakdown(ROOT / "runs/dec14"), indent=2))
