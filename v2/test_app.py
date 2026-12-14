"""Offline product checks. No provider, external corpus or real chat history."""

import asyncio
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx

from research.sources import VN

from .evidence import Library

sys.path.insert(0, str(Path("backend").resolve()))
from .answers import Answer, answer
from .api import History, Request, create_app


def completion(ids, text="Đoạn được yêu cầu"):
    return json.dumps(
        {"status": "answer", "claims": [{"text": text, "citations": ids}]}
    )


class AppTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
        cls.lib = Library(dense=False)

    def test_locators_and_scope(self):
        lib = self.lib
        self.assertEqual(
            lib.lookup("Tội trộm cắp tài sản ở điều nào?").paths, ["173#heading"]
        )
        self.assertEqual(
            lib.lookup("Trích điểm đ khoản 2 Điều 174").paths,
            ["174#heading", "174/2", "174/2/đ"],
        )
        self.assertEqual(
            lib.lookup("Còn khoản 2?", previous="22").paths, ["22#heading", "22/2"]
        )
        self.assertEqual(lib.lookup("Điều 173").paths, lib.articles["173"])
        self.assertIn("66/1#tail", lib.lookup("Khoản 1 Điều 66").paths)
        for text, status in [
            ("Khoản 1 Điều 90", "unavailable"),
            ("Điều 999", "unavailable"),
            ("Điều 292", "repeal"),
            ("Điểm g khoản 2 Điều 174", "repeal"),
            ("Tội trộm cắp tài sản ở Điều 168?", "clarify"),
            ("Còn khoản 2?", "clarify"),
            ("Điều 22 có hiệu lực ngày 12/10/2025 không?", "clarify"),
            ("Điều 22 của Bộ luật Dân sự", "out_of_scope"),
            ("Điều 1 và 2", "clarify"),
            ("Diem d khoan 2 Dieu 174", "clarify"),
        ]:
            with self.subTest(text=text):
                self.assertEqual(lib.lookup(text).status, status)

    def test_controlled_links(self):
        question = "Giải thích Điều 59 và hai khoản được dẫn chiếu."
        plain = self.lib.lookup(question, "text")
        linked = self.lib.lookup(question)
        self.assertEqual(plain.seeds, linked.seeds)
        self.assertEqual(plain.promoted, [])
        self.assertEqual(linked.promoted, ["54/1", "54/2"])
        self.assertEqual(self.lib.lookup(question, "links"), linked)
        self.assertTrue(linked.tokens <= 1024)
        self.assertEqual(self.lib.lookup("Giải thích Điều 59").mode, "links")

    def test_response_planning(self):
        for q in ["Điều 173 quy định gì?", "Trích và giải thích khoản 1 Điều 168"]:
            self.assertEqual(self.lib.lookup(q).purpose, "explain")
        self.assertEqual(self.lib.lookup("Trích khoản 1 Điều 168").status, "quote")
        self.assertEqual(self.lib.lookup("Điều 173").status, "quote")
        self.assertEqual(
            self.lib.lookup("Điều 59 quy định gì?", "text").paths, ["59#heading", "59"]
        )
        for q in [
            "So sánh Điều 168 và 173",
            "Phân biệt tội cướp tài sản và tội trộm cắp tài sản",
        ]:
            e = self.lib.lookup(q)
            self.assertEqual(e.purpose, "compare")
            self.assertTrue({"168/1", "173/1"} <= set(e.paths))
            self.assertEqual(
                {k.split("#")[0].split("/")[0] for k in e.paths}, {"168", "173"}
            )

    def compose_claims(self, q, claims):
        e = self.lib.lookup(q)
        req = Request(query=q, provider="9router", model="test")
        data = {
            "status": "answer",
            "claims": [
                {
                    "section": section,
                    "text": text,
                    "citations": [e.paths.index(p) + 1 for p in paths],
                }
                for section, text, paths in claims
            ],
        }
        return answer(self.lib, e, req, complete=lambda *_: json.dumps(data))

    def test_comparison_and_markers(self):
        q = "So sánh Điều 22 và Điều 23"
        rows = [
            ("compare", "Phòng vệ chính đáng.", ["22/1"]),
            ("compare", "Tình thế cấp thiết.", ["23/1"]),
        ]
        self.assertFalse(self.compose_claims(q, rows[:1]).generated)
        result = self.compose_claims(
            q, [("answer", "Đối chiếu hai quy định.", ["23/1", "22/1"]), *rows]
        )
        self.assertTrue(result.generated)
        self.assertIn(
            "| **Điều 22, khoản 1** | Phòng vệ chính đáng. [2] |", result.text
        )
        self.assertEqual([c["article_no"] for c in result.citations], ["23", "22"])
        self.assertTrue(all(self.lib.source.verify(c) for c in result.citations))
        q = "So sánh khoản 1 và khoản 2 Điều 22"
        self.assertFalse(self.compose_claims(q, rows[:1]).generated)

    def test_references_and_quotes(self):
        q = "Giải thích Điều 59 và các khoản được dẫn chiếu"
        rows = [
            ("answer", "Điều 59 dẫn chiếu Điều 54.", ["59"]),
            ("links", "Khoản 1 Điều 54.", ["59", "54/1"]),
            ("links", "Khoản 2 Điều 54.", ["59", "54/2"]),
        ]
        self.assertFalse(self.compose_claims(q, rows[:2]).generated)
        result = self.compose_claims(q, rows)
        self.assertIn("- Khoản 2 Điều 54. [1] [3]", result.text)
        result = self.compose_claims(
            "Trích và giải thích khoản 1 Điều 168",
            [("analysis", "Diễn giải.", ["168/1"])],
        )
        self.assertIn("### Cách hiểu", result.text)
        self.assertIn("> [1] " + self.lib.source.citation("168/1")["text"], result.text)
        self.assertEqual(len(result.citations), 1)

    def test_formatting_cannot_bypass_binding(self):
        q = "Giải thích khoản 1 Điều 168"
        for section, text in [
            ("invented", "Nội dung"),
            ("rule", "Điều 999"),
            ("rule", "Dieu 10"),
            ("rule", "“không có căn cứ”"),
            ("conditions", "03 tháng"),
            ("rule", "khoản 10"),
            ("answer", "[2]"),
            ("analysis", "<em>"),
            ("links", "https://example.org"),
        ]:
            with self.subTest(text=text):
                self.assertFalse(
                    self.compose_claims(q, [(section, text, ["168/1"])]).generated
                )
        escaped = self.compose_claims(
            q, [("rule", "### Mục | **đậm**\n# Tiếp", ["168/1"])]
        )
        self.assertIn(r"\### Mục \| \*\*đậm\*\* # Tiếp", escaped.text)
        self.assertFalse(
            self.compose_claims(
                "Giải thích khoản 2 Điều 173", [("conditions", "Điểm a.", ["173/2/a"])]
            ).generated
        )

    def test_output_budget_and_prompt(self):
        from .answers import generate

        q = "So sánh Điều 22 và 23"
        evidence = self.lib.lookup(q)
        with patch(
            "v2.answers.answer_mod.call_openai_chat", return_value=("{}", {})
        ) as adapter:
            for options, expected in [({}, 3072), ({"max_tokens": 500}, 500)]:
                req = Request(query=q, provider="9router", model="test", **options)
                generate(evidence, self.lib.source, req)
                call = adapter.call_args.kwargs
                self.assertEqual(call["max_tokens"], expected)
                self.assertIn("compare", call["system_prompt"])
                self.assertIn("22/1", call["prompt"])
                self.assertIn("23/1", call["prompt"])
        self.assertEqual(
            self.lib.lookup("Khoản 1 Điều 168 quy định mức phạt tù bao lâu?").purpose,
            "direct",
        )

    def test_model_contract(self):
        prompt = "Khoản 1 Điều 168 bị xử lý thế nào?"
        e = self.lib.lookup(prompt)
        req = Request(query=prompt, provider="9router", model="test")
        self.assertEqual(e.paths[1], "168/1")
        for raw in [
            completion([2], "999 năm"),
            completion([2], "Điều 999"),
            completion([1]),
            completion([True]),
            completion([2], "Xem [9]"),
            "invalid",
            None,
        ]:
            result = answer(self.lib, e, req, complete=lambda *_, v=raw: v)
            self.assertEqual(result.status, "excerpts")
            self.assertNotIn("999", result.text)
            self.assertTrue(all(self.lib.source.verify(c) for c in result.citations))
        result = answer(self.lib, e, req, complete=lambda *_: completion([2]))
        self.assertTrue(result.generated)
        self.assertEqual(len(result.citations), 1)
        self.assertEqual(result.citations[0]["clause_no"], "1")
        self.assertEqual(result.citations[0]["citation_id"], "[1]")
        abstain = answer(
            self.lib,
            e,
            req,
            complete=lambda *_: '{"status":"insufficient","claims":[]}',
        )
        self.assertEqual(abstain.status, "insufficient")
        self.assertFalse(abstain.citations)
        with patch(
            "v2.answers.answer_mod.call_openai_chat",
            side_effect=RuntimeError("SENSITIVE"),
        ):
            response = answer(self.lib, e, req)
            self.assertEqual(response.status, "excerpts")
            self.assertNotIn("SENSITIVE", response.text)

    def test_history_commit_checks(self):
        with tempfile.TemporaryDirectory() as tmp:
            history = History(Path(tmp) / "test.db")
            q = Request(query="Điều 22")
            a = Answer("test", "mock", [])
            q.conversation_id = history.save(q, a, None, {})
            from fastapi import HTTPException

            with self.assertRaises(HTTPException) as exc:
                history.save(q, a, None, {})
            self.assertEqual(exc.exception.status_code, 409)
            self.assertEqual(
                len(history.get_conversation(q.conversation_id)["messages"]), 2
            )
            self.assertTrue(history.delete_conversation(q.conversation_id))
            with self.assertRaises(HTTPException):
                history.save(q, a, None, {})

    def test_chat_crud(self):
        async def exercise(app):
            async with (
                app.router.lifespan_context(app),
                httpx.AsyncClient(
                    transport=httpx.ASGITransport(app=app), base_url="http://test/api/"
                ) as client,
            ):

                async def post(query, **fields):
                    return await client.post(
                        "chat", json={"query": query, "provider": "local", **fields}
                    )

                health = (await client.get("health")).json()
                self.assertEqual(health["edition"], VN)
                first = (await post("Điều 22")).json()
                cid = first["conversation_id"]
                self.assertNotIn("retrieval", first)
                second = (await post("Còn khoản 2?", conversation_id=cid)).json()
                self.assertEqual(second["status"], "quote")
                self.assertEqual(second["citations"][-1]["article_no"], "22")
                self.assertEqual(
                    (await post("Còn khoản 2?")).json()["status"], "clarify"
                )
                data = (await client.get("conversations/" + cid)).json()
                self.assertEqual(
                    data["messages"][-1]["citation_map"], second["citations"]
                )
                self.assertTrue(
                    all(self.lib.source.verify(c) for c in second["citations"])
                )
                self.assertEqual((await post(" ")).status_code, 422)
                self.assertEqual(
                    (await post("query", model="unknown")).status_code, 422
                )
                self.assertEqual(
                    (await client.delete("conversations/" + cid)).status_code, 204
                )
                self.assertEqual(
                    (await post("Điều 22", conversation_id=cid)).status_code, 404
                )
                self.assertEqual(len((await client.get("conversations")).json()), 1)

        with (
            tempfile.TemporaryDirectory() as tmp,
            patch("v2.api.available_models", return_value={}),
        ):
            asyncio.run(exercise(create_app(self.lib, Path(tmp) / "test.db")))
