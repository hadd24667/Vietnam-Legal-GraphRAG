# -*- coding: utf-8 -*-
"""
Custom exceptions for BLHS GraphRAG backend.
"""


class GraphRAGException(Exception):
    """Base exception for GraphRAG backend."""
    pass


class PipelineExecutionError(GraphRAGException):
    """Pipeline execution failed."""
    pass


class ConfigurationError(GraphRAGException):
    """Configuration error."""
    pass


class FileNotFoundError(GraphRAGException):
    """Required file not found."""
    pass
