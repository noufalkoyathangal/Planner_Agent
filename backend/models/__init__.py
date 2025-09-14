# File: backend/models/__init__.py
"""
Models package initialization.
Exports all database models and schemas for easy importing.
"""

from .database import Base, Conversation, AgentTask, KnowledgeBase
from .schemas import (
    AgentType,
    IntentType, 
    TaskStatus,
    ChatMessage,
    ChatResponse,
    ConversationCreate,
    ConversationResponse,
    AgentTaskResponse,
    HealthResponse,
    ErrorResponse,
    AssortmentPlanResult,
    OptimizationResult,
    OptimizationScenario,
    KnowledgeEntry
)

__all__ = [
    # Database models
    "Base",
    "Conversation", 
    "AgentTask",
    "KnowledgeBase",

    # Enums
    "AgentType",
    "IntentType",
    "TaskStatus",

    # Request/Response schemas
    "ChatMessage",
    "ChatResponse", 
    "ConversationCreate",
    "ConversationResponse",
    "AgentTaskResponse",
    "HealthResponse",
    "ErrorResponse",

    # Agent-specific schemas
    "AssortmentPlanResult",
    "OptimizationResult",
    "OptimizationScenario",
    "KnowledgeEntry",
]
