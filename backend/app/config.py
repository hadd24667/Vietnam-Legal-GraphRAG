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
    DEFAULT_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
    
    DEFAULT_MAX_CHUNKS = int(os.getenv("DEFAULT_MAX_CHUNKS", "4"))
    DEFAULT_BM25_TOP_N = int(os.getenv("BLHS_BM25_TOP_N", "20"))
    DEFAULT_DENSE_TOP_N = int(os.getenv("BLHS_DENSE_TOP_N", "20"))
    DEFAULT_FINAL_TOP_K = int(os.getenv("BLHS_FINAL_TOP_K", "10"))
    DEFAULT_GROUNDING_TOP_K = int(os.getenv("BLHS_GROUNDING_TOP_K", "10"))
    DEFAULT_MAX_HOPS = int(os.getenv("BLHS_MAX_HOPS", "1"))
    
    DEFAULT_TEMPERATURE = float(os.getenv("LLM_TEMPERATURE", "0.0"))
    DEFAULT_MAX_TOKENS = int(os.getenv("LLM_MAX_TOKENS", "512"))
    DEFAULT_TIMEOUT = int(os.getenv("PIPELINE_STEP_TIMEOUT", "300"))
    
    # CORS
    CORS_ORIGINS = os.getenv("CORS_ORIGINS", "http://localhost:3000,http://localhost:3001").split(",")
    CORS_CREDENTIALS = True
    CORS_METHODS = ["*"]
    CORS_HEADERS = ["*"]


settings = Settings()
