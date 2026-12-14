"""Offline integrity tests for the development comparison. No provider calls."""

import copy
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from research.compare import check_ranks, compare_one
from research.consultations import Label, Question, select
from research.controls import Controls, expand_units, locator
from research.coverage import audited_references
from research.dependencies import links
from research.diagnose import outcomes
from research.index import documents
from research.rank import plan_for
from research.router import dependency_trials, family_first, missing_parents
from research.rubric import load_cases
from research.search import CHANNELS, Search, unit_of
from research.sources import REPO, VN, digest
from research.tests.test_receipts import requires_source
from research.tests.test_search import release
from research.transfer_scores import label_metrics, measure, paired, read_run


def ranks(*units):
    return {
        "id": "V1",
        "channels": {
            name: {
                "seeds": [units[0]],
                "ranking": [(k, float(len(units) - i)) for i, k in enumerate(units)],
            }
            for name in CHANNELS
        },
    }


class Transfer(unittest.TestCase):
    def test_isolated_queries(self):
        ctx = {"Số hiệu:": "100/2015/QH13", "điều": "59"}
        row = {"question": "test", "answer": "forbidden", "contexts": {"0": ctx}}
        questions, labels = select(
            {
                "1": row,
                "2": dict(row, contexts={"0": ctx, "1": ctx}),
                "3": dict(row, contexts={"0": {**ctx, "điều": None}}),
                "4": dict(row, contexts={"0": {**ctx, "Số hiệu:": "other"}}),
            }
        )
        self.assertEqual(questions, [Question("V1", "test")])
        self.assertEqual(labels, {"V1": Label("59", None)})
        self.assertEqual(set(vars(questions[0])), {"id", "query"})
        self.assertFalse(plan_for("consultations", None, questions[0]).anchors)
        with (
            patch(
                "research.transfer_scores.read_run",
                return_value=({"spec": {"panel": "consultations"}}, [], []),
            ),
            self.assertRaisesRegex(ValueError, "authored"),
        ):
            list(dependency_trials(Path(".")))

    def test_point_support_is_checked_in_each_claim(self):
        paths = ["59", "54/1", "54/1/a", "54/2"]
        self.assertEqual(missing_parents(paths, [[2], [3], [4, 3]]), [2, 3])
        self.assertFalse(missing_parents(paths, [[2, 3], [4, 1]]))

    def test_family_first(self):
        cases = load_cases("dependencies")
        selected = family_first(cases)
        self.assertEqual(
            [c["id"] for c in selected],
            [f"M{i:03d}" for i in (*range(1, 13), 15, 16, 19, 20)],
        )
        for a, b in zip(cases[::2], cases[1::2]):
            self.assertEqual(
                (a["pair"], a["family"], a["source"]),
                (b["pair"], b["family"], b["source"]),
            )
            self.assertEqual((a["stratum"], b["stratum"]), ("dependency", "distractor"))

    def test_reject_bad_ranks(self):
        good = ranks("2/2", "1", "3/4")
        docs = {"2/2": [], "1": [], "3/4": [], "4": []}
        check_ranks(good, "V1", docs)
        for bad in [
            {"seeds": ["1"]},
            {"ranking": [("2/2", 3), ("1", 1), ("1", 0)]},
            {"ranking": [("2/2", 3), ("1", 1), ("4", 0)]},
            {"ranking": [("2/2", 3), ("1", 1), ("3/4", float("nan"))]},
        ]:
            row = copy.deepcopy(good)
            row["channels"]["cross"].update(bad)
            with self.assertRaises(ValueError):
                check_ranks(row, "V1", docs)

    def test_article_and_clause_are_distinct(self):
        row = ranks("1/2", "2/2", "1/1")
        labels = {"V1": Label("2", "1")}
        result = label_metrics([row], labels)["cross"]
        self.assertEqual(result, {"hit1": 0, "hit5": 1, "hit20": 1, "mrr20": 0.5})
        selections = {
            "id": "V1",
            "links": ["2/1"],
            "units": {
                "text": ["1/2", "2/2"],
                "feedback": ["1/2"],
                "links": ["1/2", "2/1"],
                "unrelated": [],
            },
            "tokens": {"text": 32, "feedback": 14, "links": 18, "unrelated": 0},
        }
        data = measure([selections], {"2/1": []}, None, labels)
        self.assertEqual(data["available_clauses"], 1)
        self.assertEqual(data["text"]["clause_hits"], 0)
        self.assertEqual(data["links"]["clause_hits"], 1)
        self.assertEqual(data["links_vs_text"]["gains"], 0)
        self.assertEqual(data["links_vs_feedback"]["gains"], 1)

    def test_cluster_sampling(self):
        # A single cluster with cancelling effects has zero uncertainty.
        neutral = paired([0, 1], [1, 0], ["same", "same"])
        self.assertEqual(neutral["family_interval_pp"], [0.0, 0.0])
        effect = paired([0, 0, 1], [1, 1, 0], ["a", "a", "b"])
        self.assertEqual(effect["delta_pp"], 33.33)
        self.assertEqual(effect["family_interval_pp"], [-100.0, 100.0])
        with self.assertRaises(ValueError):
            paired([0], [], ["a"])

    def test_attribution_uses_one_miss_reason(self):
        case = {"source": "1/2/a"}
        bounds = {"required": ["1/2", "2/3"], "clause_tokens": 520}
        row = {"units": {"links": ["1/2"]}, "cap": 512, "seed": "1/2", "links": []}
        self.assertEqual(outcomes(row, case, bounds, set()), "support_too_long")
        row["cap"] = 1024
        self.assertEqual(outcomes(row, case, bounds, set()), "outside_graph")
        self.assertEqual(outcomes(row, case, bounds, {"2/3"}), "promotion_limit")
        row["seed"] = "3"
        self.assertEqual(outcomes(row, case, bounds, set()), "other_first")
        row["units"]["links"].extend(["3", "2/3"])
        self.assertEqual(outcomes(row, case, bounds, set()), "complete")

    def test_tampered_selections(self):
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            files = {"ranks.jsonl": digest(b""), "selections.jsonl": digest(b"")}
            (folder / "manifest.json").write_text(
                json.dumps({"replay": {"files": files}}), "utf-8"
            )
            for filename in files:
                (folder / filename).write_bytes(b"")
            self.assertEqual(read_run(folder)[1:], ([], []))
            (folder / "selections.jsonl").write_bytes(b"{}\n")
            with self.assertRaisesRegex(ValueError, "hash"):
                read_run(folder)

    def test_ranking_arms_and_shared_budget(self):
        # A tiny corpus uses word counts for this unit test only.
        engine = Search.__new__(Search)
        engine.docs = {"1": ["1"], "2": ["2"], "3": ["3"], "4": ["4"]}
        engine.keys = list(engine.docs)
        engine.texts = ["alpha beta", "beta", "alpha alpha", "gamma"]
        engine.text = dict(zip(engine.keys, engine.texts))
        engine.release = SimpleNamespace(
            edition="test",
            citation=lambda k: {"text": engine.text[k]},
            spans={k: {"kind": "body", "start": 0} for k in engine.keys},
        )
        engine.edges = {}
        engine.count = lambda s: len(s.split())
        ctl = Controls(engine)
        self.assertEqual(locator("9/2"), "khoản 2 Điều 9")
        self.assertEqual(locator("9"), "Điều 9")
        self.assertNotIn("1", [k for k, _ in ctl.feedback("alpha", "1")])
        self.assertEqual(ctl.packed("1", ["1", "2"], ["3"], 1)[:3], ([], [], 0))
        self.assertEqual(ctl.packed("1", ["1", "2"], ["3"], 11)[0], ["1", "3"])
        rows = list(compare_one(ctl, Question("V1", "alpha"), ranks("1", "2", "3")))
        self.assertEqual(len(rows), len(CHANNELS))
        for row, _ in rows:
            self.assertEqual(row["units"]["links"], row["units"]["text"])
            self.assertEqual(row["units"]["unrelated"], row["units"]["text"])
            self.assertEqual(row["seed"], "1")
        self.assertEqual(
            expand_units({"1": ["h", "a"], "2": ["h", "b"]}, ["2", "1"]),
            ["h", "b", "a"],
        )

    @requires_source
    def test_all_reference_lists_match_on_demand(self):
        for edition in (REPO, VN):
            r = release(edition)
            docs = documents(r)
            engine = Search.__new__(Search)
            engine.docs = docs
            engine.edges = links(r, docs)
            engine.release = r
            ctl = Controls.__new__(Controls)
            ctl.engine = engine
            for unit in docs:
                self.assertEqual(
                    ctl.scan(unit), [e["target"] for e in engine.direct([unit])], unit
                )

    @requires_source
    def test_audited_clause_references(self):
        report = audited_references(release(VN))
        self.assertEqual(report["screened"], 35)
        self.assertEqual(report["positive_spans"], 28)
        self.assertEqual(report["complete_positive_spans"], 19)
        self.assertEqual(report["annotated"], 142)
        self.assertEqual(report["matched"], 34)
        self.assertFalse(report["extra"])
        missed = report["missed_by_span"]
        self.assertEqual(sum(missed.values()), 108)
        self.assertEqual(missed["14/1"], 1)
        self.assertTrue(all(k.startswith("389/") for k in missed if k != "14/1"))

    @requires_source
    def test_dependency_inputs_are_unanchored(self):
        r = release(VN)
        docs = documents(r)
        for case in load_cases("dependencies"):
            plan = plan_for("dependencies", r, Question(case["id"], case["query"]))
            self.assertFalse(plan.anchors or plan.articles)
            self.assertIn(case["source"], docs[unit_of(case["source"])])
