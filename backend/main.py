# File: backend/main.py
"""
FastAPI application entry point for AURA AI Agent system.
Configures the web server, middleware, and application lifecycle.
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from loguru import logger

from backend.api.routes import router
from backend.core.database import db_manager
from backend.core.logging import setup_logging
from config.settings import settings


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifespan manager.
    Handles startup and shutdown procedures for the FastAPI application.
    """
    # Startup
    logger.info("Starting AURA AI Agent API server")
    try:
        # Initialize database connections
        await db_manager.initialize()
        logger.info("Database connections initialized successfully")

        # Log configuration
        logger.info(f"Running in {settings.environment} mode")
        logger.info(f"Debug mode: {settings.debug}")

        yield

    except Exception as e:
        logger.error(f"Failed to initialize application: {e}")
        raise
    finally:
        # Shutdown
        logger.info("Shutting down AURA AI Agent API server")
        await db_manager.shutdown()
        logger.info("Cleanup completed successfully")


# Create FastAPI application
app = FastAPI(
    title="AURA AI Agent API",
    description="Conversational AI system for multi-agent retail planning orchestration",
    version="0.1.0",
    docs_url="/docs" if settings.debug else None,
    redoc_url="/redoc" if settings.debug else None,
    lifespan=lifespan
)

# Add CORS middleware for frontend integration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:8501", "http://127.0.0.1:8501"],  # Streamlit frontend
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["*"],
)

# Include API routes
app.include_router(router, prefix="/api/v1")


# Root endpoint
@app.get("/", include_in_schema=False)
async def root():
    """Root endpoint with basic API information"""
    return JSONResponse({
        "message": "AURA AI Agent API",
        "version": "0.1.0",
        "status": "running",
        "docs_url": "/docs" if settings.debug else "disabled",
        "environment": settings.environment
    })

# Health check at root level
@app.get("/health", include_in_schema=False)
async def health():
    """Simple health check endpoint"""
    return JSONResponse({
        "status": "healthy",
        "service": "aura-ai-agent-api"
    })


if __name__ == "__main__":
    import uvicorn

    # Configure logging
    setup_logging()

    # Run the application
    uvicorn.run(
        "main:app",
        host=settings.backend_host,
        port=settings.backend_port,
        reload=settings.debug,
        log_config=None,  # Use our custom logging
        access_log=False,  # Disable uvicorn access logs
    )
