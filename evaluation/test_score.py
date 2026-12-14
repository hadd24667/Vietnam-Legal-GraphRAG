import json
import shutil
import tempfile
import unittest
from pathlib import Path
from .audit import compare_reviews, inspect
from .attribution import breakdown
from .score import BENCH, ROOT, article, clean, compare, digest, issue_hits, load_run, needs, read, rows, score, write

BENCHMARK = read(BENCH)
CASES = {q["id"]: q for q in BENCHMARK["cases"]}
RUN = ROOT / "runs/dec14"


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

    def test_archived_gain_partitions(self):
        data = breakdown(RUN)
        summary = read(RUN / "scores/summary.json")
        external = data["external"]
        self.assertEqual(len(external["gain in first four"]), 29)
        self.assertEqual(len(external["gain in fifth seed"]), 4)
        self.assertEqual(len(external["gain outside five seeds"]), 4)
        self.assertEqual(len(external["first-ranked article dropped"]), 19)
        self.assertCountEqual([k for label, ids in external.items() if label.startswith("gain") for k in ids],
                              summary["external"]["pairs"]["v1→v21"]["wins"])
        for panel, groups in data["full evidence gains"].items():
            ids = [key for group in groups.values() for key in group]
            self.assertCountEqual(ids, summary[panel]["pairs"]["v1→v21"]["wins"])

    def test_future_retrieval_comparison(self):
        # Replay only the historical Atlas arm under a new ID in a disposable directory.
        source = RUN / "ir"
        with tempfile.TemporaryDirectory() as folder:
            dest = Path(folder)
            shutil.copyfile(source / "catalog.json", dest / "catalog.json")
            write(dest / "metadata.json", {"benchmark": digest(BENCH)})
            items = [dict(r, arm="repeat") for r in rows(source / "retrieval.jsonl") if r["arm"] == "v21"]
            (dest / "retrieval.jsonl").write_text("".join(json.dumps(r) + "\n" for r in items), "utf8")
            repeat = load_run(dest, BENCHMARK)["repeat"]
            original = load_run(source, BENCHMARK, ["v21"])["v21"]
            cases = [q for q in CASES.values() if q["panel"] == "external"]
            result = compare(cases, original, repeat, 1, 50)
            self.assertEqual((result["wins"], result["losses"], result["delta"]), ([], [], 0))
            (dest / "metadata.json").write_text('{"benchmark":"changed"}')
            with self.assertRaisesRegex(ValueError, "digest"):
                load_run(dest, BENCHMARK)

    def test_future_review_comparison(self):
        source = RUN / "qa"
        with tempfile.TemporaryDirectory() as folder:
            dest = Path(folder)
            write(dest / "metadata.json", {"benchmark": digest(BENCH)})
            answers = [dict(r, arm="repeat") for r in rows(source / "answers.jsonl") if r["arm"] == "v21"]
            path = dest / "answers.jsonl"
            path.write_text("".join(json.dumps(r) + "\n" for r in reversed(answers)), "utf8")
            original = read(source / "review.json")
            review = {r["id"]: {"repeat": original[r["id"]]["v21"]} for r in answers}
            write(dest / "review.json", dict(review, answers_sha256=digest(path)))
            repeat = compare_reviews(dest, "v21")["comparisons"]["repeat"]
            self.assertEqual(repeat["strict"], dict(n=14, baseline=7, candidate=7, wins=[], losses=[]))
            self.assertEqual(repeat["safe"]["n"], 2)
            self.assertFalse((dest / "audit.json").exists())
            path.write_text(path.read_text("utf8").rstrip(), "utf8")
            with self.assertRaisesRegex(ValueError, "Review"):
                compare_reviews(dest, "v1")
