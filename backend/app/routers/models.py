# -*- coding: utf-8 -*-
"""
Models and providers router.
"""

from fastapi import APIRouter

from app.schemas import ModelsResponse

router = APIRouter(tags=["models"])


@router.get("/models", response_model=ModelsResponse)
async def get_models():
    """Get available LLM providers and models."""
    return ModelsResponse()
