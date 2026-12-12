import json
import unittest
from pathlib import Path

from research.baseline import BASE, MODEL, QUESTIONS, read_rows, summarize
from research.receipt import answer_record, differences, inputs, validate

FROZEN = Path("research/results/baseline")


class BaselineTests(unittest.TestCase):
    def test_metrics_do_not_reward_duplicate_ids(self):
        rows = [
            {"gold": ["a", "b"], "rankings": {"r": ["x", "a", "a"]}},
            {"gold": ["c"], "rankings": {"r": []}},
        ]
        self.assertEqual(
            summarize(rows)["r"], {"hits": 1, "mean_recall": 0.25, "mrr": 0.25}
        )

    def test_marker_check_is_structural(self):
        x = answer_record(
            {
                "id": "X",
                "answer": "a [1] [1] [0] [9]",
                "ids": ["a"],
                "success": True,
                "done_reason": "stop",
                "usage": {},
                "timing": {},
                "failed_stage": None,
            },
            ["a"],
        )
        self.assertEqual(x["out_of_range"], [0, 9])
        self.assertTrue(x["matches_context_order"])

    def test_frozen_receipt(self):
        manifest = json.loads((FROZEN / "manifest.json").read_text("utf-8"))
        rows = read_rows(FROZEN / "rankings.jsonl")
        validate(dict(manifest, rows=rows))
        self.assertEqual(manifest["git_objects"], inputs())
        self.assertEqual(manifest["info"]["base"], BASE)
        self.assertEqual(manifest["local_generator"]["model"], MODEL)
        self.assertEqual(differences(rows), manifest["graph_vs_rrf4"])
        self.assertEqual(
            differences(rows),
            {
                "gains": ["Q009", "Q014", "Q020", "Q023"],
                "losses": ["Q003", "Q008", "Q013"],
            },
        )
        self.assertEqual(sum(len(x["gold"]) for x in rows), 99)
        diagnostics = read_rows(FROZEN / "answer-diagnostics.jsonl")
        self.assertEqual(
            [x["id"] for x in diagnostics], [x["id"] for x in read_rows(QUESTIONS)]
        )
        self.assertEqual(
            sum(x["ok"] for x in diagnostics), manifest["answers"]["completed"]
        )
        for x in diagnostics:
            self.assertRegex(x["answer_sha256"], r"^[a-f0-9]{64}$")
            self.assertNotIn("answer", x)
