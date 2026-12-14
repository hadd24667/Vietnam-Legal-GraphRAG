import asyncio
import os
import re
import unittest
from unicodedata import normalize

import httpx
import numpy as np

from research.corpus import publish
from research.index import documents
from research.query import Request, create_app, present
from research.release import REPO, ROOT, VN, Release, pin
from research.resolve import resolve
from research.search import ARMS, Search, fuse, top
from research.sources import AMENDMENT, CODE, SOURCE


def release(edition):
    if not (ROOT / "corpora" / edition / pin(edition)).is_dir():
        publish(edition)
    return Release(edition)


class SearchControls(unittest.TestCase):
    def test_tie_and_constant_policy(self):
        scores = {"bm25": np.array([0.0, 0.0, 0.0]), "dense": np.array([0.3, 0.4, 0.4])}
        self.assertEqual(top(scores["dense"]), [1, 2, 0])
        for mode in ("rrf", "weighted"):
            self.assertEqual(fuse(scores, mode)[0], [1, 2, 0])

    def test_grouping_not_child_duplication(self):
        r = release(REPO)
        docs = documents(r)
        self.assertEqual(len(docs), 1442)
        self.assertEqual(docs["59"], ["59#heading", "59"])
        self.assertEqual(docs["9/1"], ["9#heading", "9", "9/1"])
        self.assertIn("66/1#tail", docs["66/1"])

    def test_ambiguous_and_multi_reference(self):
        r = release(REPO)
        for query in ("Điều 174, khoản 2, điểm đ", "Điểm đ khoản 2 Điều 174"):
            self.assertEqual(resolve(r, normalize("NFD", query)).anchors, ("174/2/đ",))
        self.assertEqual(resolve(r, "Diem d khoan 2 Dieu 174").status, "clarify")
        self.assertEqual(resolve(r, "Điểm d khoản 2 Điều 174").anchors, ("174/2/d",))
        self.assertEqual(
            resolve(r, "Khoản 1 Điều 168 và khoản 1 Điều 171").anchors,
            ("168/1", "171/1"),
        )
        self.assertEqual(resolve(r, "Điểm a khoản 1 Điều 59").status, "unavailable")
        self.assertEqual(
            resolve(r, "Còn khoản 1?", ["Điều 168 và Điều 171"]).status, "clarify"
        )
        self.assertEqual(resolve(r, "Còn khoản 1?", ["Điều 168"]).anchors, ("168/1",))
        self.assertEqual(
            resolve(r, "Khoản 2 Điều 174 có còn hiệu lực không?").status, "clarify"
        )
        self.assertEqual(resolve(r, "Điều 5 Luật Đất đai").status, "out_of_scope")


@unittest.skipUnless(
    all((SOURCE / s.name).exists() for s in (CODE, AMENDMENT)), "Pinned PDFs required"
)
class EngineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
        try:
            cls.engine = Search(release(VN))
        except FileNotFoundError as e:
            raise unittest.SkipTest(f"Local BGE-M3 tokenizer required: {e}") from e
        cls.r = cls.engine.release

    def test_exact_paths_and_dispositions(self):
        r = self.r
        self.assertEqual(resolve(r, "Khoản 2 Điều 256a").anchors, ("256a/2",))
        self.assertEqual(resolve(r, "Điều 292").status, "repeal")
        self.assertEqual(resolve(r, "Điểm g khoản 2 Điều 174").status, "repeal")
        self.assertEqual(resolve(r, "Điều 90").status, "unavailable")
        self.assertEqual(resolve(r, "Khoản 1 Điều 9999").status, "unavailable")
        self.assertNotIn("174/2/g", self.engine.docs["174/2"])

    def test_expansion_sources_are_auditable(self):
        engine = self.engine
        for src, edges in engine.edges.items():
            for e in edges:
                self.assertEqual(self.r.text[e["start"] : e["end"]], e["surface"])
                self.assertIn(e["surface"], self.r.citation(src)["text"])
                self.assertEqual(e["resolved"], e["target"] in engine.docs)
        self.assertEqual([e["target"] for e in engine.direct(["59"])], ["54/1", "54/2"])
        self.assertEqual(
            [e["target"] for e in engine.direct(["75/1/d"])], ["27/2", "27/3"]
        )
        self.assertFalse(engine.direct(["75/1/a"]))

    def test_same_ranking_different_extra_units(self):
        results = [self.engine.evidence("Điều 59", arm=arm) for arm in ARMS]
        for r in results:
            self.assertEqual(r["seeds"], ["59"])
            self.assertEqual(r["ranking"], results[0]["ranking"])
            self.assertLessEqual(r["tokens"], 512)
            self.assertEqual(
                len(r["citations"]), len({c["id"] for c in r["citations"]})
            )
        self.assertEqual(results[0]["links"], [])
        self.assertEqual(
            [x["unit"] for x in results[1]["packing"] if x["via"] == "links"],
            ["54/1", "54/2"],
        )
        negative = [
            x["unit"].split("/")[0]
            for x in results[2]["packing"]
            if x["via"] == "unrelated"
        ]
        self.assertEqual(len(negative), 2)
        self.assertFalse(set(negative) & {"54", "59"})
        small = self.engine.evidence("Khoản 1 Điều 232", budget=32)
        self.assertEqual(small["status"], "insufficient_budget")
        self.assertEqual(small["citations"], [])

    def test_reranker_retains_global_candidate_pool(self):
        class Stub:
            def score(self, query, texts):
                return list(range(len(texts)))

        engine = self.engine
        original = engine.reranker
        self.addCleanup(setattr, engine, "reranker", original)
        engine.reranker = Stub()
        q = "Điều 173"
        plan = resolve(self.r, q)
        scores = engine.scores(q)
        scores["dense"] = np.arange(len(engine.keys), dtype=float)
        initial = fuse(scores, "rrf")[0]
        engine.rerank(q, plan, scores)
        anchors, ranking, _ = engine.rank(plan, scores, "cross")
        self.assertEqual(ranking, [engine.keys[i] for i in reversed(initial)])
        self.assertTrue(anchors[0].startswith("173/"))

    def test_interface_parity_and_marker_binding(self):
        app = create_app(self.engine)

        async def requests():
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://test"
            ) as client:
                for q in (
                    "Điểm đ khoản 2 Điều 174",
                    "Điều 59",
                    "Điều 292",
                    "Điều 765",
                    "Còn khoản 2?",
                ):
                    payload = Request(query=q, arm="links")
                    expected = present(self.engine, payload)
                    response = await client.post(
                        "/research/evidence", json=payload.model_dump()
                    )
                    self.assertEqual(response.status_code, 200)
                    got = response.json()
                    self.assertEqual(got["answer"], expected["answer"])
                    self.assertEqual(got["citations"], expected["citations"])
                    markers = re.findall(r"\[\d+\]", got["answer"])
                    self.assertEqual(
                        markers, [c["citation_id"] for c in got["citations"]]
                    )
                    for c in got["citations"]:
                        self.assertTrue(self.r.verify(c))
                        self.assertIn(c["text"], got["answer"])
                    if q.startswith("Điểm đ"):
                        self.assertEqual(
                            [c["chunk_id"].split(":")[1] for c in got["citations"]],
                            ["174#heading", "174/2", "174/2/đ"],
                        )
                for bad in (
                    {"query": "X", "budget": 0},
                    {"query": "X", "channel": "dense"},
                    {"query": "X", "arm": "unrelated"},
                ):
                    self.assertEqual(
                        (await client.post("/research/evidence", json=bad)).status_code,
                        422,
                    )

        asyncio.run(requests())
