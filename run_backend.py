# File: run_backend.py
"""
Backend runner script for AURA AI Agent system.
Starts the FastAPI server with proper configuration.
"""

import uvicorn
from loguru import logger

from backend.core.logging import setup_logging
from config.settings import settings


def main():
    """Start the FastAPI backend server"""
    # Configure logging
    setup_logging()

    logger.info("Starting AURA AI Agent Backend Server")
    logger.info(f"Environment: {settings.environment}")
    logger.info(f"Debug mode: {settings.debug}")
    logger.info(f"Server will run on http://{settings.backend_host}:{settings.backend_port}")

    # Run the server
    uvicorn.run(
        "backend.main:app",
        host=settings.backend_host,
        port=settings.backend_port,
        reload=settings.is_development,
        log_config=None,  # Use our custom logging configuration
        access_log=False,  # Disable uvicorn access logs to reduce noise
    )


if __name__ == "__main__":
    main()
