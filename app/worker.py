"""Celery worker for async task processing."""

import asyncio
import uuid
from datetime import datetime

import structlog
from celery import Celery
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.review import Review, ReviewFinding, ReviewStatus

settings = get_settings()
logger = structlog.get_logger()

celery_app = Celery(
    "code_review_worker",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
)


def get_sync_session():
    """Get synchronous database session for Celery tasks."""
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    engine = create_engine(settings.sync_database_url)
    SessionLocal = sessionmaker(bind=engine)
    return SessionLocal()


@celery_app.task(bind=True, max_retries=3)
def run_code_review_task(
    self,
    review_id: str | None,
    repo_full_name: str,
    branch: str = "main",
    files: list[str] | None = None,
    pr_number: int | None = None,
):
    """Celery task to run the full code review pipeline."""
    logger.info(
        "Worker: Starting review task",
        review_id=review_id,
        repo=repo_full_name,
    )

    db = get_sync_session()

    try:
        # Update review status
        review = None
        if review_id:
            review = db.query(Review).filter(Review.id == uuid.UUID(review_id)).first()
            if review:
                review.status = ReviewStatus.IN_PROGRESS.value
                review.started_at = datetime.utcnow()
                db.commit()

        # Run the agent pipeline
        from app.agent.graph import run_review

        final_state = asyncio.run(
            run_review(
                repo_full_name=repo_full_name,
                branch=branch,
                files=files,
                pr_number=pr_number,
                run_tests=True,
                post_comment=pr_number is not None,
            )
        )

        # Save findings to database
        if review:
            review.status = ReviewStatus.COMPLETED.value
            review.completed_at = datetime.utcnow()
            review.summary = final_state.summary
            review.files_reviewed = len(final_state.files_reviewed)
            review.findings_count = len(final_state.all_findings)

            for finding_data in final_state.all_findings:
                finding = ReviewFinding(
                    review_id=review.id,
                    file_path=finding_data.get("file_path", "unknown"),
                    line_start=finding_data.get("line_start"),
                    line_end=finding_data.get("line_end"),
                    severity=finding_data.get("severity", "medium"),
                    category=finding_data.get("category", "bug"),
                    title=finding_data.get("title", "Issue found"),
                    description=finding_data.get("description", ""),
                    suggestion=finding_data.get("suggestion"),
                    code_snippet=finding_data.get("code_snippet"),
                    fixed_code=finding_data.get("fixed_code"),
                    confidence=finding_data.get("confidence"),
                )
                db.add(finding)

            db.commit()

        logger.info(
            "Worker: Review complete",
            review_id=review_id,
            findings=len(final_state.all_findings),
        )

        return {
            "status": "completed",
            "findings_count": len(final_state.all_findings),
            "files_reviewed": len(final_state.files_reviewed),
        }

    except Exception as e:
        logger.error("Worker: Review failed", error=str(e), review_id=review_id)

        if review:
            review.status = ReviewStatus.FAILED.value
            db.commit()

        # Retry on transient failures
        raise self.retry(exc=e, countdown=60)

    finally:
        db.close()
