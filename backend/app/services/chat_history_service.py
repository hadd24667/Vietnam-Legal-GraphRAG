# -*- coding: utf-8 -*-
"""SQLite-backed chat history for demo conversations."""

from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from app.config import settings
from app.utils.paths import project_path


def now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def make_title_from_query(query: str, max_chars: int = 56) -> str:
    title = " ".join((query or "").split()).strip()
    if not title:
        return "Cuộc trò chuyện mới"
    if len(title) <= max_chars:
        return title
    return title[: max_chars - 1].rstrip() + "…"


class ChatHistoryService:
    """Small SQLite persistence layer for conversations and messages."""

    def __init__(self, db_path: Path | None = None) -> None:
        self.db_path = project_path(db_path or settings.CHAT_HISTORY_DB)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=30)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def init_db(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS conversations (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS messages (
                    id TEXT PRIMARY KEY,
                    conversation_id TEXT NOT NULL,
                    role TEXT NOT NULL CHECK(role IN ('user', 'assistant')),
                    content TEXT NOT NULL,
                    provider TEXT NULL,
                    model TEXT NULL,
                    citation_map_json TEXT NULL,
                    debug_json TEXT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(conversation_id)
                        REFERENCES conversations(id)
                        ON DELETE CASCADE
                );

                CREATE INDEX IF NOT EXISTS idx_conversations_updated_at
                    ON conversations(updated_at DESC);

                CREATE INDEX IF NOT EXISTS idx_messages_conversation_created_at
                    ON messages(conversation_id, created_at ASC);
                """
            )

    def create_conversation(self, title: Optional[str] = None) -> Dict[str, Any]:
        conversation_id = uuid.uuid4().hex
        timestamp = now_iso()
        row = {
            "id": conversation_id,
            "title": title or "Cuộc trò chuyện mới",
            "created_at": timestamp,
            "updated_at": timestamp,
        }
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO conversations (id, title, created_at, updated_at)
                VALUES (:id, :title, :created_at, :updated_at)
                """,
                row,
            )
        return row

    def get_or_create_for_query(self, conversation_id: Optional[str], query: str) -> Dict[str, Any]:
        if conversation_id:
            existing = self.get_conversation_metadata(conversation_id)
            if existing is None:
                raise KeyError(f"Conversation not found: {conversation_id}")
            return existing
        return self.create_conversation(make_title_from_query(query))

    def list_conversations(self) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, title, created_at, updated_at
                FROM conversations
                ORDER BY updated_at DESC
                """
            ).fetchall()
        return [dict(row) for row in rows]

    def get_conversation_metadata(self, conversation_id: str) -> Optional[Dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT id, title, created_at, updated_at
                FROM conversations
                WHERE id = ?
                """,
                (conversation_id,),
            ).fetchone()
        return dict(row) if row else None

    def get_conversation(self, conversation_id: str) -> Optional[Dict[str, Any]]:
        conversation = self.get_conversation_metadata(conversation_id)
        if conversation is None:
            return None

        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, conversation_id, role, content, provider, model,
                       citation_map_json, debug_json, created_at
                FROM messages
                WHERE conversation_id = ?
                ORDER BY created_at ASC
                """,
                (conversation_id,),
            ).fetchall()

        conversation["messages"] = [self._message_from_row(row) for row in rows]
        return conversation

    def delete_conversation(self, conversation_id: str) -> bool:
        with self._connect() as conn:
            result = conn.execute(
                "DELETE FROM conversations WHERE id = ?",
                (conversation_id,),
            )
        return result.rowcount > 0

    def add_message(
        self,
        conversation_id: str,
        role: str,
        content: str,
        provider: Optional[str] = None,
        model: Optional[str] = None,
        citation_map: Optional[List[Dict[str, Any]]] = None,
        debug: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        message_id = uuid.uuid4().hex
        timestamp = now_iso()
        row = {
            "id": message_id,
            "conversation_id": conversation_id,
            "role": role,
            "content": content,
            "provider": provider,
            "model": model,
            "citation_map_json": json.dumps(citation_map, ensure_ascii=False) if citation_map else None,
            "debug_json": json.dumps(debug, ensure_ascii=False) if debug else None,
            "created_at": timestamp,
        }
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO messages (
                    id, conversation_id, role, content, provider, model,
                    citation_map_json, debug_json, created_at
                )
                VALUES (
                    :id, :conversation_id, :role, :content, :provider, :model,
                    :citation_map_json, :debug_json, :created_at
                )
                """,
                row,
            )
            conn.execute(
                "UPDATE conversations SET updated_at = ? WHERE id = ?",
                (timestamp, conversation_id),
            )
        return self._message_from_mapping(row)

    def _message_from_row(self, row: sqlite3.Row) -> Dict[str, Any]:
        return self._message_from_mapping(dict(row))

    def _message_from_mapping(self, row: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "id": row["id"],
            "conversation_id": row["conversation_id"],
            "role": row["role"],
            "content": row["content"],
            "provider": row.get("provider"),
            "model": row.get("model"),
            "citation_map": self._loads_json(row.get("citation_map_json"), []),
            "debug": self._loads_json(row.get("debug_json"), None),
            "created_at": row["created_at"],
        }

    def _loads_json(self, value: Optional[str], fallback: Any) -> Any:
        if not value:
            return fallback
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            return fallback


_chat_history_service: ChatHistoryService | None = None


def get_chat_history_service() -> ChatHistoryService:
    global _chat_history_service
    if _chat_history_service is None:
        _chat_history_service = ChatHistoryService()
    return _chat_history_service
