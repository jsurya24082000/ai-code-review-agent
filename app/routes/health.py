"""Health check endpoints."""

from fastapi import APIRouter

router = APIRouter()


@router.get("/health")
async def health_check():
    """Basic health check."""
    return {"status": "healthy", "service": "ai-code-review-agent"}


@router.get("/health/ready")
async def readiness_check():
    """Readiness check including dependencies."""
    # TODO: Check DB and Redis connectivity
    return {"status": "ready"}
