"""Standard-library scorer. No imports from the evaluated systems."""
import argparse
import hashlib
import json
import math
import random
import re
import statistics as st
import unicodedata
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).parent
BENCH = ROOT / "bench/v1.json"


def read(path):
    return json.loads(path.read_text("utf8"))


def rows(path):
    with path.open(encoding="utf8") as f:
        return [json.loads(line) for line in f]


def write(path, data):
    with path.open("x", encoding="utf8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2, allow_nan=False)
        f.write("\n")


def digest(path):
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def clean(text):
    text = unicodedata.normalize("NFC", " ".join(text.split()))
    return re.sub(r" +([.,;:!?)])", r"\1", text)


def article(path):
    return path.split("#")[0].split("/")[0]


def needs(q):
    return {p for issue in q["issues"] for choice in issue["any_of"] for p in choice}


def issue_hits(q, found):
    return [any(set(group) <= found for group in issue["any_of"]) for issue in q["issues"]]


def matched(q, gold, evidence):
    by_article = defaultdict(list)
    for item in evidence:
        by_article[item["article"]].append(clean(item["text"]))
    return {p for p in needs(q) if any(clean(gold[p]["text"]) in s for s in by_article[article(p)])}


def score(q, gold, evidence):
    order = list(dict.fromkeys(x["article"] for x in evidence))
    if "article" in q:
        rank = order.index(q["article"]) + 1 if q["article"] in order else 0
        return dict(ok=int(bool(rank)), at4=int(0 < rank <= 4), rr=1 / rank if rank else 0, article_rank=rank)
    if q["expected"] != "answer":
        return dict(ok=None)
    found = matched(q, gold, evidence)
    hits = issue_hits(q, found)
    target = set(map(article, needs(q)))
    same = {p for p in needs(q) if clean(gold[p]["older"] or "") == clean(gold[p]["text"])}
    out = dict(ok=int(all(hits)), fraction=st.mean(hits), recovered=sorted(found),
               same=all(issue_hits(q, same)), articles=int(target <= set(order)))
    if evidence and all("path" in e for e in evidence):
        out["exact"] = int(all(issue_hits(q, {x["path"] for x in evidence})))
    return out


def percentile(values, p):
    return sorted(values)[math.ceil(len(values) * p) - 1]


def compare(cases, left, right, seed, reps):
    groups = defaultdict(list)
    wins, losses = [], []
    for q in cases:
        k = q["id"]
        delta = right[k]["ok"] - left[k]["ok"]
        groups[q["family"]].append(delta)
        if delta:
            (wins if delta > 0 else losses).append(k)
    units = [(sum(ds), len(ds)) for ds in groups.values()]
    rng = random.Random(seed)
    diffs = []
    for _ in range(reps):
        sample = rng.choices(units, k=len(units))
        diffs.append(sum(x for x, _ in sample) / sum(n for _, n in sample))
    return dict(n=len(cases), families=len(groups), wins=wins, losses=losses,
                delta=(len(wins) - len(losses)) / len(cases),
                interval=[percentile(diffs, p) for p in (.025, .975)])


def groups(cases, reference):
    panels = defaultdict(list)
    for q in cases:
        r = reference[q["id"]]
        if r["ok"] is None:
            continue
        panel = q["panel"]
        panels[panel].append(q)
        panels[panel + "/" + q["category"]].append(q)
        if "same" in r:
            panels[panel + ("/shared-text" if r["same"] else "/different-text")].append(q)
    return panels


def aggregate(cases, tables, pairs, config):
    summary = {}
    for label, subset in groups(cases, next(iter(tables.values()))).items():
        arms = {}
        for arm, table in tables.items():
            sample = [table[q["id"]] for q in subset]
            values = dict(hits=sum(x["ok"] for x in sample), n=len(sample))
            for field in ("rr", "at4", "tokens", "articles", "fraction"):
                if field in sample[0]:
                    values[field] = st.mean(x[field] for x in sample)
            if "ms" in sample[0]:
                times = [x["ms"] for x in sample]
                values.update(median=st.median(times), p95=percentile(times, .95))
            arms[arm] = values
        diffs = {}
        for a, b in pairs:
            diffs[a + "→" + b] = compare(subset, tables[a], tables[b], config["seed"],
                                        config["bootstrap"])
        summary[label] = dict(arms=arms, pairs=diffs)
    return summary


def load_run(path, bench, arms=None):
    if read(path / "metadata.json")["benchmark"] != digest(BENCH):
        raise ValueError("Wrong benchmark digest")
    catalog = read(path / "catalog.json")
    cases = {q["id"]: q for q in bench["cases"]}
    tables = defaultdict(dict)
    for r in rows(path / "retrieval.jsonl"):
        name, key = r["arm"], r["id"]
        if arms and name not in arms:
            continue
        if key in tables[name]:
            raise ValueError(f"Duplicate {name} {key}")
        evidence = [catalog[x] for x in r["items"]]
        tables[name][key] = dict(**r, **score(cases[key], bench["gold"], evidence))
    if not tables or any(set(t) != set(cases) for t in tables.values()):
        raise ValueError("Missing results")
    return tables


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("inputs", nargs="+", help="run directories or path@arm for a single arm")
    parser.add_argument("--pair", nargs=2, action="append", help="baseline challenger, repeatable")
    args = parser.parse_args()
    bench, config = read(BENCH), read(ROOT / "protocol.json")
    tables = {}
    hashes = {}
    for source in args.inputs:
        path, _, arm = source.partition("@")
        data = load_run(Path(path), bench, [arm] if arm else None)
        if tables.keys() & data.keys():
            raise ValueError("Use unique arm names")
        tables.update(data)
        for name in data:
            hashes[name] = {p: digest(Path(path) / p) for p in
                            ("retrieval.jsonl", "catalog.json", "metadata.json")}
    pairs = args.pair or [("v1", "v21"), ("native_text", "v21"), ("seeds", "v1"),
                           ("repo_512", "weighted_512"), ("weighted_512", "links_512"),
                           ("weighted_1024", "links_1024")]
    summary = aggregate(bench["cases"], tables, pairs, config)
    args.output.mkdir(parents=True, exist_ok=False)
    write(args.output / "summary.json", summary)
    write(args.output / "inputs.json", hashes)
    with (args.output / "cases.jsonl").open("x", encoding="utf8") as f:
        for name, table in tables.items():
            for r in table.values():
                print(json.dumps(r, ensure_ascii=False, separators=(",", ":")), file=f)
    for name in ("external", "legacy", "pilot", "dependencies", "audit"):
        print(name, {k: v["hits"] for k, v in summary[name]["arms"].items()})


if __name__ == "__main__":
    main()
