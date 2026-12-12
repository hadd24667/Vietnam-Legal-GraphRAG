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


if __name__ == "__main__":
    print(
        json.dumps(
            {name: coverage(Release(name)) for name in (REPO, VN)},
            ensure_ascii=False,
            indent=2,
        )
    )
