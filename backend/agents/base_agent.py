# File: backend/agents/base_agent.py
"""
Base agent class providing common functionality for all specialized agents.
Implements the agent interface and provides standard execution patterns.
"""

import asyncio
from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any, Dict, Optional
from uuid import UUID

from loguru import logger

from backend.models.schemas import AgentType, TaskStatus


class BaseAgent(ABC):
    """
    Abstract base class for all specialized retail agents.
    Provides common functionality and enforces agent contract.
    """

    def __init__(self, agent_type: AgentType, timeout_seconds: int = 300):
        """
        Initialize base agent.

        Args:
            agent_type: Type of agent from AgentType enum
            timeout_seconds: Maximum execution time in seconds
        """
        self.agent_type = agent_type
        self.name = agent_type.value
        self.timeout_seconds = timeout_seconds
        self._is_healthy = True

    @abstractmethod
    async def _execute_task(self, task_input: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute the agent-specific task logic.
        This method must be implemented by each agent.

        Args:
            task_input: Input data for the task

        Returns:
            Task execution results
        """
        pass

    async def execute_task(
        self, 
        task_id: str,
        task_input: Dict[str, Any],
        conversation_id: Optional[UUID] = None
    ) -> Dict[str, Any]:
        """
        Execute task with error handling, logging, and timeout management.

        Args:
            task_id: Unique task identifier
            task_input: Input data for the task  
            conversation_id: Associated conversation ID

        Returns:
            Task execution results with metadata
        """
        start_time = datetime.utcnow()

        try:
            logger.info(f"[{self.name}] Starting task {task_id}")

            # Validate input
            if not task_input:
                raise ValueError("Task input cannot be empty")

            # Execute with timeout
            result = await asyncio.wait_for(
                self._execute_task(task_input),
                timeout=self.timeout_seconds
            )

            end_time = datetime.utcnow()
            execution_time = (end_time - start_time).total_seconds()

            # Add execution metadata
            result_with_metadata = {
                "success": True,
                "execution_time": execution_time,
                "agent_type": self.agent_type.value,
                "task_id": task_id,
                "timestamp": end_time.isoformat(),
                **result
            }

            logger.info(f"[{self.name}] Completed task {task_id} in {execution_time:.2f}s")
            return result_with_metadata

        except asyncio.TimeoutError:
            logger.error(f"[{self.name}] Task {task_id} timed out after {self.timeout_seconds}s")
            return {
                "success": False,
                "error": "Task execution timed out",
                "error_type": "timeout",
                "agent_type": self.agent_type.value,
                "task_id": task_id,
                "execution_time": self.timeout_seconds,
                "timestamp": datetime.utcnow().isoformat()
            }

        except Exception as e:
            end_time = datetime.utcnow()
            execution_time = (end_time - start_time).total_seconds()

            logger.error(f"[{self.name}] Task {task_id} failed: {e}")
            return {
                "success": False,
                "error": str(e),
                "error_type": "execution_error",
                "agent_type": self.agent_type.value,
                "task_id": task_id,
                "execution_time": execution_time,
                "timestamp": end_time.isoformat()
            }

    async def health_check(self) -> bool:
        """
        Check if agent is healthy and ready to receive tasks.

        Returns:
            True if agent is healthy, False otherwise
        """
        try:
            # Perform basic health checks
            return self._is_healthy
        except Exception as e:
            logger.error(f"[{self.name}] Health check failed: {e}")
            return False

    def set_healthy(self, healthy: bool):
        """Set agent health status"""
        self._is_healthy = healthy
        status = "healthy" if healthy else "unhealthy"
        logger.info(f"[{self.name}] Agent marked as {status}")

    def _validate_required_fields(self, data: Dict[str, Any], required_fields: list) -> None:
        """
        Validate that required fields are present in input data.

        Args:
            data: Input data dictionary
            required_fields: List of required field names

        Raises:
            ValueError: If any required field is missing
        """
        missing_fields = [field for field in required_fields if field not in data]
        if missing_fields:
            raise ValueError(f"Missing required fields: {missing_fields}")

    def _safe_get(self, data: Dict[str, Any], key: str, default: Any = None) -> Any:
        """Safely get value from dictionary with default"""
        return data.get(key, default)

    def __repr__(self) -> str:
        return f"<{self.__class__.__name__}(type={self.agent_type.value})>"
