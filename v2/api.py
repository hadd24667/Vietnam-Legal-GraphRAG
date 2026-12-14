"""Local V2 API. No graph server or legacy history database is opened."""

import json
import os
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from app.schemas import (
    ChatRequest,
    ConversationCreateRequest,
    ConversationDetail,
    ConversationSummary,
)
from app.services.chat_history_service import (
    ChatHistoryService,
    make_title_from_query,
    now_iso,
)
from app.services.llm_service import available_models
from fastapi import FastAPI, HTTPException, Response
from pydantic import Field

from .answers import answer
from .evidence import Library


class Request(ChatRequest):
    query: str = Field(min_length=1, max_length=1500)
    max_tokens: int = Field(default=1024, ge=100, le=4096)
    retrieval: Literal["auto", "text", "links"] = "auto"


class History(ChatHistoryService):
    def context(self, cid, release):
        if not cid:
            return None, None
        if not self.get_conversation_metadata(cid):
            raise HTTPException(404, "Không tìm thấy cuộc trò chuyện.")
        with self._connect() as conn:
            last = conn.execute(
                "SELECT id,citation_map_json FROM messages WHERE conversation_id=? ORDER BY rowid DESC LIMIT 1",
                (cid,),
            ).fetchone()
        if not last:
            return None, None
        refs = json.loads(last["citation_map_json"] or "[]")
        articles = {
            c["article_no"]
            for c in refs
            if c.get("release") == release and c.get("article_no")
        }
        return last["id"], next(iter(articles)) if len(articles) == 1 else None

    def save(self, request, answer, previous, trace):
        cid = request.conversation_id or uuid.uuid4().hex
        timestamp = now_iso()
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            if request.conversation_id:
                last = conn.execute(
                    "SELECT id FROM messages WHERE conversation_id=? ORDER BY rowid DESC LIMIT 1",
                    (cid,),
                ).fetchone()
                if (last[0] if last else None) != previous:
                    raise HTTPException(409, "Cuộc trò chuyện đã thay đổi. Hãy mở lại.")
                if not conn.execute(
                    "UPDATE conversations SET updated_at=? WHERE id=?", (timestamp, cid)
                ).rowcount:
                    raise HTTPException(404, "Cuộc trò chuyện đã bị xóa.")
            else:
                conn.execute(
                    "INSERT INTO conversations VALUES(?,?,?,?)",
                    (cid, make_title_from_query(request.query), timestamp, timestamp),
                )
            conn.executemany(
                """INSERT INTO messages
                (id,conversation_id,role,content,provider,model,citation_map_json,debug_json,created_at)
                VALUES (?,?,?,?,?,?,?,?,?)""",
                [
                    (
                        uuid.uuid4().hex,
                        cid,
                        "user",
                        request.query,
                        None,
                        None,
                        None,
                        None,
                        timestamp,
                    ),
                    (
                        uuid.uuid4().hex,
                        cid,
                        "assistant",
                        answer.text,
                        request.provider,
                        request.model,
                        json.dumps(answer.citations, ensure_ascii=False),
                        json.dumps(trace),
                        timestamp,
                    ),
                ],
            )
        return cid


def models():
    # Always allow source-only use, including on a machine with no provider.
    return {**available_models(), "local": ["Trích đoạn nguyên văn"]}


def create_app(library=None, db=None):
    @asynccontextmanager
    async def lifespan(app):
        app.state.library = library or Library(
            dense=os.getenv("V2_SEARCH", "weighted") != "bm25"
        )
        app.state.history = History(
            Path(db or os.getenv("V2_HISTORY_DB", "data/runtime/v2/history.sqlite3"))
        )
        yield
        del app.state.library

    app = FastAPI(title="BLHS Legal GraphRAG V2", version="2.0.0", lifespan=lifespan)
    catalog = None

    def providers(refresh=False):
        nonlocal catalog
        if refresh or catalog is None:
            catalog = models()
        return catalog

    @app.get("/api/health")
    def health():
        lib = app.state.library
        return {
            "version": "2.0.0",
            "status": "ok",
            "edition": lib.source.edition,
            "release": lib.source.release,
            "channel": lib.channel,
        }

    @app.get("/api/models")
    def get_models():
        return {"providers": providers(refresh=True)}

    @app.get("/api/conversations", response_model=list[ConversationSummary])
    def history():
        return app.state.history.list_conversations()

    @app.post("/api/conversations", response_model=ConversationSummary)
    def new(item: ConversationCreateRequest | None = None):
        return app.state.history.create_conversation(item.title if item else None)

    @app.get("/api/conversations/{cid}", response_model=ConversationDetail)
    def read(cid: str):
        record = app.state.history.get_conversation(cid)
        if record is None:
            raise HTTPException(404, "Không tìm thấy cuộc trò chuyện.")
        return record

    @app.delete("/api/conversations/{cid}", status_code=204)
    def delete(cid: str):
        if not app.state.history.delete_conversation(cid):
            raise HTTPException(404, "Không tìm thấy cuộc trò chuyện.")
        return Response(status_code=204)

    @app.post("/api/chat")
    def chat(request: Request):
        request.query = request.query.strip()
        if not request.query or request.stream:
            raise HTTPException(422, "Cần câu hỏi và chế độ trả lời không phân luồng.")
        choices = providers()
        request.provider = request.provider or next(iter(choices))
        allowed = choices.get(request.provider, [])
        if not allowed or (request.model and request.model not in allowed):
            raise HTTPException(422, "Vui lòng chọn lại mô hình.")
        request.model = request.model or allowed[0]
        lib = app.state.library
        store = app.state.history
        previous, article = store.context(request.conversation_id, lib.source.release)
        start = time.perf_counter()
        evidence = lib.lookup(request.query, request.retrieval, article)
        found = time.perf_counter()
        result = answer(lib, evidence, request)
        trace = {
            "channel": lib.channel,
            "policy": request.retrieval,
            "intent": evidence.purpose
            if evidence.status == "search"
            else evidence.status,
            "arm": evidence.mode,
            "release": lib.source.release,
            "status": result.status,
            "seeds": evidence.seeds,
            "promoted": evidence.promoted,
            "tokens": evidence.tokens,
            "paths": evidence.paths,
            "generated": result.generated,
            "provider_attempted": evidence.status == "search"
            and request.provider != "local",
            "retrieval_ms": round((found - start) * 1000, 2),
            "answer_ms": round((time.perf_counter() - found) * 1000, 2),
        }
        cid = store.save(request, result, previous, trace)
        reply = {
            "success": True,
            "request_id": uuid.uuid4().hex,
            "conversation_id": cid,
            "query": request.query,
            "answer": result.text,
            "status": result.status,
            "citations": result.citations,
            "citation_map": result.citations,
            "provider": request.provider,
            "model": request.model,
            "edition": lib.source.edition,
            "release": lib.source.release,
        }
        if request.debug:
            reply["retrieval"] = trace
        return reply

    return app
