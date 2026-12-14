"""Measure G1 scope against a broader syntactic screen. This is not legal recall."""

import json
import re
from collections import Counter

from .dependencies import PAIR, links
from .index import documents
from .release import REPO, VN, Release


def coverage(r):
    docs = documents(r)
    edges = links(r, docs)
    bodies = dict.fromkeys(
        key for paths in docs.values() for key in paths if "#heading" not in key
    )
    text = {key: r.citation(key)["text"] for key in bodies}
    explicit = {
        (source, item["target"]) for source, items in edges.items() for item in items
    }
    broader = {
        (source, article + "/" + n)
        for source, t in text.items()
        for clauses, article in PAIR.findall(t)
        for n in re.findall(r"\d+", clauses)
    }
    if not explicit <= broader:
        raise ValueError("Expected subset")
    return {
        "release": r.release,
        "units": len(docs),
        "units_with_recognized_links": sum(
            any(key in edges for key in paths) for paths in docs.values()
        ),
        "searchable_body_spans": len(bodies),
        "recognised_source_spans": len(edges),
        "distinct_direct_edges": len(explicit),
        "broader_clause_article_patterns": len(broader),
        "gap_by_source": dict(
            sorted(Counter(k for k, _ in broader - explicit).items())
        ),
        "relative_clause_pattern_spans": sum(
            bool(re.search(r"\bkhoản \d+[^.;:]{0,24}?Điều này", t))
            for t in text.values()
        ),
        "article_number_pattern_spans": sum(
            bool(re.search(r"\bĐiều \d+", t)) for t in text.values()
        ),
    }


def audited_references(r):
    """Compare with hand-enumerated direct clause locators in screened spans."""
    from .rubric import FIXTURES

    ref = json.loads((FIXTURES / "reference-audit.json").read_text("utf-8"))
    if (r.edition, r.release) != (ref["edition"], ref["release"]):
        raise ValueError("Wrong reference audit edition")
    docs = documents(r)
    reviewed = ref["clause_targets"]
    bodies = dict.fromkeys(
        p for seq in docs.values() for p in seq if "#heading" not in p
    )
    screened = []
    for path in bodies:
        text = r.citation(path)["text"].casefold()
        if "khoản" in text and re.search(r"\bđiều\s+\d", text):
            screened.append(path)
    if set(screened) != set(reviewed):
        raise ValueError("Different clause-reference screen")
    for targets in reviewed.values():
        if len(set(targets)) != len(targets) or not set(targets) <= docs.keys():
            raise ValueError("Invalid reviewed clause")
    expected = {(p, k) for p, units in reviewed.items() for k in units}
    found = {(p, e["target"]) for p, edges in links(r, docs).items() for e in edges}
    if not {p for p, _ in found} <= set(screened):
        raise ValueError("Review additional source spans")
    return {
        "screened": len(screened),
        "positive_spans": sum(bool(u) for u in reviewed.values()),
        "complete_positive_spans": sum(
            bool(u) and set(u) == {target for p, target in found if p == path}
            for path, u in reviewed.items()
        ),
        "annotated": len(expected),
        "matched": len(expected & found),
        "extra": sorted(found - expected),
        "missed_by_span": dict(sorted(Counter(k for k, _ in expected - found).items())),
    }


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audit", action="store_true")
    audit = parser.parse_args().audit
    print(
        json.dumps(
            audited_references(Release(VN))
            if audit
            else {name: coverage(Release(name)) for name in (REPO, VN)},
            ensure_ascii=False,
            indent=2,
        )
    )
