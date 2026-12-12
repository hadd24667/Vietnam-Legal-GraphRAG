# -*- coding: utf-8 -*-
"""
Models and providers router.
"""

from fastapi import APIRouter

from app.schemas import ModelsResponse
from app.services.llm_service import available_models

router = APIRouter(tags=["models"])


@router.get("/models", response_model=ModelsResponse)
def get_models():
    """Get available LLM providers and models."""
    return ModelsResponse(providers=available_models())
