import unittest
from collections import Counter

from research.baseline import QUESTIONS, read_rows
from research.corpus import publish
from research.release import REPO, VN, Release, pin
from research.rubric import load_cases, score, validate_cases
from research.sources import AMENDMENT, CODE, ROOT, SOURCE


class RubricTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (ROOT / "corpora" / REPO / pin(REPO)).is_dir():
            publish(REPO)
        cls.repo = Release(REPO)
        cls.legacy = load_cases("legacy")
        cls.case = next(c for c in cls.legacy if c["id"] == "Q030")

    def result(self, paths, disposition="answer"):
        return score(
            self.case, self.repo, [self.repo.citation(p) for p in paths], disposition
        )

    def test_legacy_queries(self):
        questions = {q["id"]: q["query"] for q in read_rows(QUESTIONS)}
        validate_cases(self.repo, self.legacy)
        for c in self.legacy:
            self.assertEqual(c["query"], questions[c["id"]])

    def test_partial_support_and_repetition(self):
        self.assertFalse(
            self.result(["59#heading", "54/1", "54/2"])["complete_evidence"]
        )
        self.assertFalse(self.result(["59", "54/1", "54/1"])["complete_evidence"])
        self.assertTrue(self.result(["59", "54/1", "54/2"])["complete_evidence"])
        self.assertFalse(
            self.result(["59", "54/1", "54/2"], "clarify")["right_disposition"]
        )

    def test_accept_alternatives_without_mixing_them(self):
        case = {
            **self.case,
            "issues": [{"claim": "test", "any_of": [["59", "54/1"], ["15", "16"]]}],
        }

        def probe(paths):
            return score(
                case, self.repo, [self.repo.citation(k) for k in paths], "answer"
            )["complete_evidence"]

        self.assertTrue(probe(["15", "16"]))
        self.assertTrue(probe(["54/1", "59"]))
        self.assertFalse(probe(["59", "16"]))

    def test_no_free_credit_for_clarifications(self):
        case = {**self.case, "issues": [], "disposition": "clarify"}
        result = score(case, self.repo, [], "clarify")
        self.assertIsNone(result["complete_evidence"])
        self.assertTrue(result["right_disposition"])

    @unittest.skipUnless(
        all((SOURCE / s.name).exists() for s in (CODE, AMENDMENT)),
        "Pinned PDFs required",
    )
    def test_pilot_and_cross_edition(self):
        if not (ROOT / "corpora" / VN / pin(VN)).is_dir():
            publish(VN)
        r = Release(VN)
        cases = load_cases("pilot")
        validate_cases(r, cases)
        self.assertEqual(len(cases), 36)
        self.assertEqual(set(Counter(x["stratum"] for x in cases).values()), {6})
        with self.assertRaises(ValueError):
            validate_cases(r, self.legacy)
        cites = [self.repo.citation(k) for k in ("59", "54/1", "54/2")]
        result = score(self.case, self.repo, cites + [r.citation("59")], "answer")
        self.assertFalse(result["complete_evidence"])
        self.assertEqual(result["invalid_citations"], 1)
