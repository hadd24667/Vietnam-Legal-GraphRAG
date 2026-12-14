"""Paired retrieval controls and single-hop evidence packing.

All policies get one seed and the same ordered first-stage candidates.
No consultation labels or fixture answers enter this module.
"""

from types import SimpleNamespace

from rank_bm25 import BM25Okapi

from .dependencies import links
from .index import passage
from .search import terms, top

POLICIES = ("text", "feedback", "links", "scan", "unrelated")


def locator(unit):
    article, _, clause = unit.partition("/")
    return (f"khoản {clause} " if clause else "") + f"Điều {article}"


class Controls:
    def __init__(self, engine):
        self.engine = engine
        # Plain searchable text. Numbers are not interpreted as legal
        # references here. Index the locator just as a reader would see it.
        self.index = BM25Okapi(
            [
                terms(locator(k) + " " + text)
                for k, text in zip(engine.keys, engine.texts)
            ]
        )

    def feedback(self, query, seed):
        doc = passage(self.engine.release, self.engine.docs[seed])
        scores = self.index.get_scores(terms(query + "\n" + doc))
        order = top(scores)
        return [
            (self.engine.keys[i], float(scores[i]))
            for i in order
            if self.engine.keys[i] != seed
        ]

    def scan(self, seed):
        """Reconstruct edges from the seed alone, without stored adjacency."""
        engine = self.engine
        source = engine.release
        subset = SimpleNamespace(
            spans={p: source.spans[p] for p in engine.docs[seed]},
            citation=source.citation,
        )
        targets = links(subset, engine.docs)
        return list(
            dict.fromkeys(
                e["target"]
                for group in targets.values()
                for e in group
                if e["resolved"] and e["target"] != seed
            )
        )[:3]

    def promotions(self, query, seed):
        edges = self.engine.direct([seed])
        candidates = self.feedback(query, seed)
        extra = {
            "text": [],
            "feedback": [k for k, _ in candidates[:3]],
            "links": [e["target"] for e in edges],
            "scan": self.scan(seed),
            "unrelated": self.engine.unrelated([seed], edges),
        }
        if extra["links"] != extra["scan"]:
            raise ValueError("Stored and query-time citations differ")
        return extra, candidates

    def packed(self, seed, ranking, extra, budget):
        paths, events, _ = self.engine.pack([seed], extra + ranking, "text", budget)
        units = [e["unit"] for e in events if e["kept"]]
        if not paths:
            units = []
        return units, paths, self.engine.count(self.engine.serialize(paths)), events


def expand_units(docs, units):
    return list(dict.fromkeys(path for u in units for path in docs[u]))
