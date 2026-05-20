# -*- coding: utf-8 -*-
"""Conversation history API routes."""

from fastapi import APIRouter, HTTPException, Response

from app.schemas import ConversationCreateRequest, ConversationDetail, ConversationSummary
from app.services.chat_history_service import get_chat_history_service

router = APIRouter(tags=["conversations"])


@router.post("/conversations", response_model=ConversationSummary)
async def create_conversation(request: ConversationCreateRequest | None = None):
    service = get_chat_history_service()
    return service.create_conversation(request.title if request else None)


@router.get("/conversations", response_model=list[ConversationSummary])
async def list_conversations():
    service = get_chat_history_service()
    return service.list_conversations()


@router.get("/conversations/{conversation_id}", response_model=ConversationDetail)
async def get_conversation(conversation_id: str):
    service = get_chat_history_service()
    conversation = service.get_conversation(conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return conversation


@router.delete("/conversations/{conversation_id}", status_code=204)
async def delete_conversation(conversation_id: str):
    service = get_chat_history_service()
    deleted = service.delete_conversation(conversation_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return Response(status_code=204)
