# -*- coding: utf-8 -*-
"""
Configuration for BLHS GraphRAG Backend.
"""

import os
from pathlib import Path


class Settings:
    """Application settings."""
    
    # Project root
    PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
    
    # API
    API_TITLE = "BLHS Legal GraphRAG API"
    API_VERSION = "1.0.0"
    API_DESCRIPTION = "End-to-end GraphRAG for Vietnamese Criminal Law"
    DEBUG = os.getenv("DEBUG", "False").lower() == "true"
    
    # Orchestrator paths
    ORCHESTRATOR_SCRIPT = "scripts/retrieval/run_online_graphrag_blhs.py"
    
    # Data paths
    CHAT_HISTORY_DB = Path(os.getenv("CHAT_HISTORY_DB", "data/chat_history.db"))
    CHUNKS_JSONL = Path(os.getenv("BLHS_CHUNKS_JSONL", "data/processed/chunks/blhs_chunks_all.jsonl"))
    BM25_INDEX = Path(os.getenv("BLHS_BM25_INDEX", "data/indexes/bm25/blhs_bm25.pkl"))
    BM25_MAPPING = Path(os.getenv("BLHS_BM25_MAPPING", "data/indexes/bm25/blhs_bm25_mapping.json"))
    FAISS_INDEX = Path(os.getenv("BLHS_FAISS_INDEX", "data/indexes/faiss/blhs_faiss.index"))
    FAISS_MAPPING = Path(os.getenv("BLHS_FAISS_MAPPING", "data/indexes/faiss/blhs_faiss_mapping.json"))
    
    # Neo4j
    NEO4J_URI = os.getenv("NEO4J_URI", "bolt://localhost:7687")
    NEO4J_USER = os.getenv("NEO4J_USER", "neo4j")
    NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD", "12345678")
    NEO4J_DATABASE = os.getenv("NEO4J_DATABASE", "criminallegalkg")
    
    # Defaults
    DEFAULT_PROVIDER = os.getenv("DEFAULT_PROVIDER", "groq")
    GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
    OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:7b")
    OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434").rstrip("/")
    NINE_ROUTER_ENDPOINT = os.getenv("NINE_ROUTER_ENDPOINT", "").strip().rstrip("/")
    NINE_ROUTER_MODEL = os.getenv("NINE_ROUTER_MODEL", "").strip()
    NINE_ROUTER_API_KEY = os.getenv("NINE_ROUTER_API_KEY", "").strip()
    
    DEFAULT_MAX_CHUNKS = int(os.getenv("DEFAULT_MAX_CHUNKS", "4"))
    DEFAULT_BM25_TOP_N = int(os.getenv("BLHS_BM25_TOP_N", "20"))
    DEFAULT_DENSE_TOP_N = int(os.getenv("BLHS_DENSE_TOP_N", "20"))
    DEFAULT_RRF_TOP_K = int(os.getenv("BLHS_RRF_TOP_K", "8"))
    DEFAULT_PRESERVE_DENSE_K = int(os.getenv("BLHS_PRESERVE_DENSE_K", "3"))
    DEFAULT_PRESERVE_BM25_K = int(os.getenv("BLHS_PRESERVE_BM25_K", "3"))
    DEFAULT_RERANK_INPUT_LIMIT = int(os.getenv("BLHS_RERANK_INPUT_LIMIT", "14"))
    DEFAULT_FINAL_TOP_K = int(os.getenv("BLHS_FINAL_TOP_K", "5"))
    DEFAULT_GROUNDING_TOP_K = int(os.getenv("BLHS_GROUNDING_TOP_K", "10"))
    DEFAULT_MAX_HOPS = int(os.getenv("BLHS_MAX_HOPS", "1"))
    DEFAULT_CONTEXT_TEXT_LEN = int(os.getenv("BLHS_CONTEXT_TEXT_LEN", "4000"))

    RERANKER_MODEL = os.getenv("BLHS_RERANKER_MODEL", "BAAI/bge-reranker-v2-m3")
    RERANKER_DEVICE = os.getenv("BLHS_RERANKER_DEVICE", "cpu")
    ENABLE_RERANKER = os.getenv("BLHS_ENABLE_RERANKER", "True").lower() == "true"
    
    DEFAULT_TEMPERATURE = float(os.getenv("LLM_TEMPERATURE", "0.0"))
    DEFAULT_MAX_TOKENS = int(os.getenv("LLM_MAX_TOKENS", "512"))
    DEFAULT_TIMEOUT = int(os.getenv("PIPELINE_STEP_TIMEOUT", "300"))
    
    # CORS
    CORS_ORIGINS = os.getenv("CORS_ORIGINS", "http://localhost:3000,http://localhost:3001").split(",")
    CORS_CREDENTIALS = True
    CORS_METHODS = ["*"]
    CORS_HEADERS = ["*"]


settings = Settings()
