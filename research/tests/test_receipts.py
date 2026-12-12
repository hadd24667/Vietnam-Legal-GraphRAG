"""Offline audit of the portable pilot results. Replays no LLM calls."""

import json
import unittest
from collections import defaultdict

from research.baseline import read_rows
from research.coverage import coverage
from research.pilot import CAPS, report
from research.receipt import sha
from research.release import pin
from research.router import DIR, PICKS, SYSTEM, evaluate, gold, request_text
from research.rubric import FIXTURES, load_cases, score
from research.search import ARMS, CHANNELS
from research.sources import AMENDMENT, CODE, REPO, ROOT, SOURCE, VN
from research.tests.test_search import release

requires_source = unittest.skipUnless(
    (ROOT / "corpora" / VN / pin(VN)).is_dir()
    or all((SOURCE / s.name).exists() for s in (CODE, AMENDMENT)),
    "Requires pinned consolidation or both official PDFs",
)


class ReceiptTests(unittest.TestCase):
    @requires_source
    def test_graph_scope(self):
        counts = json.loads((DIR / "evidence" / "coverage.json").read_text("utf-8"))
        for name in (VN, REPO):
            self.assertEqual(counts[name], coverage(release(name)))

    def test_matched_repeats(self):
        rows = read_rows(DIR / "router" / "legacy" / "diagnostics.jsonl")
        first = {row["arm"]: row for row in rows if row["id"] == "Q030"}
        repeat = read_rows(DIR / "router" / "repeat" / "diagnostics.jsonl")
        self.assertEqual(len(repeat), 4)
        for case in repeat:
            arm = case["arm"].split("-")[0]
            self.assertEqual(case["prompt_sha256"], first[arm]["prompt_sha256"])
            self.assertNotIn("reused_from", case)
        self.assertEqual(
            first["links"]["paths"][: len(first["gold"]["paths"])],
            first["gold"]["paths"],
        )

    @requires_source
    def test_evidence_regeneration(self):
        for name in ["pilot", "legacy"]:
            folder = DIR / "evidence" / name
            meta = json.loads((folder / "report.json").read_text("utf-8"))
            r = release(meta["edition"])
            self.assertFalse(meta["worktree_changes"])
            self.assertEqual(meta["release"], r.release)
            self.assertEqual(
                meta["cases_sha256"],
                sha((FIXTURES / f"{name}.json").read_text("utf-8")),
            )
            self.assertEqual(
                meta["evidence_results_sha256"],
                sha((folder / "cases.jsonl").read_text("utf-8")),
            )
            cases = {c["id"]: c for c in load_cases(name)}
            by_variant = defaultdict(list)
            rows = read_rows(folder / "cases.jsonl")
            self.assertEqual(
                len(rows), len(cases) * len(ARMS) * len(CHANNELS) * len(CAPS)
            )
            unique = set()
            for row in rows:
                key = (row["channel"], row["budget"], row["arm"], row["id"])
                self.assertNotIn(key, unique)
                unique.add(key)
                self.assertLessEqual(row["tokens"], row["budget"])
                self.assertEqual(len(set(row["paths"])), len(row["paths"]))
                case = cases[row["id"]]
                cites = [r.citation(p) for p in row["paths"]]
                rendered = (
                    "\n".join(
                        [r.edition]
                        + [
                            f"[{n}] {path} | {c['text']}"
                            for n, (path, c) in enumerate(zip(row["paths"], cites), 1)
                        ]
                    )
                    if cites
                    else ""
                )
                self.assertEqual(row["context_sha256"], sha(rendered))
                evaluated = score(case, r, cites, row["status"])
                self.assertEqual(
                    row["complete_evidence"], evaluated["complete_evidence"]
                )
                if case["disposition"] != "answer":
                    self.assertEqual(
                        row["right_disposition"], evaluated["right_disposition"]
                    )
                row.update(expected=case["disposition"], stratum=case["stratum"])
                by_variant[f"{row['channel']}-{row['budget']}"].append(row)
            self.assertEqual(
                meta["results"], {k: report(v) for k, v in by_variant.items()}
            )

    @requires_source
    def test_live_prompt_receipts(self):
        for panel in ("pilot", "legacy"):
            cases = {case["id"]: case for case in load_cases(panel)}
            r = release(next(iter(cases.values()))["edition"])
            compact = read_rows(DIR / "evidence" / panel / "cases.jsonl")
            pool = {
                (x["id"], x["arm"]): x["paths"]
                for x in compact
                if x["channel"] == "cross" and x["budget"] == 512
            }
            rows = read_rows(DIR / "router" / panel / "diagnostics.jsonl")
            self.assertEqual(len(rows), len(PICKS[panel]) * 3)
            for row in rows:
                case = cases[row["id"]]
                paths = (
                    gold(case, r)
                    if row["arm"] == "gold"
                    else pool[(row["id"], row["arm"])]
                )
                self.assertEqual(row["paths"], paths)
                self.assertEqual(
                    row["prompt_sha256"],
                    sha(SYSTEM + "\0" + request_text(case, r, paths)),
                )
                self.assertRegex(row["answer_sha256"], r"^[a-f0-9]{64}$")

    def test_structured_output_rejection(self):
        r = release(REPO)
        case = load_cases("legacy")[0]
        paths = ["173/3", "173/3/a"]
        self.assertEqual(evaluate("", case, r, paths)["status"], "invalid_json")
        for ids in ([0], [True], [1.5], [3], ["1"], []):
            raw = json.dumps(
                {"status": "answer", "claims": [{"text": "t", "citations": ids}]}
            )
            self.assertEqual(
                evaluate(raw, case, r, paths)["status"], "invalid_citation"
            )
        for ids in ([1], [1, 2]):
            raw = json.dumps(
                {"status": "answer", "claims": [{"text": "t", "citations": ids}]}
            )
            self.assertEqual(
                evaluate(raw, case, r, paths)["complete_cited_set"], len(ids) == 2
            )
