# File: backend/agents/orchestrator.py
"""
AURA Orchestrator using LangGraph for multi-agent workflow coordination.
Manages agent execution, state transitions, and workflow orchestration.
"""

import asyncio
from datetime import datetime
from typing import Any, Dict, List, Optional, TypedDict
from uuid import UUID, uuid4

from langgraph.graph import StateGraph, END
from loguru import logger
from sqlalchemy.ext.asyncio import AsyncSession

from backend.agents import AGENT_REGISTRY
from backend.core.database import get_postgres_session
from backend.models.database import AgentTask
from backend.models.schemas import AgentType, IntentType, TaskStatus
from backend.services.llm_service import llm_service
from typing import Annotated
# from langgraph.graph import add_messages

class WorkflowState(TypedDict):
    """State maintained throughout the workflow execution"""
    conversation_id: str  # store as plain string
    user_input: str
    intent: IntentType
    entities: Dict[str, Any]
    confidence: float
    tasks: List[Dict[str, Any]]   # 👈 add this
    agent_results: List[Dict[str, Any]]
    current_task: Optional[str]
    error_message: Optional[str]
    final_response: Optional[str]


class AURAOrchestrator:
    """
    Main orchestrator for AURA system using LangGraph.
    Coordinates multi-agent workflows and manages conversation state.
    """

    def __init__(self):
        self.workflow = self._build_workflow()
        self.agents = AGENT_REGISTRY

    def _build_workflow(self) -> StateGraph:
        """
        Build the LangGraph workflow for agent orchestration.
        Defines the flow from intent classification to response generation.
        """
        workflow = StateGraph(WorkflowState)

        # Add nodes
        workflow.add_node("classify_intent", self._classify_intent)
        workflow.add_node("decompose_tasks", self._decompose_tasks)  
        workflow.add_node("execute_agents", self._execute_agents)
        workflow.add_node("generate_response", self._generate_response)
        workflow.add_node("handle_error", self._handle_error)

        # Define the flow
        workflow.set_entry_point("classify_intent")

        workflow.add_edge("classify_intent", "decompose_tasks")
        workflow.add_edge("decompose_tasks", "execute_agents")
        workflow.add_edge("execute_agents", "generate_response")
        workflow.add_edge("generate_response", END)
        workflow.add_edge("handle_error", END)

        # Add conditional edges for error handling
        workflow.add_conditional_edges(
            "execute_agents",
            self._should_handle_error,
            {
                True: "handle_error",
                False: "generate_response"
            }
        )

        return workflow.compile()

    async def process_conversation(
        self,
        user_input: str,
        conversation_id: Optional[UUID] = None,
        user_id: str = "default_user"
    ) -> Dict[str, Any]:
        """
        Process a complete conversation turn through the workflow.

        Args:
            user_input: User's message
            conversation_id: Optional conversation context
            user_id: User identifier

        Returns:
            Complete workflow execution result
        """
        try:
            # Initialize workflow state
            initial_state = WorkflowState(
                conversation_id= str(conversation_id or uuid4()),
                user_input=user_input,
                intent=IntentType.GET_INSIGHTS,  # Default intent
                entities={},
                confidence=0.0,
                agent_results=[],
                current_task=None,
                error_message=None,
                final_response=None
            )

            logger.info(f"Starting workflow for conversation {conversation_id}")

            # Execute workflow
            final_state = await self.workflow.ainvoke(initial_state)

            # Return results
            return {
                "success": True,
                "response": final_state.get("final_response", "No response generated"),
                "intent": final_state.get("intent", IntentType.GET_INSIGHTS).value,
                "entities": final_state.get("entities", {}),
                "confidence": final_state.get("confidence", 0.0),
                "agent_results": final_state.get("agent_results", []),
                "conversation_id": final_state.get("conversation_id")
            }

        except Exception as e:
            logger.error(f"Workflow execution failed: {e}")
            return {
                "success": False,
                "response": "I encountered an error processing your request. Please try again.",
                "error": str(e),
                "conversation_id": conversation_id
            }

    # async def _classify_intent(self, state: WorkflowState) -> WorkflowState:
    #     """
    #     Classify user intent and extract entities using LLM service.
    #     First step in the workflow pipeline.
    #     """
    #     try:
    #         logger.info("Classifying user intent")

    #         intent, entities, confidence = await llm_service.classify_intent_and_extract_entities(
    #             state["user_input"]
    #         )

    #         # Update state
    #         state["intent"] = intent
    #         state["entities"] = entities  
    #         state["confidence"] = confidence

    #         logger.info(f"Intent classified: {intent.value} (confidence: {confidence:.2f})")
    #         return state

    #     except Exception as e:
    #         logger.error(f"Intent classification failed: {e}")
    #         state["error_message"] = f"Intent classification error: {e}"
    #         return state
    async def _classify_intent(self, state: WorkflowState) -> Dict:
        try:
            logger.info("Classifying user intent")

            intent, entities, confidence = await llm_service.classify_intent_and_extract_entities(
                state["user_input"]
            )

            logger.info(f"Intent classified: {intent.value} (confidence: {confidence:.2f})")

            # Return only updated fields
            return {
                "intent": intent,
                "entities": entities,
                "confidence": confidence,
            }

        except Exception as e:
            logger.error(f"Intent classification failed: {e}")
            return {"error_message": f"Intent classification error: {e}"}

    # async def _decompose_tasks(self, state: WorkflowState) -> WorkflowState:
    #     """
    #     Decompose user intent into specific agent tasks.
    #     Creates execution plan for the required agents.
    #     """
    #     try:
    #         logger.info(f"Decomposing tasks for intent: {state['intent'].value}")

    #         intent = state["intent"]
    #         entities = state["entities"]

    #         # Define task decomposition logic
    #         tasks = []

    #         if intent == IntentType.CREATE_ASSORTMENT:
    #             tasks = [{
    #                 "agent_type": AgentType.SEED_PLANNER,
    #                 "task_data": {
    #                     "season": entities.get("season", "current"),
    #                     "categories": entities.get("categories", ["apparel"]),
    #                     "budget": entities.get("budget", 500000),
    #                     "constraints": entities
    #                 }
    #             }]

    #         elif intent == IntentType.OPTIMIZE_PLAN:
    #             # For optimization, we might need to create a base plan first
    #             tasks = [
    #                 {
    #                     "agent_type": AgentType.SEED_PLANNER,
    #                     "task_data": {
    #                         "season": entities.get("season", "current"),
    #                         "categories": entities.get("categories", ["apparel"]),
    #                         "budget": entities.get("budget", 500000),
    #                         "constraints": entities
    #                     }
    #                 },
    #                 {
    #                     "agent_type": AgentType.OPTIMIZER,
    #                     "task_data": {
    #                         "base_plan": {},  # Will be populated from previous task
    #                         "optimization_goals": ["revenue", "margin"],
    #                         "constraints": entities
    #                     }
    #                 }
    #             ]

    #         elif intent == IntentType.GET_INSIGHTS:
    #             # For insights, create a basic plan to analyze
    #             tasks = [{
    #                 "agent_type": AgentType.SEED_PLANNER,
    #                 "task_data": {
    #                     "season": entities.get("season", "current"),
    #                     "categories": entities.get("categories", ["apparel"]),
    #                     "budget": entities.get("budget", 500000),
    #                     "constraints": entities
    #                 }
    #             }]

    #         # Store tasks in state for execution
    #         state["tasks"] = tasks

    #         logger.info(f"Decomposed into {len(tasks)} tasks")
    #         return state

    #     except Exception as e:
    #         logger.error(f"Task decomposition failed: {e}")
    #         state["error_message"] = f"Task decomposition error: {e}"
    #         return state
    async def _decompose_tasks(self, state: WorkflowState) -> Dict:
        try:
            logger.info(f"Decomposing tasks for intent: {state['intent'].value}")
            intent = state["intent"]
            entities = state["entities"]

            tasks = []

            if intent == IntentType.CREATE_ASSORTMENT:
                tasks = [{
                    "agent_type": AgentType.SEED_PLANNER,
                    "task_data": {
                        "season": entities.get("season", "current"),
                        "categories": entities.get("categories", ["apparel"]),
                        "budget": entities.get("budget", 500000),
                        "constraints": entities,
                    },
                }]

            elif intent == IntentType.OPTIMIZE_PLAN:
                tasks = [
                    {
                        "agent_type": AgentType.SEED_PLANNER,
                        "task_data": {
                            "season": entities.get("season", "current"),
                            "categories": entities.get("categories", ["apparel"]),
                            "budget": entities.get("budget", 500000),
                            "constraints": entities,
                        },
                    },
                    {
                        "agent_type": AgentType.OPTIMIZER,
                        "task_data": {
                            "base_plan": {},  # will be filled later
                            "optimization_goals": ["revenue", "margin"],
                            "constraints": entities,
                        },
                    },
                ]

            elif intent == IntentType.GET_INSIGHTS:
                tasks = [{
                    "agent_type": AgentType.SEED_PLANNER,
                    "task_data": {
                        "season": entities.get("season", "current"),
                        "categories": entities.get("categories", ["apparel"]),
                        "budget": entities.get("budget", 500000),
                        "constraints": entities,
                    },
                }]

            logger.info(f"Decomposed into {len(tasks)} tasks")
            return {"tasks": tasks}

        except Exception as e:
            logger.error(f"Task decomposition failed: {e}")
            return {"error_message": f"Task decomposition error: {e}"}


    # async def _execute_agents(self, state: WorkflowState) -> WorkflowState:
    #     """
    #     Execute agent tasks in sequence, handling dependencies.
    #     Core execution engine for the workflow.
    #     """
    #     try:
    #         tasks = state.get("tasks", [])
    #         if not tasks:
    #             state["error_message"] = "No tasks to execute"
    #             return state

    #         logger.info(f"Executing {len(tasks)} agent tasks")

    #         results = []

    #         # Execute tasks sequentially (can be parallelized for independent tasks)
    #         for i, task_spec in enumerate(tasks):
    #             agent_type = task_spec["agent_type"]
    #             task_data = task_spec["task_data"]

    #             # Get agent instance
    #             agent = self.agents.get(agent_type.value)
    #             if not agent:
    #                 raise ValueError(f"Agent not found: {agent_type.value}")

    #             # Generate task ID
    #             task_id = f"task_{i+1}_{uuid4().hex[:8]}"

    #             # If this is an optimization task, inject previous results
    #             if agent_type == AgentType.OPTIMIZER and results:
    #                 task_data["base_plan"] = results[-1]  # Use most recent result

    #             # Execute agent task
    #             result = await agent.execute_task(
    #                 task_id=task_id,
    #                 task_input=task_data,
    #                 conversation_id=state.get("conversation_id")
    #             )

    #             results.append(result)

    #             # Store task execution in database
    #             await self._store_agent_task(
    #                 state.get("conversation_id"),
    #                 agent_type,
    #                 state["intent"],
    #                 task_data,
    #                 result
    #             )

    #         # Update state with results
    #         state["agent_results"] = results

    #         logger.info(f"Completed {len(results)} agent tasks")
    #         return state

    #     except Exception as e:
    #         logger.error(f"Agent execution failed: {e}")
    #         state["error_message"] = f"Agent execution error: {e}"
    #         return state

    async def _execute_agents(self, state: WorkflowState) -> Dict:
        try:
            tasks = state.get("tasks", [])
            if not tasks:
                return {"error_message": "No tasks to execute"}

            logger.info(f"Executing {len(tasks)} agent tasks")
            results = []

            for i, task_spec in enumerate(tasks):
                agent_type = task_spec["agent_type"]
                task_data = task_spec["task_data"]

                agent = self.agents.get(agent_type.value)
                if not agent:
                    raise ValueError(f"Agent not found: {agent_type.value}")

                task_id = f"task_{i+1}_{uuid4().hex[:8]}"

                if agent_type == AgentType.OPTIMIZER and results:
                    task_data["base_plan"] = results[-1]

                result = await agent.execute_task(
                    task_id=task_id,
                    task_input=task_data,
                    conversation_id=state.get("conversation_id"),
                )
                results.append(result)

                await self._store_agent_task(
                    state.get("conversation_id"),
                    agent_type,
                    state["intent"],
                    task_data,
                    result,
                )

            logger.info(f"Completed {len(results)} agent tasks")
            return {"agent_results": results}

        except Exception as e:
            logger.error(f"Agent execution failed: {e}")
            return {"error_message": f"Agent execution error: {e}"}

    # async def _generate_response(self, state: WorkflowState) -> WorkflowState:
    #     """
    #     Generate final natural language response from agent results.
    #     Final step in the successful workflow execution.
    #     """
    #     try:
    #         logger.info("Generating final response")

    #         intent = state["intent"]
    #         agent_results = state["agent_results"]
    #         entities = state["entities"]

    #         # Generate response using LLM service
    #         response = await llm_service.generate_response(
    #             intent=intent,
    #             agent_results=agent_results,
    #             conversation_context={"entities": entities}
    #         )

    #         state["final_response"] = response

    #         logger.info("Response generated successfully")
    #         return state

    #     except Exception as e:
    #         logger.error(f"Response generation failed: {e}")
    #         state["error_message"] = f"Response generation error: {e}"
    #         return state
    # async def _generate_response(self, state: WorkflowState) -> Dict:
    #     try:
    #         logger.info("Generating final response")
    #         response = await llm_service.generate_response(
    #             intent=state["intent"],
    #             agent_results=state["agent_results"],
    #             conversation_context={"entities": state["entities"]},
    #         )
    #         logger.info("Response generated successfully")
    #         return {"final_response": response}

    #     except Exception as e:
    #         logger.error(f"Response generation failed: {e}")
    #         return {"error_message": f"Response generation error: {e}"}
    async def _generate_response(self, state: WorkflowState) -> Dict:
        try:
            if state.get("error_message"):
                # Friendly fallback response
                return {
                    "final_response": (
                        "I encountered an issue processing your request. "
                        "Please try rephrasing your question or contact support if the problem persists."
                    )
                }

            response = await llm_service.generate_response(
                intent=state["intent"],
                agent_results=state["agent_results"],
                conversation_context={"entities": state["entities"]},
            )
            return {"final_response": response}

        except Exception as e:
            logger.error(f"Response generation failed: {e}")
            return {"error_message": f"Response generation error: {e}"}



    async def _handle_error(self, state: WorkflowState) -> WorkflowState:
        """
        Handle errors and generate appropriate error responses.
        Error handling node in the workflow.
        """
        error_message = state.get("error_message", "Unknown error occurred")
        logger.error(f"Handling workflow error: {error_message}")

        # Generate user-friendly error response
        # state["final_response"] = (
        #     "I encountered an issue processing your request. "
        #     "Please try rephrasing your question or contact support if the problem persists."
        # )

        # return state
        return {"error_message": error_message}

    def _should_handle_error(self, state: WorkflowState) -> bool:
        """Conditional edge function to determine if error handling is needed"""
        return state.get("error_message") is not None

    async def _store_agent_task(
        self,
        conversation_id: Optional[UUID],
        agent_type: AgentType,
        intent_type: IntentType,
        task_input: Dict[str, Any],
        task_result: Dict[str, Any]
    ):
        """Store agent task execution in database for tracking"""
        if not conversation_id:
            return  # Skip storage if no conversation context

        try:
            async for db in get_postgres_session():
                task = AgentTask(
                    conversation_id=conversation_id,
                    agent_type=agent_type.value,
                    intent_type=intent_type.value,
                    task_input=task_input,
                    task_output=task_result,
                    status=TaskStatus.COMPLETED.value if task_result.get("success") else TaskStatus.FAILED.value,
                    error_message=task_result.get("error") if not task_result.get("success") else None,
                    completed_at=datetime.utcnow()
                )

                db.add(task)
                await db.commit()

        except Exception as e:
            logger.error(f"Failed to store agent task: {e}")
            # Don't raise - storage failure shouldn't break workflow


# Global orchestrator instance
aura_orchestrator = AURAOrchestrator()
