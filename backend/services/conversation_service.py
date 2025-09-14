# File: backend/services/conversation_service.py
"""
Conversation service for managing chat sessions, context, and conversation history.
Handles conversation persistence, context management, and session tracking.
"""

import json
from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID, uuid4

from loguru import logger
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.database import get_redis_client
from backend.models.database import Conversation, AgentTask
from backend.models.schemas import ConversationCreate, ConversationResponse, IntentType
from backend.services.llm_service import llm_service


class ConversationService:
    """
    Service for managing conversations, sessions, and context.
    Handles persistence, context management, and conversation history.
    """

    async def create_conversation(
        self, 
        db: AsyncSession,
        conversation_data: ConversationCreate,
        first_message: str
    ) -> Conversation:
        """
        Create a new conversation with generated title.

        Args:
            db: Database session
            conversation_data: Conversation creation data
            first_message: First user message for title generation

        Returns:
            Created conversation object
        """
        try:
            # Generate conversation title
            title = await llm_service.generate_conversation_title(first_message)

            # Create session ID if not provided
            session_id = conversation_data.session_id or str(uuid4())

            conversation = Conversation(
                user_id=conversation_data.user_id,
                session_id=session_id,
                title=title,
                context={
                    "created_from": first_message[:100],  # Store first 100 chars
                    "message_count": 1
                }
            )

            db.add(conversation)
            await db.flush()  # Get the ID without committing

            logger.info(f"Created conversation {conversation.id} for user {conversation_data.user_id}")
            return conversation

        except Exception as e:
            logger.error(f"Error creating conversation: {e}")
            raise

    async def get_conversation(
        self, 
        db: AsyncSession, 
        conversation_id: UUID
    ) -> Optional[Conversation]:
        """
        Get conversation by ID with eager loading of related tasks.

        Args:
            db: Database session
            conversation_id: Conversation UUID

        Returns:
            Conversation object or None if not found
        """
        try:
            query = select(Conversation).where(Conversation.id == conversation_id)
            result = await db.execute(query)
            conversation = result.scalar_one_or_none()

            if conversation:
                logger.debug(f"Retrieved conversation {conversation_id}")
            else:
                logger.warning(f"Conversation {conversation_id} not found")

            return conversation

        except Exception as e:
            logger.error(f"Error retrieving conversation {conversation_id}: {e}")
            raise

    async def get_user_conversations(
        self,
        db: AsyncSession,
        user_id: str,
        limit: int = 50,
        offset: int = 0
    ) -> List[Conversation]:
        """
        Get conversations for a specific user with pagination.

        Args:
            db: Database session
            user_id: User identifier
            limit: Maximum number of conversations to return
            offset: Number of conversations to skip

        Returns:
            List of conversation objects
        """
        try:
            query = (
                select(Conversation)
                .where(Conversation.user_id == user_id)
                .order_by(Conversation.updated_at.desc())
                .offset(offset)
                .limit(limit)
            )

            result = await db.execute(query)
            conversations = result.scalars().all()

            logger.debug(f"Retrieved {len(conversations)} conversations for user {user_id}")
            return conversations

        except Exception as e:
            logger.error(f"Error retrieving conversations for user {user_id}: {e}")
            raise

    async def update_conversation_context(
        self,
        db: AsyncSession,
        conversation_id: UUID,
        context_updates: Dict[str, Any]
    ) -> Optional[Conversation]:
        """
        Update conversation context with new information.

        Args:
            db: Database session
            conversation_id: Conversation UUID
            context_updates: Context updates to merge

        Returns:
            Updated conversation object or None if not found
        """
        try:
            conversation = await self.get_conversation(db, conversation_id)
            if not conversation:
                return None

            # Merge context updates
            current_context = conversation.context or {}
            current_context.update(context_updates)

            # Update message count
            current_context["message_count"] = current_context.get("message_count", 0) + 1
            current_context["last_updated"] = datetime.utcnow().isoformat()

            conversation.context = current_context

            logger.debug(f"Updated context for conversation {conversation_id}")
            return conversation

        except Exception as e:
            logger.error(f"Error updating conversation context: {e}")
            raise

    async def store_conversation_cache(
        self,
        conversation_id: UUID,
        intent: IntentType,
        entities: Dict[str, Any],
        response: str
    ):
        """
        Store conversation turn in Redis cache for quick access.

        Args:
            conversation_id: Conversation UUID
            intent: Detected intent
            entities: Extracted entities
            response: Generated response
        """
        try:
            redis_client = await get_redis_client()

            cache_key = f"conversation:{conversation_id}:latest"
            cache_data = {
                "intent": intent,
                "entities": entities,
                "response": response,
                "timestamp": datetime.utcnow().isoformat()
            }

            # Store with 1 hour expiration
            await redis_client.setex(
                cache_key,
                3600,  # 1 hour in seconds
                json.dumps(cache_data, default=str)
            )

            logger.debug(f"Cached conversation turn for {conversation_id}")

        except Exception as e:
            logger.error(f"Error caching conversation data: {e}")
            # Don't raise - caching failure shouldn't break the flow

    async def get_conversation_cache(self, conversation_id: UUID) -> Optional[Dict[str, Any]]:
        """
        Retrieve cached conversation data from Redis.

        Args:
            conversation_id: Conversation UUID

        Returns:
            Cached conversation data or None if not found
        """
        try:
            redis_client = await get_redis_client()
            cache_key = f"conversation:{conversation_id}:latest"

            cached_data = await redis_client.get(cache_key)
            if cached_data:
                return json.loads(cached_data)

            return None

        except Exception as e:
            logger.error(f"Error retrieving conversation cache: {e}")
            return None

    async def get_conversation_history(
        self,
        db: AsyncSession,
        conversation_id: UUID,
        limit: int = 20
    ) -> List[AgentTask]:
        """
        Get conversation history (agent tasks) for context.

        Args:
            db: Database session
            conversation_id: Conversation UUID
            limit: Maximum number of tasks to return

        Returns:
            List of recent agent tasks
        """
        try:
            query = (
                select(AgentTask)
                .where(AgentTask.conversation_id == conversation_id)
                .order_by(AgentTask.created_at.desc())
                .limit(limit)
            )

            result = await db.execute(query)
            tasks = result.scalars().all()

            logger.debug(f"Retrieved {len(tasks)} history items for conversation {conversation_id}")
            return tasks

        except Exception as e:
            logger.error(f"Error retrieving conversation history: {e}")
            raise


# Global conversation service instance
conversation_service = ConversationService()
