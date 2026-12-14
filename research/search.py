"""Shared ranking and token-budgeted evidence assembly. No dependence on labels."""

import re
from functools import lru_cache
from itertools import pairwise

import numpy as np
from rank_bm25 import BM25Okapi

from .dependencies import links
from .index import Encoder, documents, load_vectors, texts_and_pin, tokenizer
from .resolve import fold, resolve
from .sources import normalize

CHANNELS = ("bm25", "dense", "rrf", "weighted", "cross")
ARMS = ("text", "links", "unrelated")
DEPTH = 20


def terms(t):
    atoms = re.findall(r"\w+", fold(normalize(t)))
    return atoms + [a + "_" + b for a, b in pairwise(atoms)]


def top(scores):
    return [
        int(i)
        for i in np.argsort(-scores, kind="stable")[:DEPTH]
        if np.isfinite(scores[i])
    ]


def fuse(scores, method):
    if method not in ("rrf", "weighted"):
        raise ValueError(method)
    combined = {}
    for channel in ("bm25", "dense"):
        values = scores[channel]
        order = top(values)
        lo, hi = float(values[order[-1]]), float(values[order[0]])
        if hi == lo:
            continue
        for rank, i in enumerate(order, 1):
            increment = (
                1 / (60 + rank)
                if method == "rrf"
                else 0.5 * (float(values[i]) - lo) / (hi - lo)
            )
            combined[i] = combined.get(i, 0) + increment
    return sorted(combined, key=lambda i: (-combined[i], i))[:DEPTH], combined


def unit_of(path):
    if path.count("/") == 2:
        return path.rsplit("/", 1)[0]
    return path.split("#")[0]


