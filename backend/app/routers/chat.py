# -*- coding: utf-8 -*-
"""
Chat/query router - main endpoint.
"""

from fastapi import APIRouter, HTTPException

from app.schemas import ChatRequest, ChatResponse, ErrorResponse
from app.services.graphrag_service import get_graphrag_service
from app.utils.errors import PipelineExecutionError

router = APIRouter(tags=["chat"])


@router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    """
    Execute GraphRAG pipeline for a legal question.
    
    Request:
    - query: Vietnamese legal question
    - provider: "groq" or "ollama"
    - model: LLM model name
    - max_chunks: max evidence chunks (1-20)
    - debug: include debug info
    - temperature, max_tokens: LLM parameters
    
    Response: ChatResponse with answer, citations, focus_summary, etc.
    """
    try:
        service = get_graphrag_service()
        
        response = await service.run_chat(
            query=request.query,
            provider=request.provider,
            model=request.model,
            max_chunks=request.max_chunks,
            stream=request.stream,
            debug=request.debug,
            temperature=request.temperature,
            max_tokens=request.max_tokens,
        )
        
        return response
        
    except PipelineExecutionError as e:
        raise HTTPException(
            status_code=500,
            detail=str(e),
        )
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Unexpected error: {str(e)}",
        )
