# -*- coding: utf-8 -*-
"""
GraphRAG service - orchestrates the entire pipeline.
"""

import json
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict

from app.config import settings
from app.schemas import ChatResponse
from app.utils.errors import PipelineExecutionError
from app.utils.paths import path_for_cli, project_path


class GraphRAGService:
    """Service for running GraphRAG pipeline."""
    
    def __init__(self):
        self.project_root = settings.PROJECT_ROOT
        self.orchestrator_script = settings.ORCHESTRATOR_SCRIPT
    
    async def run_chat(
        self,
        query: str,
        provider: str,
        model: str,
        max_chunks: int,
        stream: bool,
        debug: bool,
        temperature: float,
        max_tokens: int,
    ) -> ChatResponse:
        """
        Run the full GraphRAG pipeline for a query.
        
        Returns ChatResponse with answer, citations, and debug info.
        """
        import asyncio
        return await asyncio.to_thread(
            self._run_chat_sync,
            query, provider, model, max_chunks, stream, debug, temperature, max_tokens
        )
    
    def _run_chat_sync(
        self,
        query: str,
        provider: str,
        model: str,
        max_chunks: int,
        stream: bool,
        debug: bool,
        temperature: float,
        max_tokens: int,
    ) -> ChatResponse:
        """Synchronous pipeline execution."""
        
        try:
            # Build command
            cmd = [
                sys.executable,
                path_for_cli(self.orchestrator_script),
                "--query", query,
                "--provider", provider,
                "--model", model,
                "--max-chunks", str(max_chunks),
                "--temperature", str(temperature),
                "--max-tokens", str(max_tokens),
            ]
            
            if debug:
                cmd.append("--debug")
            
            if stream:
                cmd.append("--stream")
            
            # Run orchestrator with timeout
            start_time = time.time()
            result = subprocess.run(
                cmd,
                cwd=str(self.project_root),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=settings.DEFAULT_TIMEOUT + 60,
            )
            duration = time.time() - start_time
            
            if result.returncode != 0:
                error_msg = (result.stderr or result.stdout or "Unknown error")[-1000:]
                raise PipelineExecutionError(
                    f"Pipeline failed with return code {result.returncode}: {error_msg}"
                )
            
            # Extract request_id from output
            request_id = self._extract_request_id(result.stdout)
            if not request_id:
                raise PipelineExecutionError("Could not extract request_id from pipeline output")
            
            # Read final_response.json
            response_path = project_path(f"data/runtime/{request_id}/final_response.json")
            if not response_path.exists():
                raise PipelineExecutionError(
                    f"Pipeline did not create final_response.json at {response_path}"
                )
            
            # Parse response
            with response_path.open("r", encoding="utf-8") as f:
                response_data = json.load(f)
            
            # Convert to ChatResponse
            chat_response = ChatResponse(
                **{
                    k: v for k, v in response_data.items()
                    if k in ChatResponse.model_fields
                }
            )
            
            return chat_response
            
        except subprocess.TimeoutExpired as e:
            raise PipelineExecutionError(f"Pipeline timed out after {settings.DEFAULT_TIMEOUT + 60}s")
        except Exception as e:
            if "FileNotFoundError" not in str(type(e)):
                raise PipelineExecutionError(f"Pipeline execution error: {str(e)}")
            raise
    
    def _extract_request_id(self, output: str) -> str | None:
        """Extract request_id from orchestrator output."""
        for line in output.split("\n"):
            if "Request ID :" in line:
                parts = line.split(":")
                if len(parts) >= 2:
                    return parts[1].strip()
        return None


# Global service instance
_graphrag_service: GraphRAGService | None = None


def get_graphrag_service() -> GraphRAGService:
    """Get or create GraphRAG service instance."""
    global _graphrag_service
    if _graphrag_service is None:
        _graphrag_service = GraphRAGService()
    return _graphrag_service