class Search:
    def __init__(self, release, dense=False, encoder=None):
        self.release = release
        self.docs = documents(release)
        self.keys = list(self.docs)
        texts, info = texts_and_pin(release, self.docs)
        self.info = info
        self.texts = texts
        self.reranker = None
        self.lexical = BM25Okapi([terms(text) for text in texts])
        self.matrix = load_vectors(info) if dense else None
        self.encoder = encoder
        self.tokenizer = tokenizer()
        self.edges = links(release, self.docs)
        self.by_article = {}
        for i, key in enumerate(self.keys):
            self.by_article.setdefault(key.split("/")[0], []).append(i)
        self.text = {k: release.citation(k)["text"] for k in release.spans}
        self._lengths = None
        self.count = lru_cache(maxsize=1024)(self._tokens)

    def _tokens(self, text):
        return len(self.tokenizer.encode(text, add_special_tokens=False, verbose=False))

    def serialize(self, paths):
        if not paths:
            return ""
        lines = [self.release.edition]
        for i, path in enumerate(paths, 1):
            lines.append(f"[{i}] {path} | {self.text[path]}")
        return "\n".join(lines)

    def source_paths(self, key):
        if key.count("/") != 2:
            return self.docs[key]
        # A direct point lookup includes the common introduction and tail.
        return [p for p in self.docs[unit_of(key)] if p.count("/") < 2 or p == key]

    def scores(self, query, vector=None):
        values = {"bm25": self.lexical.get_scores(terms(query))}
        if self.matrix is not None:
            if vector is None:
                if self.encoder is None:
                    self.encoder = Encoder()
                vector = self.encoder.encode([query])[0]
            values["dense"] = self.matrix @ vector
        return values

    def rerank(self, query, plan, scores):
        from .reranker import Reranker

        if self.reranker is None:
            self.reranker = Reranker()
        order = fuse(scores, "rrf")[0]
        restricted = []
        for article in plan.articles:
            allowed = self.by_article.get(article, [])
            if not allowed:
                continue
            local = {k: vs[allowed] for k, vs in scores.items()}
            local_order = fuse(local, "rrf")[0] or list(range(min(DEPTH, len(allowed))))
            restricted.extend(allowed[i] for i in local_order)
        pool = list(dict.fromkeys(order + restricted))
        if not pool:
            raise ValueError("Empty reranking pool")
        logits = self.reranker.score(query, [self.texts[i] for i in pool])
        if not np.isfinite(logits).all():
            raise ValueError("Non-finite reranker logit")
        for key, keep in [("cross", order), ("restricted_cross", restricted)]:
            vector = np.full(len(self.keys), -np.inf)
            for idx, value in zip(pool, logits):
                if idx in keep:
                    vector[idx] = value
            scores[key] = vector
        return len(pool)

    def rank(self, plan, scores, channel):
        if channel in scores:
            order = top(scores[channel])
            combined = scores[channel]
        elif channel in ("weighted", "rrf") and "dense" in scores:
            order, combined = fuse(scores, channel)
        else:
            raise ValueError("Requested retrieval channel is unavailable")
        trace = [{"unit": self.keys[i], "score": float(combined[i])} for i in order]
        anchors = list(plan.anchors)
        for article in plan.articles:
            allowed = self.by_article.get(article, [])
            if not allowed:
                continue
            # Apply the explicit article filter before the candidate cutoff.
            local = {k: vs[allowed] for k, vs in scores.items()}
            if channel == "cross":
                local_order = top(local["restricted_cross"])
            else:
                local_order = (
                    top(local[channel]) if channel in local else fuse(local, channel)[0]
                )
            if not local_order:
                local_order = list(range(len(allowed)))
            anchors.append(self.keys[allowed[local_order[0]]])
        ordinary = [self.keys[i] for i in order]
        seeds = anchors if anchors else ordinary[:1]
        return seeds, ordinary, trace

    def direct(self, seeds):
        if not seeds:
            return []
        visited = {unit_of(k) for k in seeds}
        selected = []
        for path in self.source_paths(seeds[0]):
            for link in self.edges.get(path, []):
                if link["resolved"] and link["target"] not in visited:
                    selected.append(link)
                    visited.add(link["target"])
                    if len(selected) == 3:
                        return selected
        return selected

    def unrelated(self, seeds, refs):
        if not refs:
            return []
        if self._lengths is None:
            rendered = [self.serialize(paths) for paths in self.docs.values()]
            ids = self.tokenizer(rendered, add_special_tokens=False, verbose=False)[
                "input_ids"
            ]
            self._lengths = {k: len(seq) for k, seq in zip(self.keys, ids)}
        excluded = {p.split("/")[0] for p in seeds + [x["target"] for x in refs]}
        controls = []
        for ref in refs:
            size = self._lengths[ref["target"]]
            pick = min(
                (p for p in self.keys if p.split("/")[0] not in excluded),
                key=lambda k: abs(self._lengths[k] - size),
            )
            excluded.add(pick.split("/")[0])
            controls.append(pick)
        return controls

    def pack(self, seeds, ordinary, arm, budget):
        if arm not in ARMS or budget <= 0:
            raise ValueError("Invalid experiment settings")
        refs = self.direct(seeds) if arm != "text" else []
        extra = (
            self.unrelated(seeds, refs)
            if arm == "unrelated"
            else [edge["target"] for edge in refs]
        )
        paths, events = [], []
        visited = set()
        for role, candidates in [("seed", seeds), (arm, extra), ("ranked", ordinary)]:
            for candidate in candidates:
                key = unit_of(candidate)
                if key in visited:
                    continue
                visited.add(key)
                proposal = list(dict.fromkeys(paths + self.source_paths(candidate)))
                count = self.count(self.serialize(proposal))
                kept = count <= budget
                events.append(
                    {"unit": candidate, "via": role, "would_use": count, "kept": kept}
                )
                if kept:
                    paths = proposal
                elif role == "seed":
                    return [], events, refs
        return paths, events, refs

    def evidence(
        self, query, prior=(), channel="bm25", arm="text", budget=512, *, scores=None
    ):
        plan = resolve(self.release, query, prior)
        result = {
            "release": self.release.release,
            "edition": self.release.edition,
            "status": plan.status,
            "reason": plan.reason,
            "channel": channel,
            "arm": arm,
            "budget": budget,
            "seeds": [],
            "ranking": [],
            "packing": [],
            "links": [],
        }
        paths = []
        if plan.status == "search":
            if scores is None:
                scores = self.scores(query)
            if channel == "cross" and "cross" not in scores:
                self.rerank(query, plan, scores)
            seeds, ordinary, trace = self.rank(plan, scores, channel)
            paths, events, refs = self.pack(seeds, ordinary, arm, budget)
            result.update(
                seeds=seeds,
                ranking=trace,
                packing=events,
                links=refs,
                status="evidence",
            )
            if not paths or any(e["via"] == "seed" and not e["kept"] for e in events):
                result["status"] = "insufficient_budget"
        elif plan.status == "repeal":
            paths = list(plan.anchors)
            if self.count(self.serialize(paths)) > budget:
                result["status"] = "insufficient_budget"
                paths = []
        rendered = self.serialize(paths)
        result.update(
            tokens=self.count(rendered),
            context=rendered,
            citations=[self.release.citation(p) for p in paths],
        )
        return result
