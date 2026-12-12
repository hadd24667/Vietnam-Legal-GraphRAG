import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from research import sources
from research.corpus import parse, publish, validate
from research.release import Release, pin
from research.sources import AMENDMENT, CODE, REPO, SNAPSHOT, VN, digest


class ParserGuards(unittest.TestCase):
    def test_reject_discontinuous_and_duplicate_paths(self):
        for lines in [
            ["Điều 1. Test", "a) no parent"],
            ["Điều 1. Test", "2. missing predecessor"],
            ["Điều 1. Test", "1. test", "a) test", "a) repeat"],
            ["Điều 1. Test", "Điều 1. Test"],
            ["Điều 1. Test", "1.no space"],
            ["Điều 1. Test", "1. test", "a) test", "unclassified"],
            ["stray text"],
        ]:
            with self.subTest(lines=lines), self.assertRaises(ValueError):
                parse(REPO, [{"text": t} for t in lines])

    def test_no_guess_for_unknown_pdf_or_edition(self):
        with self.assertRaises(ValueError):
            pin("latest")
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(sources, "SOURCE", Path(tmp)),
        ):
            (Path(tmp) / CODE.name).write_bytes(b"<html>")
            with self.assertRaises(ValueError):
                CODE.get(download=True)


class BuildChecks:
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.root = Path(tmp.name)
        with patch("research.corpus.ROOT", cls.root):
            cls.folder = publish(cls.edition)
            if cls.folder.name != pin(cls.edition):
                raise ValueError("Unexpected release")
            cls.r = Release(cls.edition, cls.root)

    def test_all_quotes_and_locators(self):
        r = self.r
        cites = [r.citation(key) for key in r.spans]
        self.assertTrue(all(r.verify(c) for c in cites))
        self.assertEqual(len(cites), len({c["id"] for c in cites}))
        self.assertEqual("\n".join(c["text"] for c in cites), r.text)
        self.assertEqual(digest(r.text.encode()), r.manifest["normalized_sha256"])

    def test_tampering(self):
        r = self.r
        c = r.citation("174/2/đ")
        self.assertNotEqual(c["text"], r.citation("174/2/d")["text"])
        for name, value in [
            ("text", c["text"] + "!"),
            ("id", REPO + ":174/2/d"),
            ("release", "other"),
            ("start", 0),
            ("sha256", "wrong"),
        ]:
            self.assertFalse(r.verify({**c, name: value}))
        self.assertFalse(r.verify({}))
        path = self.folder / "text.txt"
        original = path.read_bytes()
        try:
            path.write_bytes(original[:-1])
            with self.assertRaises(ValueError):
                Release(self.edition, self.root)
        finally:
            path.write_bytes(original)

    def test_boundaries(self):
        r = self.r
        self.assertNotIn("Phần thứ", r.citation("425")["text"])
        self.assertNotIn("Phần thứ", r.citation("426")["text"])
        for key in ("66/1", "70/2", "71/2"):
            self.assertTrue(r.citation(key + "#tail")["text"].startswith("Trường hợp"))
        self.assertIn("Khoan hồng", r.citation("3/1/d")["text"])
        self.assertIn("khoản 1 và khoản 2 Điều 54", r.citation("59")["text"])
        self.assertIn(
            "200.000.000 đồng đến dưới 500.000.000 đồng", r.citation("173/3/a")["text"]
        )


class SnapshotTests(BuildChecks, unittest.TestCase):
    edition = REPO

    def test_recovery(self):
        r = self.r
        self.assertEqual(r.text, SNAPSHOT.read_text("utf-8"))
        self.assertNotIn("Phần thứ", r.citation("107/2")["text"])
        self.assertNotIn("đã được Quốc hội", r.citation("426")["text"])
        self.assertEqual(r.spans["@closing"]["kind"], "attestation")
        self.assertEqual(r.manifest["kinds"]["point"], 2942)
        for kind, n in [("lead", 12), ("body", 44)]:
            paths = r.manifest["recovered"][kind]
            self.assertEqual(len(paths), n)
            for key in paths:
                self.assertEqual(r.spans[key]["kind"], kind)
                self.assertNotEqual(
                    r.citation(key)["text"], r.citation(key + "#heading")["text"]
                )
        for key in ("243/3/c", "278/2/đ", "397/2/d", "256a#heading"):
            with self.assertRaises(KeyError):
                r.citation(key)


@unittest.skipUnless(
    all((sources.SOURCE / s.name).exists() for s in (CODE, AMENDMENT)),
    "Fetch pinned PDFs with python -m research.corpus vbhn-135-2025 --fetch",
)
class ConsolidationTests(BuildChecks, unittest.TestCase):
    edition = VN

    def test_layout_fixtures(self):
        r = self.r
        self.assertEqual(r.manifest["kinds"]["heading"], 410)
        self.assertEqual(r.citation("194#heading")["pages"], [92, 92])
        self.assertEqual(r.citation("317#heading")["pages"], [218, 218])
        self.assertIn("Chương XXV\n", r.text)
        self.assertEqual((r.text.count("²"), r.text.count("³")), (68, 120))
        self.assertEqual(r.citation("173/2")["notes"], [95])
        self.assertNotIn("95", r.citation("173/2")["text"])
        self.assertEqual(r.citation("256a#heading")["pages"], [165, 165])
        self.assertEqual(r.citation("426")["notes"], [401])
        self.assertEqual(r.citation("426")["pages"], [277, 277])
        self.assertEqual(len(r.manifest["amendment_checks"]), 2)
        self.assertNotIn("90#heading", r.spans)
        for p in ("292#heading", "174/2/g"):
            self.assertTrue(r.spans[p]["repeal_marker"])
        self.assertNotIn("292/1", r.spans)

    def test_detect_lost_characters_and_duplicate_assignment(self):
        def rows(filename):
            return [
                json.loads(x)
                for x in (self.folder / filename).read_text("utf8").splitlines()
            ]

        blocks = rows("blocks.jsonl")
        ledger = rows("ledger.jsonl")
        spans = list(self.r.spans.values())
        for bad in ("fragment", "character", "page"):
            b = copy.deepcopy(blocks)
            if bad == "fragment":
                b[1]["fragments"] += b[0]["fragments"]
            elif bad == "character":
                b[1]["text"] = b[1]["text"][:-1]
            else:
                b[1]["page"] = 8
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                validate(VN, b, ledger, self.r.text, spans)
