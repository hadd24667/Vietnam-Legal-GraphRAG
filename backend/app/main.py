# -*- coding: utf-8 -*-
"""
Main FastAPI application for BLHS Legal GraphRAG.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.routers import chat, conversations, health, models
from app.services.chat_service import close_chat_service, get_chat_service
from app.services.chat_history_service import get_chat_history_service

app = FastAPI(
    title=settings.API_TITLE,
    description=settings.API_DESCRIPTION,
    version=settings.API_VERSION,
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=settings.CORS_CREDENTIALS,
    allow_methods=settings.CORS_METHODS,
    allow_headers=settings.CORS_HEADERS,
)

# Include routers
app.include_router(health.router, prefix="/api")
app.include_router(models.router, prefix="/api")
app.include_router(chat.router, prefix="/api")
app.include_router(conversations.router, prefix="/api")


@app.on_event("startup")
async def startup() -> None:
    """Initialize persistent retrieval and graph services once."""
    get_chat_history_service()
    get_chat_service()


@app.on_event("shutdown")
async def shutdown() -> None:
    """Close persistent external connections."""
    close_chat_service()


@app.get("/")
async def root():
    """Root endpoint."""
    return {
        "message": "BLHS Legal GraphRAG API",
        "version": settings.API_VERSION,
        "docs": "/docs",
        "endpoints": {
            "health": "/api/health",
            "models": "/api/models",
            "chat": "/api/chat",
        },
    }


if __name__ == "__main__":
    import uvicorn
    
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.DEBUG,
    )
