"""GitHub webhook handler for automatic PR reviews."""

import hashlib
import hmac

import structlog
from fastapi import APIRouter, Request, HTTPException, Header

from app.config import get_settings
from app.worker import run_code_review_task

logger = structlog.get_logger()
settings = get_settings()

router = APIRouter()


def verify_signature(payload: bytes, signature: str) -> bool:
    """Verify GitHub webhook signature."""
    if not settings.github_webhook_secret:
        return True  # Skip verification in dev

    expected = hmac.new(
        settings.github_webhook_secret.encode(),
        payload,
        hashlib.sha256,
    ).hexdigest()

    return hmac.compare_digest(f"sha256={expected}", signature)


@router.post("/github")
async def github_webhook(
    request: Request,
    x_github_event: str = Header(None),
    x_hub_signature_256: str = Header(None),
):
    """Handle GitHub webhook events (PR opened/synchronized)."""
    payload = await request.body()

    # Verify signature
    if x_hub_signature_256 and not verify_signature(payload, x_hub_signature_256):
        raise HTTPException(status_code=401, detail="Invalid signature")

    data = await request.json()
    event = x_github_event

    logger.info("Received GitHub webhook", event=event)

    if event == "pull_request":
        action = data.get("action")
        if action in ("opened", "synchronize"):
            pr = data["pull_request"]
            repo = data["repository"]

            logger.info(
                "Processing PR review",
                repo=repo["full_name"],
                pr_number=pr["number"],
                action=action,
            )

            # Queue review task
            run_code_review_task.delay(
                review_id=None,  # Will be created by worker
                repo_full_name=repo["full_name"],
                branch=pr["head"]["ref"],
                pr_number=pr["number"],
                files=None,
            )

            return {"status": "queued", "pr": pr["number"]}

    return {"status": "ignored", "event": event}
