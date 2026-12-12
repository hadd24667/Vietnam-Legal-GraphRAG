"""Recompute published numbers and reconstruct prompts without a provider or index."""

import json
import unittest
from types import SimpleNamespace

from research.baseline import read_rows
from research.consultations import PATH, load
from research.controls import Controls
from research.index import documents
from research.legacy_transfer import CHUNKS
from research.receipt import sha
from research.router import DIR, dependency_trials, missing_parents
from research.rubric import score
from research.sources import REPO, VN
from research.tests.test_receipts import requires_source
from research.tests.test_search import release
from research.transfer_scores import evaluate, paired, read_run

ROOT = DIR / "transfer"


def data(path):
    return json.loads(path.read_text("utf-8"))


class PublishedTransfer(unittest.TestCase):
    @unittest.skipUnless(
        PATH.exists(), "Download the pinned public development file for rescoring"
    )
    def test_external_scores(self):
        release(REPO)
        folder = ROOT / "consultations"
        self.assertEqual(
            evaluate(folder, ROOT / "product"), data(folder / "scores.json")
        )

        _, labels = load()
        article = {x["chunk_id"]: str(x["article_no"]) for x in read_rows(CHUNKS)}
        baseline = read_rows(ROOT / "product" / "product.jsonl")
        self.assertEqual(
            sum(len({article[i] for i in row["final"]}) == 1 for row in baseline), 156
        )
        self.assertEqual(
            sum(len({article[i] for i in row["initial"]}) > 1 for row in baseline), 143
        )
        _, _, rows = read_run(folder)

        def results(method):
            return [
                labels[row["id"]].article
                in {u.partition("/")[0] for u in row["units"]["text"]}
                for row in rows
                if row["method"] == method
            ]

        delta = paired(
            results("weighted"), results("cross"), [g.article for g in labels.values()]
        )
        self.assertEqual((delta["gains"], delta["losses"]), (8, 3))
        self.assertEqual(
            sum(
                not row["units"]["text"]
                and row["seed"].partition("/")[0] == labels[row["id"]].article
                for row in rows
                if row["method"] == "cross"
            ),
            8,
        )

    @requires_source
    def test_dependency_scores(self):
        release(VN)
        folder = ROOT / "dependencies"
        actual = evaluate(folder)
        self.assertEqual(actual, data(folder / "scores.json"))
        bounds = data(folder / "diagnosis.json")
        for key, counts in bounds["counts"].items():
            self.assertEqual(sum(counts.values()), 12)
            self.assertEqual(
                counts.get("complete", 0),
                actual["results"][key + "-dependency"]["links"]["hits"],
            )

    @requires_source
    def test_context_and_pool_integrity(self):
        for name in ("consultations", "dependencies"):
            meta, ranks, rows = read_run(ROOT / name)
            r = release(meta["spec"]["edition"])
            ctl = Controls.__new__(Controls)
            ctl.engine = SimpleNamespace(release=r, docs=documents(r))
            source = {x["id"]: x for x in ranks}
            self.assertTrue(meta["replay"]["scan_equal"])
            self.assertEqual(
                sum(x["completed"] for x in meta["replay"]["sessions"]), len(ranks)
            )
            for row in rows:
                ranking = source[row["id"]]["channels"][row["method"]]["ranking"]
                order = [k for k, _ in ranking]
                self.assertEqual(row["links"], ctl.scan(row["seed"]))
                for policy, selected in row["units"].items():
                    extra = [] if policy == "text" else row[policy]
                    self.assertLessEqual(len(extra), 3)
                    self.assertNotIn(row["seed"], extra)
                    prefix = list(dict.fromkeys([row["seed"], *extra, *order]))
                    self.assertEqual([u for u in prefix if u in selected], selected)
                    if not extra:
                        self.assertEqual(selected, row["units"]["text"])

            choices = data(ROOT / name / "shortlist.json")
            for method, record in choices.items():
                subset = [
                    row
                    for row in rows
                    if (row["method"], row["cap"], row["mode"])
                    == (method, 512, "natural")
                ]
                self.assertEqual(record["counts"]["n"], len(subset))
                n = 0
                for row in subset:
                    full = row["units"]["links"]
                    pool = {
                        k for k, _ in source[row["id"]]["channels"][method]["ranking"]
                    }
                    short = record["changed_units"].get(row["id"], full)
                    self.assertTrue(set(short) <= pool)
                    n += short != full
                self.assertEqual(record["counts"]["changed_context"], n)

    @requires_source
    def test_live_trials(self):
        release(VN)
        folder = DIR / "router" / "dependencies"
        meta = data(folder / "info.json")
        origin = ROOT / "dependencies"
        self.assertEqual(
            meta["manifest_sha256"], sha((origin / "manifest.json").read_text("utf8"))
        )
        jobs = list(dependency_trials(origin))
        rows = read_rows(folder / "diagnostics.jsonl")
        self.assertEqual((len(jobs), len(rows), meta["trials"]), (64, 64, 64))
        cache = {}
        for (case, r, arm, paths, system, prompt, _), item in zip(jobs, rows):
            self.assertEqual(
                (case["id"], arm, paths, r.release),
                (item["id"], item["arm"], item["paths"], item["release"]),
            )
            self.assertEqual(sha(system + "\0" + prompt), item["prompt_sha256"])
            self.assertEqual(
                item["context_complete"],
                score(case, r, [r.citation(k) for k in paths], "answer")[
                    "complete_evidence"
                ],
            )
            if "reused_from" in item:
                earlier = cache[item["reused_from"]]
                for key in ["prompt_sha256", "answer_sha256", "status"]:
                    self.assertEqual(item[key], earlier[key])
            elif item["status"] != "provider_failure":
                cache[case["id"] + "-" + arm] = item
            if item["status"] == "answer":
                groups = item["claim_citations"]
                self.assertEqual(len(groups), item["claims"])
                self.assertEqual(
                    missing_parents(paths, groups), item["missing_parent_claims"]
                )
                markers = sorted({i for group in groups for i in group})
                self.assertTrue(
                    all(type(i) is int and 1 <= i <= len(paths) for i in markers)
                )
                cites = [paths[i - 1] for i in markers]
                self.assertEqual(cites, item["cited_paths"])
                self.assertEqual(
                    item["complete_cited_set"],
                    score(case, r, [r.citation(k) for k in cites], "answer")[
                        "complete_evidence"
                    ],
                )
