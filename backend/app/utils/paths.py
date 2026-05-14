# -*- coding: utf-8 -*-
"""
Path utilities for backend.
"""

from pathlib import Path

from app.config import settings


def project_path(path: str | Path) -> Path:
    """Resolve a path relative to project root unless it is already absolute."""
    p = Path(path)
    return p if p.is_absolute() else settings.PROJECT_ROOT / p


def path_for_cli(path: str | Path) -> str:
    """Return a path string usable by subprocess CLI."""
    return str(project_path(path))
