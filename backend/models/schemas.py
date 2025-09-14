# File: backend/models/schemas.py
"""
Pydantic schemas for request/response validation and serialization.
These models define the API contract and data validation rules.
"""

from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID
from enum import Enum

from pydantic import BaseModel, Field


class AgentType(str, Enum):
    """Available agent types in the system"""
    SEED_PLANNER = "seed_planner"
    OPTIMIZER = "optimizer"
    BUY_PLANNER = "buy_planner"
    ALLOCATOR = "allocator"


class IntentType(str, Enum):
    """User intent classifications"""
    CREATE_ASSORTMENT = "create_assortment"
    OPTIMIZE_PLAN = "optimize_plan"
    GENERATE_PURCHASE_ORDERS = "generate_po"
    ALLOCATE_INVENTORY = "allocate_inventory"
    ANALYZE_PERFORMANCE = "analyze_performance"
    GET_INSIGHTS = "get_insights"


class TaskStatus(str, Enum):
    """Task execution status"""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"


# Base schemas
class BaseSchema(BaseModel):
    """Base schema with common configuration"""
    class Config:
        from_attributes = True
        use_enum_values = True


# Request schemas
class ChatMessage(BaseModel):
    """User chat message input"""
    message: str = Field(..., min_length=1, max_length=2000, description="User message")
    session_id: Optional[str] = Field(None, description="Session ID for conversation continuity")


class ConversationCreate(BaseModel):
    """Create new conversation"""
    user_id: str = Field(..., min_length=1, max_length=255)
    title: Optional[str] = Field(None, max_length=500)
    session_id: Optional[str] = None


# Response schemas
class AgentTaskResponse(BaseSchema):
    """Agent task execution result"""
    id: UUID
    agent_type: AgentType
    intent_type: IntentType
    status: TaskStatus
    task_output: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    created_at: datetime
    completed_at: Optional[datetime] = None


class ConversationResponse(BaseSchema):
    """Conversation details"""
    id: UUID
    user_id: str
    session_id: str
    title: Optional[str] = None
    status: str
    created_at: datetime
    updated_at: datetime
    context: Dict[str, Any]


class ChatResponse(BaseModel):
    """Chat response from AURA"""
    message: str
    conversation_id: UUID
    session_id: str
    intent_detected: Optional[IntentType] = None
    entities_extracted: Dict[str, Any] = Field(default_factory=dict)
    tasks_executed: List[AgentTaskResponse] = Field(default_factory=list)
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class HealthResponse(BaseModel):
    """Health check response"""
    status: str = "healthy"
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    services: Dict[str, str] = Field(default_factory=dict)


class ErrorResponse(BaseModel):
    """Error response format"""
    error: str
    detail: Optional[str] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)


# Agent-specific schemas
class AssortmentPlanResult(BaseModel):
    """Assortment planning result"""
    season: str
    total_skus: int
    budget_allocated: float
    categories: Dict[str, str]
    clusters: List[Dict[str, Any]]


class OptimizationScenario(BaseModel):
    """Optimization scenario details"""
    scenario_id: str
    description: str
    projected_revenue: float
    margin_improvement: float
    risk_score: float


class OptimizationResult(BaseModel):
    """Optimization analysis result"""
    optimization_scenarios: List[OptimizationScenario]
    recommended_scenario: str
    key_insights: List[str]


# Knowledge base schemas
class KnowledgeEntry(BaseSchema):
    """Knowledge base entry"""
    id: UUID
    category: str
    title: str
    content: str
    metadata: Dict[str, Any]
    created_at: datetime
    updated_at: datetime
