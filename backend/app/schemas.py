# -*- coding: utf-8 -*-
"""
Pydantic schemas for BLHS Legal GraphRAG API.
"""

from typing import Any, Dict, List, Optional, Union

from pydantic import BaseModel, Field


class Citation(BaseModel):
    """Individual citation from the answer."""
    citation_id: str
    chunk_id: str
    role: str
    citation_label: str
    source_id: Optional[str] = None
    article_no: Optional[str] = None
    clause_no: Optional[str] = None
    point_no: Optional[str] = None
    text: Optional[str] = None
    text_preview: Optional[str] = None
    used_in_answer: Optional[bool] = None


class FocusSummary(BaseModel):
    """Legal focus summary."""
    article_no: Optional[str] = None
    clause_no: Optional[str] = None
    point_no: Optional[str] = None
    circumstance: Optional[str] = None
    circumstance_id: Optional[str] = None
    circumstance_citation: Optional[str] = None
    legal_focus_label: Optional[str] = None


class SelectedChunk(BaseModel):
    """Selected evidence chunk."""
    chunk_id: str
    role: str
    chunk_type: Optional[str] = None
    citation_label: Optional[str] = None
    article_no: Optional[str] = None
    clause_no: Optional[str] = None
    point_no: Optional[str] = None
    selection_reason: Optional[str] = None
    score: Optional[float] = None
    adjusted_score: Optional[float] = None
    text: Optional[str] = None
    text_preview: Optional[str] = None


class ChatRequest(BaseModel):
    """Chat request."""
    conversation_id: Optional[str] = Field(default=None, description="Existing conversation id")
    query: str = Field(..., description="Vietnamese legal question")
    provider: str = Field(default="groq", description="LLM provider: groq or ollama")
    model: str = Field(default="llama-3.3-70b-versatile", description="Model name")
    max_chunks: int = Field(default=4, ge=1, le=20, description="Max evidence chunks")
    stream: bool = Field(default=False, description="Stream answer generation")
    debug: bool = Field(default=False, description="Include debug info in response")
    temperature: float = Field(default=0.0, ge=0.0, le=2.0)
    max_tokens: int = Field(default=512, ge=100, le=2000)


class ChatResponse(BaseModel):
    """Chat response."""
    success: bool
    conversation_id: Optional[str] = None
    query: str
    answer: str
    citations: List[Citation] = []
    citation_map: Optional[List[Citation]] = None
    focus_summary: Optional[FocusSummary] = None
    selected_chunks: Optional[List[SelectedChunk]] = None
    provider: str
    model: str
    request_id: str
    timestamp: Optional[str] = None
    timing: Optional[Dict[str, float]] = None
    failed_stage: Optional[str] = None
    error: Optional[str] = None
    artifact_paths: Optional[Dict[str, str]] = None
    organized_context: Optional[Dict[str, Any]] = None
    prompt_context: Optional[str] = None
    answer_guidelines: Optional[Union[str, Dict[str, Any]]] = None
    raw_answer_result: Optional[Dict[str, Any]] = None
    raw_context_stats: Optional[Dict[str, Any]] = None


class ConversationCreateRequest(BaseModel):
    """Create conversation request."""
    title: Optional[str] = None


class ConversationSummary(BaseModel):
    """Conversation list item."""
    id: str
    title: str
    created_at: str
    updated_at: str


class StoredMessage(BaseModel):
    """Persisted chat message."""
    id: str
    conversation_id: str
    role: str
    content: str
    provider: Optional[str] = None
    model: Optional[str] = None
    citation_map: Optional[List[Dict[str, Any]]] = None
    debug: Optional[Dict[str, Any]] = None
    created_at: str


class ConversationDetail(BaseModel):
    """Conversation with messages."""
    id: str
    title: str
    created_at: str
    updated_at: str
    messages: List[StoredMessage] = []


class HealthResponse(BaseModel):
    """Health check response."""
    status: str = "ok"
    version: str = "1.0.0"


class ModelsResponse(BaseModel):
    """Available models response."""
    providers: Dict[str, List[str]] = {
        "groq": [
            "llama-3.3-70b-versatile",
            "llama-3.1-8b-instant",
            "mixtral-8x7b-32768",
        ],
        "ollama": [
            "qwen2.5:7b",
            "llama2:7b",
            "mistral:7b",
        ],
    }


class ErrorResponse(BaseModel):
    """Error response."""
    success: bool = False
    error: str
    detail: Optional[str] = None
