"""No external connections. Test response isolation, disallowed inputs and client mapping."""

import asyncio
import json
import os
import shutil
import subprocess
import sys
import unittest
from unittest.mock import patch

import httpx
import requests

from research.bridge import bind, check_mapping, render_excerpts
from research.query import Request, create_app, present
from research.router import call
from research.rubric import load_cases
from research.search import Search
from research.sources import REPO, VN
from research.tests.test_receipts import requires_source
from research.tests.test_search import release


def completion(indices, text="Nhận định thử nghiệm"):
    return json.dumps(
        {"status": "answer", "claims": [{"text": text, "citations": indices}]}
    )


def supports_typescript():
    if not shutil.which("node"):
        return False
    version = (
        subprocess.check_output(["node", "--version"], text=True)
        .strip()
        .removeprefix("v")
    )
    return tuple(map(int, version.split(".")[:2])) >= (22, 6)


class FailClosed(unittest.TestCase):
    def test_wrong_source_duplicate_source_and_bad_marker(self):
        r = release(REPO)
        a = r.citation("173/3")
        b = r.citation("173/3/a")
        for docs, payload, status in [
            ([{**a, "release": "0" * 64}], completion([1]), "invalid_source"),
            ([{**a, "text": "invalid"}], completion([1]), "invalid_source"),
            ([a, a], completion([1]), "duplicate_source"),
            ([a, b], completion([2]), "missing_parent"),
            ([a, b], completion([3]), "invalid_citation"),
            ([a, b], completion([1], "Lỗi [2]"), "inline_markup"),
            ([a, b], "{", "invalid_json"),
            ([a, b], "", "provider_failure"),
            ([], completion([1]), "invalid_citation"),
        ]:
            with self.subTest(status=status):
                row = bind(r, "fixture", docs, payload, "test")
                self.assertEqual(row["status"], status)
                self.assertFalse(row["success"] or row["citations"] or row["answer"])

    def test_excerpt_view_uses_source_order_and_exact_text(self):
        r = release(REPO)
        docs = [r.citation(p) for p in ("173/3", "173/3/a")]
        response = bind(r, "fixture", docs, completion([2, 1], "model wording"), "test")
        rendered = render_excerpts(response, r)
        self.assertNotIn("model wording", rendered["answer"])
        self.assertEqual(
            [c["id"] for c in rendered["citations"]], [c["id"] for c in docs]
        )
        self.assertLess(
            rendered["answer"].index(docs[0]["text"]),
            rendered["answer"].index(docs[1]["text"]),
        )
        self.assertEqual(response["citations"][0]["point_no"], "a")
        response["citations"][1]["text"] = "unverified"
        with self.assertRaises(ValueError):
            render_excerpts(response, r)

    def test_provider_error_never_echoes_upstream_body(self):
        with (
            patch.object(sys, "path", ["backend", *sys.path]),
            patch.dict(
                os.environ,
                {
                    "NINE_ROUTER_ENDPOINT": "http://127.0.0.1",
                    "NINE_ROUTER_API_KEY": "isolated-fixture",
                },
            ),
        ):
            from app.services.llm_service import answer_mod

            for error in (
                requests.Timeout("sensitive"),
                RuntimeError("API error 503: sensitive"),
            ):
                with patch.object(
                    answer_mod, "call_openai_chat", side_effect=error
                ) as send:
                    text, info = call("test", "system", "question")
                    send.assert_called_once()
                    self.assertEqual(text, "")
                    self.assertNotIn("sensitive", str(info))
                    self.assertNotIn("isolated-fixture", str(info))
                    self.assertEqual(info["error"], type(error).__name__)

    @unittest.skipUnless(
        supports_typescript(), "Requires Node supporting --experimental-strip-types"
    )
    def test_rebased_markers_and_client(self):
        r = release(REPO)
        docs = [r.citation(p) for p in ("173#heading", "173/3", "173/3/a")]
        good = bind(r, "fixture", docs, completion([3, 2, 2]), "test")
        self.assertEqual(good["status"], "answer")
        self.assertTrue(good["answer"].endswith("[1] [2]"))
        self.assertEqual(
            [c["id"] for c in good["citations"]], [docs[2]["id"], docs[1]["id"]]
        )
        bad = bind(r, "fixture", docs, "", "test")
        abstain = bind(
            r, "fixture", docs, '{"status":"insufficient","claims":[]}', "test"
        )
        self.assertEqual(
            check_mapping([good, bad, abstain]),
            {"responses": 3, "citations": 2, "markers": 2},
        )


@requires_source
class Isolation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
        try:
            cls.engine = Search(release(VN))
        except (FileNotFoundError, OSError) as exc:
            raise unittest.SkipTest("Pinned tokenizer not installed") from exc

    def test_temporal_and_wrong_instrument(self):
        for q in [
            "Điều 22 vào 10/11/2025",
            "Điều 22 vào 2025-11-10",
            "Điều 22 có hiệu lực từ 2026 không?",
            "Điều 22 hiện tại thế nào?",
        ]:
            self.assertEqual(
                present(self.engine, Request(query=q))["status"], "clarify"
            )
        for previous in [
            "Điều 22 vào 10/11/2025",
            "Điều 22 Luật Đất đai",
            "Điều 22 năm 2025",
            "Điều 22 và Điều 23",
        ]:
            self.assertEqual(
                present(self.engine, Request(query="Còn khoản 2?", previous=previous))[
                    "status"
                ],
                "clarify",
            )
        for c in load_cases("pilot"):
            if c["disposition"] != "answer":
                request = Request(
                    query=c["query"], previous=next(iter(c["prior"]), None)
                )
                self.assertEqual(
                    present(self.engine, request)["status"], c["disposition"], c["id"]
                )

    def test_no_persisted_history_or_cross_release_inheritance(self):
        async def exercise():
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=create_app(self.engine)),
                base_url="http://test",
            ) as client:

                async def send(**payload):
                    return await client.post(
                        "/research/evidence", json={"query": "Còn khoản 2?", **payload}
                    )

                batch = await asyncio.gather(
                    send(
                        previous="Điều 22", previous_release=self.engine.release.release
                    ),
                    send(previous="Điều 23"),
                    send(),
                    send(previous="Điều 22", previous_release=release(REPO).release),
                )
                values = [row.json() for row in batch]
                self.assertEqual(
                    [r["status"] for r in values],
                    ["evidence", "evidence", "clarify", "clarify"],
                )
                for r, article in zip(values[:2], ["22", "23"]):
                    self.assertEqual(
                        {c["article_no"] for c in r["citations"]}, {article}
                    )
                    self.assertTrue(
                        all(
                            c["source_url"].startswith("https://")
                            for c in r["citations"]
                        )
                    )
                self.assertEqual((await send()).json()["status"], "clarify")
                self.assertEqual((await send(conversation_id="x")).status_code, 422)
                self.assertEqual(len({r["request_id"] for r in values}), 4)
                if supports_typescript():
                    self.assertEqual(check_mapping(values)["responses"], 4)

        asyncio.run(exercise())
