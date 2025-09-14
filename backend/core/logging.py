# File: backend/core/logging.py
"""
Logging configuration for the AURA application.
Uses Loguru for structured and enhanced logging capabilities.
"""

import sys
from pathlib import Path

from loguru import logger

from config.settings import settings


def setup_logging():
    """
    Configure application logging with appropriate levels and formats.
    Sets up file and console logging with rotation.
    """

    # Remove default logger
    logger.remove()

    # Console logging format
    console_format = (
        "<green>{time:YYYY-MM-DD HH:mm:ss.SSS}</green> | "
        "<level>{level: <8}</level> | "
        "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> | "
        "<level>{message}</level>"
    )

    # File logging format  
    file_format = (
        "{time:YYYY-MM-DD HH:mm:ss.SSS} | "
        "{level: <8} | "
        "{name}:{function}:{line} | "
        "{message}"
    )

    # Add console handler
    logger.add(
        sys.stderr,
        format=console_format,
        level=settings.log_level,
        colorize=True,
        backtrace=True,
        diagnose=True,
    )

    # Add file handler for all logs
    logs_dir = Path("logs")
    logs_dir.mkdir(exist_ok=True)

    logger.add(
        logs_dir / "aura.log",
        format=file_format,
        level="DEBUG",
        rotation="1 day",
        retention="1 month",
        compression="zip",
        backtrace=True,
        diagnose=True,
    )

    # Add separate error log file
    logger.add(
        logs_dir / "aura_errors.log", 
        format=file_format,
        level="ERROR",
        rotation="1 week",
        retention="1 month",
        compression="zip",
        backtrace=True,
        diagnose=True,
    )

    logger.info(f"Logging configured with level: {settings.log_level}")


# Custom logging functions for different contexts
def log_agent_execution(agent_type: str, task_id: str, message: str):
    """Log agent execution events"""
    logger.info(f"[AGENT:{agent_type}] Task {task_id}: {message}")


def log_conversation_event(session_id: str, event: str, details: str = ""):
    """Log conversation-related events"""
    logger.info(f"[CONVERSATION:{session_id}] {event}: {details}")


def log_database_event(operation: str, table: str, details: str = ""):
    """Log database operations"""
    logger.debug(f"[DATABASE:{table}] {operation}: {details}")


def log_api_request(method: str, endpoint: str, user_id: str = None, response_time: float = None):
    """Log API request details"""
    user_info = f" User: {user_id}" if user_id else ""
    time_info = f" ({response_time:.2f}ms)" if response_time else ""
    logger.info(f"[API] {method} {endpoint}{user_info}{time_info}")


# Initialize logging when module is imported
setup_logging()
