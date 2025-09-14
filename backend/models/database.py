# File: backend/models/database.py
"""
SQLAlchemy database models and database configuration.
These models represent the database schema and relationships.
"""

from datetime import datetime
from typing import Any, Dict, Optional
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    Column, 
    DateTime,
    ForeignKey,
    String,
    Text,
    CheckConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID as PG_UUID
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

Base = declarative_base()


class TimestampMixin:
    """Mixin for created_at and updated_at timestamps"""
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)


class Conversation(Base, TimestampMixin):
    """
    Conversation model for storing chat sessions between users and AURA.
    Each conversation represents a complete interaction session.
    """
    __tablename__ = "conversations"

    id = Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    user_id = Column(String(255), nullable=False, index=True)
    session_id = Column(String(255), nullable=False, index=True)
    title = Column(String(500), nullable=True)
    context = Column(JSONB, nullable=False, default=dict)
    status = Column(
        String(50), 
        nullable=False, 
        default="active",
        server_default="active"
    )

    # Relationships
    agent_tasks = relationship("AgentTask", back_populates="conversation", cascade="all, delete-orphan")

    # Constraints
    __table_args__ = (
        CheckConstraint("status IN ('active', 'completed', 'archived')", name="conversations_status_check"),
    )

    def __repr__(self) -> str:
        return f"<Conversation(id={self.id}, user_id='{self.user_id}', session_id='{self.session_id}')>"


class AgentTask(Base, TimestampMixin):
    """
    AgentTask model for tracking individual agent executions within conversations.
    Each task represents a specific agent operation with input/output data.
    """
    __tablename__ = "agent_tasks"

    id = Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    conversation_id = Column(PG_UUID(as_uuid=True), ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False)
    agent_type = Column(String(100), nullable=False)
    intent_type = Column(String(100), nullable=False)
    task_input = Column(JSONB, nullable=False, default=dict)
    task_output = Column(JSONB, nullable=True)
    status = Column(
        String(50),
        nullable=False,
        default="pending",
        server_default="pending",
        index=True
    )
    error_message = Column(Text, nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    # Relationships
    conversation = relationship("Conversation", back_populates="agent_tasks")

    # Constraints
    __table_args__ = (
        CheckConstraint("status IN ('pending', 'in_progress', 'completed', 'failed')", name="agent_tasks_status_check"),
    )

    def __repr__(self) -> str:
        return f"<AgentTask(id={self.id}, agent_type='{self.agent_type}', status='{self.status}')>"


class KnowledgeBase(Base, TimestampMixin):
    """
    KnowledgeBase model for storing domain-specific knowledge for RAG.
    Used to provide context and expert knowledge to agents.
    """
    __tablename__ = "knowledge_base"

    id = Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    category = Column(String(100), nullable=False, index=True)
    title = Column(String(500), nullable=False)
    content = Column(Text, nullable=False)
    data = Column(JSONB, nullable=False, default=dict)

    def __repr__(self) -> str:
        return f"<KnowledgeBase(id={self.id}, category='{self.category}', title='{self.title[:50]}...')>"
