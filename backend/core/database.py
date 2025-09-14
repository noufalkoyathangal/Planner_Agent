# File: backend/core/database.py
"""
Database connection and session management.
Handles PostgreSQL and Redis connections with proper cleanup.
"""

import asyncio
from contextlib import asynccontextmanager
from typing import AsyncGenerator

import redis.asyncio as redis
from loguru import logger
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool
from sqlalchemy import text

from config.settings import settings


class DatabaseManager:
    """
    Manages database connections and provides session contexts.
    Handles both PostgreSQL (via SQLAlchemy) and Redis connections.
    """

    def __init__(self):
        self.postgres_engine = None
        self.postgres_session_factory = None
        self.redis_client = None

    async def initialize(self):
        """Initialize database connections"""
        try:
            # Initialize PostgreSQL
            self.postgres_engine = create_async_engine(
                settings.database_url.replace("postgresql://", "postgresql+asyncpg://"),
                poolclass=NullPool,
                echo=settings.debug,
            )

            self.postgres_session_factory = async_sessionmaker(
                bind=self.postgres_engine,
                class_=AsyncSession,
                expire_on_commit=False
            )

            # Test PostgreSQL connection
            async with self.postgres_session_factory() as session:
                await session.execute(text("SELECT 1")) 
                logger.info("PostgreSQL connection established successfully")

            # Initialize Redis
            self.redis_client = redis.from_url(
                settings.redis_url,
                decode_responses=True,
                retry_on_timeout=True,
                socket_keepalive=True,
                socket_keepalive_options={},
                health_check_interval=30
            )

            # Test Redis connection
            await self.redis_client.ping()
            logger.info("Redis connection established successfully")

        except Exception as e:
            logger.error(f"Failed to initialize databases: {e}")
            raise

    async def shutdown(self):
        """Cleanup database connections"""
        try:
            if self.postgres_engine:
                await self.postgres_engine.dispose()
                logger.info("PostgreSQL connection closed")

            if self.redis_client:
                await self.redis_client.aclose()
                logger.info("Redis connection closed")

        except Exception as e:
            logger.error(f"Error during database shutdown: {e}")

    @asynccontextmanager
    async def get_postgres_session(self) -> AsyncGenerator[AsyncSession, None]:
        """Get PostgreSQL session with automatic cleanup"""
        if not self.postgres_session_factory:
            raise RuntimeError("Database not initialized. Call initialize() first.")

        async with self.postgres_session_factory() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    async def get_redis_client(self) -> redis.Redis:
        """Get Redis client"""
        if not self.redis_client:
            raise RuntimeError("Redis not initialized. Call initialize() first.")
        return self.redis_client


# Global database manager instance
db_manager = DatabaseManager()


# Convenience functions for dependency injection
async def get_postgres_session() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency for PostgreSQL session"""
    async with db_manager.get_postgres_session() as session:
        yield session


async def get_redis_client() -> redis.Redis:
    """FastAPI dependency for Redis client"""
    return await db_manager.get_redis_client()
