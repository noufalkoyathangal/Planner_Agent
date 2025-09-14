# File: backend/api/__init__.py
"""
API package initialization.
Exports the main router for FastAPI application.
"""

from backend.api.routes import router

__all__ = ["router"]
