import unittest
from types import SimpleNamespace

from research.packing import PointFallback
from research.search import Search


class Packing(unittest.TestCase):
    def setUp(self):
        # Each citation costs one here. The study uses the pinned tokenizer.
        engine = Search.__new__(Search)
        engine.docs = {
            "28/1": ["28#heading", "28", "28/1", "28/1/a", "28/1/b", "28/1#tail"],
            "28/2": ["28#heading", "28", "28/2"],
        }
        engine.release = SimpleNamespace(
            spans={"28/1/a": {"kind": "point"}, "28/1/b": {"kind": "point"}}
        )
        engine.text = {"28/1/a": "alpha test", "28/1/b": "beta test"}
        engine.count = len
        engine.serialize = lambda paths: paths
        self.packer = PointFallback(engine)

    def test_keeps_introduction_point_and_shared_tail(self):
        p = self.packer
        self.assertEqual(p.pack("beta", ["28/1"], 5, False), ([], [], 0))
        self.assertEqual(
            p.pack("beta", ["28/1"], 5, True),
            (["28/1/b"], ["28#heading", "28", "28/1", "28/1/b", "28/1#tail"], 5),
        )
        self.assertEqual(p.pack("alpha beta", ["28/1"], 5, True)[0], ["28/1/a"])
        self.assertEqual(p.pack("beta", ["28/1"], 6, True)[0], ["28/1"])

    def test_rejects_missing_seed_no_match_and_zero_signal(self):
        for query, cap in [("beta", 4), ("absent", 5), ("test", 5)]:
            self.assertEqual(
                self.packer.pack(query, ["28/1", "28/2"], cap, True), ([], [], 0)
            )

    def test_partial_after_seed_no_duplicates(self):
        units, spans, cost = self.packer.pack(
            "alpha", ["28/2", "28/1", "28/1"], 6, True
        )
        self.assertEqual(units, ["28/2", "28/1/a"])
        self.assertEqual(cost, 6)
        self.assertEqual(len(spans), len(set(spans)))
