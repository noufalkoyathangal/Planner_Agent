# File: backend/core/__init__.py
"""
Core package initialization.
Exports database manager and logging setup.
"""

from .settings import settings, Settings

__all__ = ["settings", "Settings"]