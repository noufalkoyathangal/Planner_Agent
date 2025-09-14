# File: backend/api/routes.py
"""
FastAPI routes for the AURA AI Agent API.
Defines all HTTP endpoints for conversation management and agent interaction.
"""

from datetime import datetime
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from loguru import logger
from sqlalchemy.ext.asyncio import AsyncSession

from backend.agents.orchestrator import aura_orchestrator
from backend.core.database import get_postgres_session
from backend.models.schemas import (
    ChatMessage,
    ChatResponse, 
    ConversationCreate,
    ConversationResponse,
    HealthResponse,
    ErrorResponse,
    AgentTaskResponse
)
from backend.services.conversation_service import conversation_service


# Create API router
router = APIRouter()


@router.get("/health", response_model=HealthResponse)
async def health_check():
    """
    Health check endpoint to verify API and service status.
    Returns system status and service availability.
    """
    try:
        # Check database connectivity
        async with get_postgres_session() as db:
            await db.execute("SELECT 1")
            db_status = "healthy"
    except Exception as e:
        logger.error(f"Database health check failed: {e}")
        db_status = "unhealthy"

    # Check agent availability
    agent_status = "healthy"
    try:
        # Quick health check on available agents
        from backend.agents import AGENT_REGISTRY
        for agent_name, agent in AGENT_REGISTRY.items():
            if not await agent.health_check():
                agent_status = "degraded"
                break
    except Exception as e:
        logger.error(f"Agent health check failed: {e}")
        agent_status = "unhealthy"

    return HealthResponse(
        status="healthy" if db_status == "healthy" and agent_status == "healthy" else "degraded",
        services={
            "database": db_status,
            "agents": agent_status,
            "orchestrator": "healthy"
        }
    )


@router.post("/conversations", response_model=ConversationResponse)
async def create_conversation(
    conversation_data: ConversationCreate,
    first_message: str,
    db: AsyncSession = Depends(get_postgres_session)
):
    """
    Create a new conversation session.

    Args:
        conversation_data: Conversation creation parameters
        first_message: First user message for title generation
        db: Database session dependency

    Returns:
        Created conversation details
    """
    try:
        conversation = await conversation_service.create_conversation(
            db, conversation_data, first_message
        )
        await db.commit()

        logger.info(f"Created conversation {conversation.id} for user {conversation_data.user_id}")

        return ConversationResponse(
            id=conversation.id,
            user_id=conversation.user_id,
            session_id=conversation.session_id,
            title=conversation.title,
            status=conversation.status,
            created_at=conversation.created_at,
            updated_at=conversation.updated_at,
            context=conversation.context
        )

    except Exception as e:
        logger.error(f"Error creating conversation: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create conversation"
        )


