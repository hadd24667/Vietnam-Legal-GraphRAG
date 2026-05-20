# -*- coding: utf-8 -*-
"""BLHS GraphRAG Backend services."""

from __future__ import annotations

import sys

from app.config import settings


project_root = str(settings.PROJECT_ROOT)
if project_root not in sys.path:
    sys.path.insert(0, project_root)
