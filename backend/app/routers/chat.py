# -*- coding: utf-8 -*-
"""
Chat/query router - main endpoint.
"""

from fastapi import APIRouter, HTTPException

from app.schemas import ChatRequest, ChatResponse, ErrorResponse
from app.services.graphrag_service import get_graphrag_service
from app.services.chat_history_service import get_chat_history_service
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
        history = get_chat_history_service()
        try:
            conversation = history.get_or_create_for_query(
                request.conversation_id,
                request.query,
            )
        except KeyError as e:
            raise HTTPException(status_code=404, detail=str(e))

        conversation_id = conversation["id"]
        history.add_message(
            conversation_id=conversation_id,
            role="user",
            content=request.query,
        )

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

        response.conversation_id = conversation_id
        response.citation_map = response.citations

        debug_payload = {
            "focus_summary": response.focus_summary.model_dump() if response.focus_summary else None,
            "selected_chunks": [item.model_dump() for item in (response.selected_chunks or [])],
            "timing": response.timing,
            "organized_context": response.organized_context,
            "prompt_context": response.prompt_context,
            "answer_guidelines": response.answer_guidelines,
            "raw_context_stats": response.raw_context_stats,
            "failed_stage": response.failed_stage,
            "error": response.error,
        }
        history.add_message(
            conversation_id=conversation_id,
            role="assistant",
            content=response.answer,
            provider=response.provider,
            model=response.model,
            citation_map=[item.model_dump() for item in response.citations],
            debug=debug_payload,
        )
        
        return response
        
    except PipelineExecutionError as e:
        raise HTTPException(
            status_code=500,
            detail=str(e),
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Unexpected error: {str(e)}",
        )
