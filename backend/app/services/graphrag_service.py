# -*- coding: utf-8 -*-
"""
Compatibility module for the GraphRAG service.

The backend no longer runs scripts/retrieval/run_online_graphrag_blhs.py through
subprocess. get_graphrag_service() now returns the persistent ChatService.
"""

from app.services.chat_service import ChatService, get_chat_service


GraphRAGService = ChatService


def get_graphrag_service() -> ChatService:
    return get_chat_service()
