# File: backend/agents/base_agent.py
"""
Enhanced Base Agent for AURA Retail Planning System
Provides common functionality for all specialized retail planning agents.
Implements the agent interface with retail-specific enhancements.
"""

import asyncio
from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any, Dict, List, Optional, Union
from uuid import UUID
import json
from enum import Enum

from loguru import logger

# Handle imports with fallbacks for compatibility
try:
    from backend.models.retail_schemas import ValidationResult
except ImportError:
    ValidationResult = None

try:
    from backend.models.schemas import AgentType, TaskStatus
except ImportError:
    # Define fallback enums if not available
    class AgentType(str, Enum):
        SEED_PLANNER = "seed_planner"
        BUY_PLANNER = "buy_planner" 
        PRE_ALLOCATOR = "pre_allocator"
        OPTIMIZER = "optimizer"
    
    class TaskStatus(str, Enum):
        PENDING = "pending"
        RUNNING = "running"
        COMPLETED = "completed"
        FAILED = "failed"
        TIMEOUT = "timeout"

class BaseAgent(ABC):
    """
    Enhanced abstract base class for all specialized retail agents.
    Provides common functionality and enforces agent contract with retail-specific features.
    """

    def __init__(
        self, 
        agent_type: Union[AgentType, str], 
        timeout_seconds: int = 300,
        retry_attempts: int = 3,
        enable_caching: bool = True
    ):
        """
        Initialize enhanced base agent.

        Args:
            agent_type: Type of agent from AgentType enum or string
            timeout_seconds: Maximum execution time in seconds
            retry_attempts: Number of retry attempts on failure
            enable_caching: Whether to enable result caching
        """
        self.agent_type = agent_type if isinstance(agent_type, str) else agent_type.value
        self.name = self.agent_type
        self.timeout_seconds = timeout_seconds
        self.retry_attempts = retry_attempts
        self.enable_caching = enable_caching
        self._is_healthy = True
        self._execution_count = 0
        self._success_count = 0
        self._error_count = 0
        self._total_execution_time = 0.0
        self._cache = {} if enable_caching else None
        
        # Retail-specific configuration
        self.business_rules = {}
        self.validation_rules = []
        self.performance_thresholds = {
            "max_execution_time": timeout_seconds * 0.8,
            "min_confidence_score": 0.7,
            "max_error_rate": 0.1
        }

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
        conversation_id: Optional[UUID] = None,
        retry_count: int = 0
    ) -> Dict[str, Any]:
        """
        Execute task with enhanced error handling, validation, and retry logic.

        Args:
            task_id: Unique task identifier
            task_input: Input data for the task  
            conversation_id: Associated conversation ID
            retry_count: Current retry attempt number

        Returns:
            Task execution results with comprehensive metadata
        """
        start_time = datetime.utcnow()
        self._execution_count += 1

        try:
            logger.info(f"[{self.name}] Starting task {task_id} (attempt {retry_count + 1}/{self.retry_attempts + 1})")

            # Enhanced input validation
            validation_result = await self._validate_task_input(task_input)
            if not validation_result["is_valid"]:
                raise ValueError(f"Input validation failed: {validation_result['errors']}")

            # Check cache if enabled
            if self._cache is not None:
                cache_key = self._generate_cache_key(task_input)
                if cache_key in self._cache:
                    logger.info(f"[{self.name}] Returning cached result for task {task_id}")
                    cached_result = self._cache[cache_key].copy()
                    cached_result.update({
                        "task_id": task_id,
                        "from_cache": True,
                        "timestamp": datetime.utcnow().isoformat()
                    })
                    return cached_result

            # Pre-execution hooks
            task_input = await self._pre_execution_hook(task_input)

            # Execute with timeout
            result = await asyncio.wait_for(
                self._execute_task(task_input),
                timeout=self.timeout_seconds
            )

            # Post-execution validation and processing
            result = await self._post_execution_hook(result, task_input)
            
            end_time = datetime.utcnow()
            execution_time = (end_time - start_time).total_seconds()

            # Update performance metrics
            self._success_count += 1
            self._total_execution_time += execution_time

            # Validate result format
            if not self._validate_result_format(result):
                logger.warning(f"[{self.name}] Result format validation failed for task {task_id}")

            # Add comprehensive metadata
            result_with_metadata = {
                "success": True,
                "execution_time": execution_time,
                "agent_type": self.agent_type,
                "agent_version": getattr(self, 'version', '1.0.0'),
                "task_id": task_id,
                "conversation_id": str(conversation_id) if conversation_id else None,
                "timestamp": end_time.isoformat(),
                "retry_count": retry_count,
                "from_cache": False,
                "performance_metrics": {
                    "total_executions": self._execution_count,
                    "success_rate": self._success_count / self._execution_count,
                    "average_execution_time": self._total_execution_time / self._execution_count
                },
                **result
            }

            # Cache result if enabled
            if self._cache is not None:
                cache_key = self._generate_cache_key(task_input)
                self._cache[cache_key] = result_with_metadata.copy()
                
                # Limit cache size
                if len(self._cache) > 100:
                    oldest_key = next(iter(self._cache))
                    del self._cache[oldest_key]

            logger.info(f"[{self.name}] Completed task {task_id} in {execution_time:.2f}s")
            return result_with_metadata

        except asyncio.TimeoutError:
            logger.error(f"[{self.name}] Task {task_id} timed out after {self.timeout_seconds}s")
            self._error_count += 1
            
            return self._create_error_response(
                task_id, "timeout", "Task execution timed out", 
                self.timeout_seconds, conversation_id, retry_count
            )

        except Exception as e:
            end_time = datetime.utcnow()
            execution_time = (end_time - start_time).total_seconds()
            self._error_count += 1

            logger.error(f"[{self.name}] Task {task_id} failed: {e}")

            # Retry logic for transient errors
            if (retry_count < self.retry_attempts and 
                self._should_retry_error(e) and 
                execution_time < self.timeout_seconds * 0.5):
                
                logger.info(f"[{self.name}] Retrying task {task_id} in 2 seconds...")
                await asyncio.sleep(2 ** retry_count)  # Exponential backoff
                
                return await self.execute_task(
                    task_id, task_input, conversation_id, retry_count + 1
                )

            return self._create_error_response(
                task_id, "execution_error", str(e), 
                execution_time, conversation_id, retry_count
            )

    async def _validate_task_input(self, task_input: Dict[str, Any]) -> Dict[str, Any]:
        """
        Enhanced task input validation with retail-specific checks.
        
        Args:
            task_input: Input data to validate
            
        Returns:
            Validation result with details
        """
        errors = []
        warnings = []

        # Basic validation
        if not task_input:
            errors.append("Task input cannot be empty")
            return {"is_valid": False, "errors": errors, "warnings": warnings}

        # Check for required fields (can be overridden by subclasses)
        required_fields = getattr(self, 'required_input_fields', [])
        for field in required_fields:
            if field not in task_input:
                errors.append(f"Missing required field: {field}")

        # Retail-specific validation
        await self._validate_retail_constraints(task_input, errors, warnings)

        # Business rule validation
        for rule_name, rule_func in self.business_rules.items():
            try:
                if not rule_func(task_input):
                    errors.append(f"Business rule violation: {rule_name}")
            except Exception as e:
                warnings.append(f"Business rule check failed for {rule_name}: {e}")

        return {
            "is_valid": len(errors) == 0,
            "errors": errors,
            "warnings": warnings,
            "quality_score": max(0.0, 1.0 - (len(errors) * 0.3 + len(warnings) * 0.1))
        }

    async def _validate_retail_constraints(
        self, 
        task_input: Dict[str, Any], 
        errors: List[str], 
        warnings: List[str]
    ):
        """
        Validate retail-specific constraints.
        Can be overridden by specific agent implementations.
        """
        # Budget validation
        budget = task_input.get('budget')
        if budget is not None:
            if budget <= 0:
                errors.append("Budget must be positive")
            elif budget > 50000000:  # $50M limit
                warnings.append("Budget exceeds typical retail planning amounts")

        # Categories validation
        categories = task_input.get('categories', [])
        if categories and not isinstance(categories, list):
            errors.append("Categories must be a list")
        elif categories and len(categories) == 0:
            errors.append("At least one category is required")

        # Season validation
        season = task_input.get('season')
        if season:
            valid_seasons = ['spring', 'summer', 'fall', 'winter', 'holiday', 'all_season']
            if season not in valid_seasons:
                warnings.append(f"Unusual season value: {season}")

    def _validate_result_format(self, result: Dict[str, Any]) -> bool:
        """
        Validate that the result has the expected format.
        Can be overridden by specific agent implementations.
        """
        if not isinstance(result, dict):
            return False

        # Check for basic required fields in results
        basic_fields = ['success'] if 'success' not in result else []
        return len(basic_fields) == 0

    async def _pre_execution_hook(self, task_input: Dict[str, Any]) -> Dict[str, Any]:
        """
        Pre-execution hook for preprocessing task input.
        Can be overridden by specific agent implementations.
        """
        # Default: ensure common fields have sensible defaults
        if 'timestamp' not in task_input:
            task_input['timestamp'] = datetime.utcnow().isoformat()
            
        return task_input

    async def _post_execution_hook(
        self, 
        result: Dict[str, Any], 
        original_input: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Post-execution hook for result processing.
        Can be overridden by specific agent implementations.
        """
        # Ensure success field is present
        if 'success' not in result:
            result['success'] = True

        # Add confidence score if not present
        if 'confidence_score' not in result:
            result['confidence_score'] = 0.8  # Default confidence

        return result

    def _should_retry_error(self, error: Exception) -> bool:
        """
        Determine if an error is retryable.
        Can be customized by specific agent implementations.
        """
        # Retry on common transient errors
        retryable_errors = (
            ConnectionError,
            TimeoutError,
            asyncio.TimeoutError
        )
        
        # Don't retry on validation errors
        non_retryable_errors = (
            ValueError,
            TypeError,
            KeyError
        )
        
        return (isinstance(error, retryable_errors) and 
                not isinstance(error, non_retryable_errors))

    def _generate_cache_key(self, task_input: Dict[str, Any]) -> str:
        """Generate cache key from task input"""
        # Create deterministic key from input (excluding timestamp)
        cache_input = {k: v for k, v in task_input.items() 
                      if k not in ['timestamp', 'task_id', 'conversation_id']}
        
        try:
            return str(hash(json.dumps(cache_input, sort_keys=True)))
        except (TypeError, ValueError):
            # Fallback for non-serializable inputs
            return str(hash(str(cache_input)))

    def _create_error_response(
        self, 
        task_id: str, 
        error_type: str, 
        error_message: str, 
        execution_time: float,
        conversation_id: Optional[UUID] = None,
        retry_count: int = 0
    ) -> Dict[str, Any]:
        """Create standardized error response"""
        
        return {
            "success": False,
            "error": error_message,
            "error_type": error_type,
            "agent_type": self.agent_type,
            "agent_version": getattr(self, 'version', '1.0.0'),
            "task_id": task_id,
            "conversation_id": str(conversation_id) if conversation_id else None,
            "execution_time": execution_time,
            "retry_count": retry_count,
            "timestamp": datetime.utcnow().isoformat(),
            "performance_metrics": {
                "total_executions": self._execution_count,
                "error_rate": self._error_count / self._execution_count if self._execution_count > 0 else 0.0
            }
        }

    async def health_check(self) -> Dict[str, Any]:
        """
        Enhanced health check with performance metrics.

        Returns:
            Comprehensive health status and metrics
        """
        try:
            health_status = {
                "healthy": self._is_healthy,
                "agent_type": self.agent_type,
                "performance_metrics": {
                    "total_executions": self._execution_count,
                    "success_count": self._success_count,
                    "error_count": self._error_count,
                    "success_rate": (self._success_count / self._execution_count 
                                   if self._execution_count > 0 else 1.0),
                    "average_execution_time": (self._total_execution_time / self._execution_count 
                                             if self._execution_count > 0 else 0.0)
                },
                "configuration": {
                    "timeout_seconds": self.timeout_seconds,
                    "retry_attempts": self.retry_attempts,
                    "caching_enabled": self.enable_caching,
                    "cache_size": len(self._cache) if self._cache else 0
                },
                "thresholds": self.performance_thresholds,
                "timestamp": datetime.utcnow().isoformat()
            }

            # Check performance thresholds
            performance_issues = []
            
            if self._execution_count > 10:  # Only check after some executions
                success_rate = self._success_count / self._execution_count
                avg_time = self._total_execution_time / self._execution_count
                
                if success_rate < (1.0 - self.performance_thresholds["max_error_rate"]):
                    performance_issues.append(f"Success rate below threshold: {success_rate:.2%}")
                    
                if avg_time > self.performance_thresholds["max_execution_time"]:
                    performance_issues.append(f"Average execution time exceeds threshold: {avg_time:.2f}s")

            health_status["performance_issues"] = performance_issues
            health_status["healthy"] = self._is_healthy and len(performance_issues) == 0

            return health_status

        except Exception as e:
            logger.error(f"[{self.name}] Health check failed: {e}")
            return {
                "healthy": False,
                "error": str(e),
                "agent_type": self.agent_type,
                "timestamp": datetime.utcnow().isoformat()
            }

    def set_healthy(self, healthy: bool, reason: Optional[str] = None):
        """Set agent health status with optional reason"""
        self._is_healthy = healthy
        status = "healthy" if healthy else "unhealthy"
        reason_text = f" - Reason: {reason}" if reason else ""
        logger.info(f"[{self.name}] Agent marked as {status}{reason_text}")

    def add_business_rule(self, name: str, rule_func: callable):
        """Add a business rule validation function"""
        self.business_rules[name] = rule_func
        logger.info(f"[{self.name}] Added business rule: {name}")

    def set_performance_threshold(self, metric: str, value: Union[int, float]):
        """Update performance threshold"""
        self.performance_thresholds[metric] = value
        logger.info(f"[{self.name}] Updated performance threshold {metric}: {value}")

    def clear_cache(self):
        """Clear the result cache"""
        if self._cache is not None:
            self._cache.clear()
            logger.info(f"[{self.name}] Cache cleared")

    def get_performance_summary(self) -> Dict[str, Any]:
        """Get performance summary statistics"""
        return {
            "executions": self._execution_count,
            "successes": self._success_count,
            "errors": self._error_count,
            "success_rate": (self._success_count / self._execution_count 
                           if self._execution_count > 0 else 1.0),
            "average_execution_time": (self._total_execution_time / self._execution_count 
                                     if self._execution_count > 0 else 0.0),
            "total_execution_time": self._total_execution_time,
            "cache_size": len(self._cache) if self._cache else 0
        }

    # Utility methods for subclasses
    def _validate_required_fields(self, data: Dict[str, Any], required_fields: List[str]) -> None:
        """
        Validate that required fields are present in input data.

        Args:
            data: Input data dictionary
            required_fields: List of required field names

        Raises:
            ValueError: If any required field is missing
        """
        missing_fields = [field for field in required_fields if field not in data or data[field] is None]
        if missing_fields:
            raise ValueError(f"Missing required fields: {missing_fields}")

    def _safe_get(self, data: Dict[str, Any], key: str, default: Any = None) -> Any:
        """Safely get value from dictionary with default"""
        return data.get(key, default)

    def _validate_numeric_field(
        self, 
        data: Dict[str, Any], 
        field: str, 
        min_value: Optional[float] = None,
        max_value: Optional[float] = None,
        required: bool = False
    ) -> Optional[float]:
        """
        Validate and return numeric field with optional bounds checking.
        
        Args:
            data: Input data dictionary
            field: Field name to validate
            min_value: Minimum allowed value
            max_value: Maximum allowed value
            required: Whether field is required
            
        Returns:
            Validated numeric value or None
            
        Raises:
            ValueError: If validation fails
        """
        value = data.get(field)
        
        if value is None:
            if required:
                raise ValueError(f"Required numeric field '{field}' is missing")
            return None
            
        try:
            value = float(value)
        except (ValueError, TypeError):
            raise ValueError(f"Field '{field}' must be numeric, got {type(value).__name__}")
            
        if min_value is not None and value < min_value:
            raise ValueError(f"Field '{field}' must be >= {min_value}, got {value}")
            
        if max_value is not None and value > max_value:
            raise ValueError(f"Field '{field}' must be <= {max_value}, got {value}")
            
        return value

    def __repr__(self) -> str:
        return (f"<{self.__class__.__name__}("
                f"type={self.agent_type}, "
                f"executions={self._execution_count}, "
                f"success_rate={self._success_count/self._execution_count if self._execution_count > 0 else 1.0:.2%})>")

    def __str__(self) -> str:
        return f"{self.__class__.__name__} ({self.agent_type})"