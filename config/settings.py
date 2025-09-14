# File: config/settings.py
"""
Application configuration settings using Pydantic Settings.
Manages environment variables and configuration validation.
"""

import os
from typing import Optional

from pydantic import Field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings loaded from environment variables"""

    redis_host: str = "localhost"
    redis_port: int = 6379
    redis_password: str | None = None  # add this
    # Database Configuration
    database_url: str = Field(
        default="postgresql://aura_user:aura_password@localhost:5432/aura_db",
        description="PostgreSQL database connection URL"
    )
    redis_url: str = Field(
        default="redis://localhost:6379/0",
        description="Redis connection URL"
    )

    # LLM Configuration
    groq_api_key: str = Field(
        ...,
        description="Groq API key for LLM integration"
    )
    llm_model: str = Field(
        default="llama3-8b-8192",
        description="LLM model identifier"
    )

    # Security Configuration
    secret_key: str = Field(
        ...,
        description="Secret key for JWT token generation"
    )
    algorithm: str = Field(
        default="HS256",
        description="Algorithm for JWT token encoding"
    )
    access_token_expire_minutes: int = Field(
        default=30,
        description="JWT token expiration time in minutes"
    )

    # Application Configuration
    environment: str = Field(
        default="development",
        description="Application environment (development, production, testing)"
    )
    debug: bool = Field(
        default=True,
        description="Enable debug mode"
    )

    # Server Configuration
    backend_host: str = Field(
        default="0.0.0.0",
        description="Backend server host"
    )
    backend_port: int = Field(
        default=8000,
        description="Backend server port"
    )
    streamlit_port: int = Field(
        default=8501,
        description="Streamlit frontend port"
    )

    # Logging Configuration
    log_level: str = Field(
        default="INFO",
        description="Logging level"
    )

    # Agent Configuration
    max_task_timeout: int = Field(
        default=300,
        description="Maximum task execution timeout in seconds"
    )
    max_conversation_history: int = Field(
        default=50,
        description="Maximum conversation history items to keep in context"
    )

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False

    @property
    def is_development(self) -> bool:
        """Check if running in development mode"""
        return self.environment.lower() == "development"

    @property
    def is_production(self) -> bool:
        """Check if running in production mode"""
        return self.environment.lower() == "production"


# Global settings instance
settings = Settings()
