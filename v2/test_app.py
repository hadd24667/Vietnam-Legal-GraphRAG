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
        self.assertEqual(self.lib.lookup("Giải thích Điều 59").mode, "text")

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
