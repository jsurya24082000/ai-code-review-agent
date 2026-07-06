"""FastAPI application entry point."""

from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.database import init_db
from app.routes import github_webhook, repos, reviews, health, dashboard

logger = structlog.get_logger()
settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifecycle management."""
    logger.info("Starting AI Code Review Agent", env=settings.app_env)
    try:
        await init_db()
    except Exception as e:
        logger.warning("Database not available, running without DB", error=str(e))
    yield
    logger.info("Shutting down AI Code Review Agent")


app = FastAPI(
    title=settings.app_name,
    description="AI-powered code review and debugging agent using LangGraph and Gemini",
    version="0.1.0",
    lifespan=lifespan,
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routes
app.include_router(health.router, tags=["Health"])
app.include_router(repos.router, prefix="/api/repos", tags=["Repositories"])
app.include_router(reviews.router, prefix="/api/reviews", tags=["Reviews"])
app.include_router(github_webhook.router, prefix="/api/webhook", tags=["Webhook"])
app.include_router(dashboard.router, tags=["Dashboard"])
