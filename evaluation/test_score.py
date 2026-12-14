import tempfile
import unittest
from pathlib import Path
from .audit import inspect
from .score import BENCH, article, clean, compare, digest, issue_hits, load_run, needs, read, score, write

BENCHMARK = read(BENCH)
CASES = {q["id"]: q for q in BENCHMARK["cases"]}


class MetricTests(unittest.TestCase):
    def test_no_duplicate_prompts_and_pinned_cohort(self):
        self.assertEqual(len(CASES), 260)
        self.assertEqual(len({q["sha256"] for q in CASES.values()}), 260)
        self.assertTrue(all("query" not in q for q in CASES.values() if q["panel"] == "external"))

    def test_alternatives_and_conjunction(self):
        q = {"issues": [{"any_of": [["a", "b"], ["c"]]}, {"any_of": [["d"]]}]}
        self.assertEqual(issue_hits(q, {"a", "d"}), [False, True])
        self.assertEqual(issue_hits(q, {"c", "d"}), [True, True])

    def test_article_deduplication(self):
        q = {"article": "12"}
        self.assertEqual(score(q, {}, [{"article": x} for x in ["1", "1", "12"]])["rr"], .5)
        self.assertEqual(score(q, {}, [])["ok"], 0)
        row = dict(rank=["12/1"], **score(q, {}, [{"article": "12"}]))
        self.assertEqual((row["rank"], row["article_rank"]), (["12/1"], 1))

    def test_all_named_issues(self):
        gold = BENCHMARK["gold"]
        for q in CASES.values():
            if q.get("expected") == "answer":
                evidence = [dict(article=article(p), text=gold[p]["text"], path=p) for p in needs(q)]
                self.assertEqual(score(q, gold, evidence)["exact"], 1)
                self.assertEqual(score(q, gold, evidence)["ok"], 1)
                self.assertEqual(score(q, gold, [])["ok"], 0)
        self.assertNotEqual(clean("d)"), clean("đ)"))
        self.assertEqual(clean("Nội  dung :"), clean("Nội dung:"))

    def test_citation_bounds_and_wrong_edition(self):
        q, gold = CASES["N13"], BENCHMARK["gold"]
        data = dict(id="N13", arm="demo", text="[1] [9]", status="answer", seconds=0, raw={},
                    citations=[dict(citation_id="[1]", article_no="354", text=gold["354/4"]["older"])])
        result = inspect(q, gold, data, dict(flags="0000", note="test"))
        self.assertEqual((result["invalid"], result["cited_literal"]), (1, 0))

    def test_pairs_cluster_and_reproducibility(self):
        qs = [dict(id=i, family=i // 2) for i in range(4)]
        a = {i: dict(ok=int(i == 0)) for i in range(4)}
        b = {i: dict(ok=int(i > 1)) for i in range(4)}
        result = compare(qs, a, b, 3, 100)
        self.assertEqual(result, compare(qs, a, b, 3, 100))
        self.assertEqual((result["wins"], result["losses"], result["families"]), ([2, 3], [0], 2))

    def test_incomplete_or_duplicate_runs_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)
            write(path / "metadata.json", {"benchmark": digest(BENCH)})
            write(path / "catalog.json", {})
            row = '{"id":"N01","arm":"x","items":[]}\n'
            for count in [1, 2]:
                (path / "retrieval.jsonl").write_text(row * count)
                with self.assertRaises(ValueError):
                    load_run(path, BENCHMARK)

    def test_results_are_create_only(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "result"
            write(path, {})
            with self.assertRaises(FileExistsError):
                write(path, {})