@router.get("/conversations/{conversation_id}", response_model=ConversationResponse)
async def get_conversation(
    conversation_id: UUID,
    db: AsyncSession = Depends(get_postgres_session)
):
    """
    Retrieve conversation details by ID.

    Args:
        conversation_id: Conversation UUID
        db: Database session dependency

    Returns:
        Conversation details
    """
    try:
        conversation = await conversation_service.get_conversation(db, conversation_id)

        if not conversation:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Conversation not found"
            )

        return ConversationResponse(
            id=conversation.id,
            user_id=conversation.user_id,
            session_id=conversation.session_id,
            title=conversation.title,
            status=conversation.status,
            created_at=conversation.created_at,
            updated_at=conversation.updated_at,
            context=conversation.context
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error retrieving conversation {conversation_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve conversation"
        )


@router.get("/users/{user_id}/conversations", response_model=List[ConversationResponse])
async def get_user_conversations(
    user_id: str,
    limit: int = 20,
    offset: int = 0,
    db: AsyncSession = Depends(get_postgres_session)
):
    """
    Get all conversations for a specific user.

    Args:
        user_id: User identifier
        limit: Maximum conversations to return
        offset: Number of conversations to skip
        db: Database session dependency

    Returns:
        List of user's conversations
    """
    try:
        conversations = await conversation_service.get_user_conversations(
            db, user_id, limit, offset
        )

        return [
            ConversationResponse(
                id=conv.id,
                user_id=conv.user_id,
                session_id=conv.session_id,
                title=conv.title,
                status=conv.status,
                created_at=conv.created_at,
                updated_at=conv.updated_at,
                context=conv.context
            )
            for conv in conversations
        ]

    except Exception as e:
        logger.error(f"Error retrieving conversations for user {user_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve conversations"
        )


@router.post("/chat", response_model=ChatResponse)
async def chat(
    message_data: ChatMessage,
    user_id: str = "default_user",
    db: AsyncSession = Depends(get_postgres_session)
):
    """
    Main chat endpoint for interacting with AURA.
    Processes user message through the complete workflow.

    Args:
        message_data: User message and session info
        user_id: User identifier (can be from auth in real app)
        db: Database session dependency

    Returns:
        AURA's response with execution details
    """
    try:
        start_time = datetime.utcnow()

        # Get or create conversation
        conversation = None
        if message_data.session_id:
            # Try to find existing conversation by session_id
            conversations = await conversation_service.get_user_conversations(db, user_id, 1)
            conversation = next((c for c in conversations if c.session_id == message_data.session_id), None)

        if not conversation:
            # Create new conversation
            conversation_data = ConversationCreate(user_id=user_id)
            conversation = await conversation_service.create_conversation(
                db, conversation_data, message_data.message
            )
            await db.commit()

        # Process message through orchestrator
        workflow_result = await aura_orchestrator.process_conversation(
            user_input=message_data.message,
            conversation_id=conversation.id,
            user_id=user_id
        )

        if not workflow_result.get("success", False):
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=workflow_result.get("error", "Workflow execution failed")
            )

        # Update conversation context
        await conversation_service.update_conversation_context(
            db, 
            conversation.id,
            {
                "last_message": message_data.message,
                "last_intent": workflow_result.get("intent"),
                "last_entities": workflow_result.get("entities", {})
            }
        )
        await db.commit()

        # Cache conversation turn
        await conversation_service.store_conversation_cache(
            conversation.id,
            workflow_result.get("intent"),
            workflow_result.get("entities", {}),
            workflow_result.get("response")
        )

        # Convert agent results to response format
        tasks_executed = []
        for result in workflow_result.get("agent_results", []):
            if result.get("success"):
                task_response = AgentTaskResponse(
                    id=conversation.id,  # Using conversation ID as placeholder
                    agent_type=result.get("agent_type"),
                    intent_type=workflow_result.get("intent"),
                    status="completed",
                    task_output=result,
                    created_at=start_time,
                    completed_at=datetime.utcnow()
                )
                tasks_executed.append(task_response)

        execution_time = (datetime.utcnow() - start_time).total_seconds()
        logger.info(f"Chat processed in {execution_time:.2f}s for conversation {conversation.id}")

        return ChatResponse(
            message=workflow_result.get("response", "No response generated"),
            conversation_id=conversation.id,
            session_id=conversation.session_id,
            intent_detected=workflow_result.get("intent"),
            entities_extracted=workflow_result.get("entities", {}),
            tasks_executed=tasks_executed,
            timestamp=datetime.utcnow()
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error processing chat message: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to process message"
        )


@router.get("/conversations/{conversation_id}/history", response_model=List[AgentTaskResponse])
async def get_conversation_history(
    conversation_id: UUID,
    limit: int = 20,
    db: AsyncSession = Depends(get_postgres_session)
):
    """
    Get conversation history (agent task executions).

    Args:
        conversation_id: Conversation UUID
        limit: Maximum history items to return
        db: Database session dependency

    Returns:
        List of agent tasks from the conversation
    """
    try:
        tasks = await conversation_service.get_conversation_history(
            db, conversation_id, limit
        )

        return [
            AgentTaskResponse(
                id=task.id,
                agent_type=task.agent_type,
                intent_type=task.intent_type,
                status=task.status,
                task_output=task.task_output,
                error_message=task.error_message,
                created_at=task.created_at,
                completed_at=task.completed_at
            )
            for task in tasks
        ]

    except Exception as e:
        logger.error(f"Error retrieving conversation history: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve conversation history"
        )



