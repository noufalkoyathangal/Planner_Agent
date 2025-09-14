# File: backend/services/llm_service.py
"""
LLM service for integrating with Groq API and handling language model operations.
Provides intent classification, entity extraction, and response generation capabilities.
"""

import json
from typing import Any, Dict, List, Optional, Tuple

from langchain_groq import ChatGroq
from langchain.schema import HumanMessage, SystemMessage
from loguru import logger

from config.settings import settings
from backend.models.schemas import IntentType


class LLMService:
    """
    Service for Large Language Model operations using Groq API.
    Handles intent classification, entity extraction, and response generation.
    """

    def __init__(self):
        """Initialize LLM service with Groq client"""
        self.llm = ChatGroq(
            groq_api_key=settings.groq_api_key,
            model_name=settings.llm_model,
            temperature=0.1,  # Low temperature for consistent intent classification
            max_tokens=1000,
        )

        # Intent classification system prompt
        self.intent_system_prompt = """You are an expert retail planning AI assistant. Your job is to classify user intents related to retail assortment planning and optimization.

Available intents:
- create_assortment: User wants to create a new assortment plan
- optimize_plan: User wants to optimize existing plans or create scenarios  
- generate_po: User wants to generate purchase orders
- allocate_inventory: User wants to allocate inventory across stores
- analyze_performance: User wants to analyze performance metrics
- get_insights: User wants general insights or recommendations

Return ONLY a JSON object with this exact format:
{
    "intent": "intent_name",
    "confidence": 0.95,
    "entities": {
        "season": "summer",
        "categories": ["apparel", "accessories"], 
        "budget": 750000,
        "stores": ["store1", "store2"]
    }
}

Extract relevant entities like seasons, product categories, budget amounts, store names, etc."""

    async def classify_intent_and_extract_entities(self, user_input: str) -> Tuple[IntentType, Dict[str, Any], float]:
        """
        Classify user intent and extract entities from input text.

        Args:
            user_input: User's natural language input

        Returns:
            Tuple of (intent_type, entities_dict, confidence_score)
        """
        try:
            messages = [
                SystemMessage(content=self.intent_system_prompt),
                HumanMessage(content=f"Classify this user message: '{user_input}'")
            ]

            response = await self.llm.ainvoke(messages)
            response_text = response.content.strip()

            # Parse JSON response
            try:
                result = json.loads(response_text)
                intent_str = result.get("intent", "get_insights")
                confidence = result.get("confidence", 0.7)
                entities = result.get("entities", {})

                # Convert intent string to enum
                try:
                    intent = IntentType(intent_str)
                except ValueError:
                    logger.warning(f"Unknown intent '{intent_str}', defaulting to get_insights")
                    intent = IntentType.GET_INSIGHTS

                logger.info(f"Intent classified: {intent.value} (confidence: {confidence:.2f})")
                return intent, entities, confidence

            except json.JSONDecodeError as e:
                logger.error(f"Failed to parse LLM response as JSON: {e}")
                logger.debug(f"Raw response: {response_text}")
                return IntentType.GET_INSIGHTS, {}, 0.5

        except Exception as e:
            logger.error(f"Error in intent classification: {e}")
            return IntentType.GET_INSIGHTS, {}, 0.3

    async def generate_response(
        self, 
        intent: IntentType, 
        agent_results: List[Dict[str, Any]], 
        conversation_context: Optional[Dict[str, Any]] = None
    ) -> str:
        """
        Generate natural language response from agent results.

        Args:
            intent: Classified user intent
            agent_results: Results from agent executions  
            conversation_context: Current conversation context

        Returns:
            Generated response text
        """
        try:
            # Build context information
            context_info = ""
            if conversation_context:
                context_info = f"\nConversation context: {json.dumps(conversation_context, indent=2)}"

            # Build results summary
            results_summary = "\nAgent execution results:\n"
            for i, result in enumerate(agent_results, 1):
                results_summary += f"Result {i}: {json.dumps(result, indent=2, default=str)}\n"

            system_prompt = f"""You are AURA, an expert conversational AI assistant for retail planning. Generate a helpful, professional response to the user based on the intent and agent results.

Intent: {intent.value}
{context_info}
{results_summary}

Guidelines:
- Be conversational and helpful
- Use emojis and formatting to make responses engaging  
- Provide specific insights and recommendations
- If there are multiple scenarios, highlight the best option
- Always ask if the user needs help with next steps
- Keep responses concise but informative
- Use markdown formatting for better readability"""

            user_message = f"Generate a response for intent '{intent.value}' based on the provided agent results."

            messages = [
                SystemMessage(content=system_prompt),
                HumanMessage(content=user_message)
            ]

            response = await self.llm.ainvoke(messages)
            return response.content.strip()

        except Exception as e:
            logger.error(f"Error generating response: {e}")
            return "I apologize, but I encountered an issue generating a response. Please try rephrasing your question or contact support if the issue persists."

    async def generate_conversation_title(self, first_message: str) -> str:
        """
        Generate a concise title for the conversation based on the first message.

        Args:
            first_message: First user message in conversation

        Returns:
            Generated conversation title
        """
        try:
            system_prompt = """Generate a short, descriptive title (max 50 characters) for a conversation based on the user's first message. The title should capture the main topic or intent. Return only the title, no extra text."""

            messages = [
                SystemMessage(content=system_prompt),
                HumanMessage(content=f"Generate a title for this message: '{first_message}'")
            ]

            response = await self.llm.ainvoke(messages)
            title = response.content.strip().strip('"').strip("'")

            # Ensure title isn't too long
            if len(title) > 50:
                title = title[:47] + "..."

            return title

        except Exception as e:
            logger.error(f"Error generating conversation title: {e}")
            return "New Conversation"


# Global LLM service instance
llm_service = LLMService()
