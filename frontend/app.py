# File: frontend/app.py
"""
Streamlit frontend application for AURA AI Agent system.
Provides a clean, minimal UI for interacting with the conversational AI backend.
"""

import asyncio
import json
from datetime import datetime
from typing import Dict, Any, Optional
from uuid import uuid4

import httpx
import streamlit as st
from loguru import logger


class AURAFrontend:
    """
    Streamlit frontend application for AURA AI Agent.
    Manages UI state, API communication, and user interactions.
    """

    def __init__(self):
        self.api_base_url = "http://localhost:8000/api/v1"
        self.session_id = self._get_or_create_session_id()

    def _get_or_create_session_id(self) -> str:
        """Get or create a session ID for conversation continuity"""
        if "session_id" not in st.session_state:
            st.session_state.session_id = str(uuid4())
        return st.session_state.session_id

    async def send_message(self, message: str, user_id: str = "demo_user") -> Optional[Dict[str, Any]]:
        """
        Send message to AURA API and return response.

        Args:
            message: User message to send
            user_id: User identifier

        Returns:
            API response or None if error
        """
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(
                    f"{self.api_base_url}/chat",
                    params={"user_id": user_id},
                    json={
                        "message": message,
                        "session_id": self.session_id
                    }
                )

                if response.status_code == 200:
                    return response.json()
                else:
                    logger.error(f"API error {response.status_code}: {response.text}")
                    return None

        except httpx.TimeoutException:
            logger.error("Request timed out")
            return None
        except Exception as e:
            logger.error(f"API request failed: {e}")
            return None

    async def get_health_status(self) -> Dict[str, Any]:
        """Check API health status"""
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.get(f"{self.api_base_url}/health")
                if response.status_code == 200:
                    return response.json()
                else:
                    return {"status": "unhealthy", "error": f"HTTP {response.status_code}"}
        except Exception as e:
            return {"status": "unreachable", "error": str(e)}

    def render_header(self):
        """Render application header"""
        st.set_page_config(
            page_title="AURA AI Agent",
            page_icon="🤖",
            layout="wide",
            initial_sidebar_state="collapsed"
        )

        # Header with logo and title
        col1, col2, col3 = st.columns([1, 2, 1])
        with col2:
            st.markdown("""
            <div style="text-align: center;">
                <h1>🤖 AURA AI Agent</h1>
                <p style="color: #666; font-size: 1.1em;">
                    Conversational AI for Multi-Agent Retail Planning
                </p>
            </div>
            """, unsafe_allow_html=True)

        st.divider()

    def render_sidebar(self):
        """Render sidebar with system information and controls"""
        with st.sidebar:
            st.header("🔧 System Status")

            # Health check
            if st.button("Check API Health", type="secondary"):
                with st.spinner("Checking API health..."):
                    health_status = asyncio.run(self.get_health_status())

                    if health_status.get("status") == "healthy":
                        st.success("✅ API is healthy")
                        if "services" in health_status:
                            for service, status in health_status["services"].items():
                                icon = "✅" if status == "healthy" else "⚠️" if status == "degraded" else "❌"
                                st.text(f"{icon} {service.title()}: {status}")
                    else:
                        st.error(f"❌ API Status: {health_status.get('status', 'unknown')}")
                        if "error" in health_status:
                            st.error(health_status["error"])

            st.divider()

            # Session information
            st.header("💬 Session Info")
            st.text(f"Session ID: {self.session_id[:8]}...")

            if st.button("New Session", type="secondary"):
                st.session_state.session_id = str(uuid4())
                st.session_state.messages = []
                st.rerun()

            st.divider()

            # Sample queries
            st.header("💡 Sample Queries")
            st.markdown("""
            **Try these examples:**

            🛍️ *"Create an assortment plan for summer 2025 with apparel and accessories, budget is $750,000"*

            📊 *"Optimize this plan to improve revenue and reduce risk"*

            🎯 *"Generate scenarios for Q4 holiday planning with $1M budget"*

            📈 *"What are the best practices for assortment planning?"*
            """)

    def render_chat_interface(self):
        """Render main chat interface"""
        # Initialize chat history
        if "messages" not in st.session_state:
            st.session_state.messages = []

        # Chat container
        chat_container = st.container()

        with chat_container:
            # Display chat history
            for message in st.session_state.messages:
                with st.chat_message(message["role"]):
                    st.markdown(message["content"])

                    # Show additional info for assistant messages
                    if message["role"] == "assistant" and "metadata" in message:
                        with st.expander("🔍 Execution Details", expanded=False):
                            metadata = message["metadata"]

                            col1, col2 = st.columns(2)
                            with col1:
                                if "intent_detected" in metadata:
                                    st.metric("Intent Detected", metadata["intent_detected"].replace("_", " ").title())
                                if "confidence" in metadata:
                                    st.metric("Confidence", f"{metadata['confidence']:.1%}")

                            with col2:
                                if "tasks_executed" in metadata:
                                    st.metric("Tasks Executed", len(metadata["tasks_executed"]))
                                if "response_time" in metadata:
                                    st.metric("Response Time", f"{metadata['response_time']:.1f}s")

                            # Show entities if any
                            if "entities_extracted" in metadata and metadata["entities_extracted"]:
                                st.json(metadata["entities_extracted"], expanded=False)

        # Chat input
        if prompt := st.chat_input("Ask me about retail planning and assortment optimization..."):
            # Add user message to chat history
            st.session_state.messages.append({"role": "user", "content": prompt})

            # Display user message immediately
            with st.chat_message("user"):
                st.markdown(prompt)

            # Get AI response
            with st.chat_message("assistant"):
                with st.spinner("🤔 AURA is thinking..."):
                    start_time = datetime.now()
                    response_data = asyncio.run(self.send_message(prompt))
                    response_time = (datetime.now() - start_time).total_seconds()

                if response_data:
                    # Display response
                    st.markdown(response_data["message"])

                    # Store assistant response with metadata
                    st.session_state.messages.append({
                        "role": "assistant", 
                        "content": response_data["message"],
                        "metadata": {
                            "intent_detected": response_data.get("intent_detected"),
                            "entities_extracted": response_data.get("entities_extracted", {}),
                            "tasks_executed": response_data.get("tasks_executed", []),
                            "response_time": response_time,
                            "conversation_id": str(response_data.get("conversation_id", ""))
                        }
                    })
                else:
                    error_message = "❌ Sorry, I encountered an issue processing your request. Please check that the API is running and try again."
                    st.error(error_message)
                    st.session_state.messages.append({
                        "role": "assistant", 
                        "content": error_message
                    })

            # Force rerun to update chat display
            st.rerun()

    def render_footer(self):
        """Render application footer"""
        st.divider()

        col1, col2, col3 = st.columns([1, 2, 1])
        with col2:
            st.markdown("""
            <div style="text-align: center; color: #666; font-size: 0.9em;">
                <p>
                    🚀 Built with FastAPI, LangGraph, and Streamlit<br>
                    💡 Powered by Groq API for intelligent conversations
                </p>
            </div>
            """, unsafe_allow_html=True)

    def run(self):
        """Run the Streamlit application"""
        try:
            # Render all components
            self.render_header()

            # Create columns for main content and sidebar
            main_col, sidebar_col = st.columns([4, 1])

            with main_col:
                self.render_chat_interface()

            with sidebar_col:
                pass  # Sidebar is handled by Streamlit's built-in sidebar

            # Render sidebar
            self.render_sidebar()

            # Render footer
            self.render_footer()

        except Exception as e:
            st.error(f"Application error: {e}")
            logger.error(f"Streamlit application error: {e}")


def main():
    """Main application entry point"""
    app = AURAFrontend()
    app.run()


if __name__ == "__main__":
    main()
