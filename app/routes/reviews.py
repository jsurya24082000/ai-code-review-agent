"""Code review endpoints."""

import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.models.repository import Repository
from app.models.review import Review, ReviewFinding, ReviewStatus
from app.worker import run_code_review_task

router = APIRouter()


class ReviewRequest(BaseModel):
    repo_id: str
    branch: str | None = None
    pr_number: int | None = None
    files: list[str] | None = None  # Specific files to review; None = full repo


class FindingResponse(BaseModel):
    id: str
    file_path: str
    line_start: int | None
    line_end: int | None
    severity: str
    category: str
    title: str
    description: str
    suggestion: str | None
    code_snippet: str | None
    fixed_code: str | None
    confidence: float | None

    class Config:
        from_attributes = True


class ReviewResponse(BaseModel):
    id: str
    repository_id: str
    status: str
    pr_number: int | None
    branch: str | None
    summary: str | None
    files_reviewed: int
    findings_count: int
    findings: list[FindingResponse] | None = None
    created_at: str

    class Config:
        from_attributes = True


@router.post("/", response_model=ReviewResponse)
async def create_review(
    request: ReviewRequest,
    db: AsyncSession = Depends(get_db),
):
    """Trigger a code review for a repository."""
    # Verify repo exists
    result = await db.execute(
        select(Repository).where(Repository.id == uuid.UUID(request.repo_id))
    )
    repo = result.scalar_one_or_none()
    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found")

    # Create review record
    review = Review(
        repository_id=repo.id,
        branch=request.branch or repo.default_branch,
        pr_number=request.pr_number,
        status=ReviewStatus.PENDING.value,
    )
    db.add(review)
    await db.flush()

    # Queue the review task
    run_code_review_task.delay(
        review_id=str(review.id),
        repo_full_name=repo.full_name,
        branch=review.branch,
        files=request.files,
    )

    return ReviewResponse(
        id=str(review.id),
        repository_id=str(review.repository_id),
        status=review.status,
        pr_number=review.pr_number,
        branch=review.branch,
        summary=None,
        files_reviewed=0,
        findings_count=0,
        findings=None,
        created_at=review.created_at.isoformat(),
    )


@router.get("/{review_id}", response_model=ReviewResponse)
async def get_review(review_id: str, db: AsyncSession = Depends(get_db)):
    """Get review results."""
    result = await db.execute(
        select(Review)
        .where(Review.id == uuid.UUID(review_id))
        .options(selectinload(Review.findings))
    )
    review = result.scalar_one_or_none()
    if not review:
        raise HTTPException(status_code=404, detail="Review not found")

    findings = [
        FindingResponse(
            id=str(f.id),
            file_path=f.file_path,
            line_start=f.line_start,
            line_end=f.line_end,
            severity=f.severity,
            category=f.category,
            title=f.title,
            description=f.description,
            suggestion=f.suggestion,
            code_snippet=f.code_snippet,
            fixed_code=f.fixed_code,
            confidence=f.confidence,
        )
        for f in review.findings
    ]

    return ReviewResponse(
        id=str(review.id),
        repository_id=str(review.repository_id),
        status=review.status,
        pr_number=review.pr_number,
        branch=review.branch,
        summary=review.summary,
        files_reviewed=review.files_reviewed,
        findings_count=review.findings_count,
        findings=findings,
        created_at=review.created_at.isoformat(),
    )


@router.get("/", response_model=list[ReviewResponse])
async def list_reviews(
    repo_id: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    """List all reviews, optionally filtered by repository."""
    query = select(Review).order_by(Review.created_at.desc())
    if repo_id:
        query = query.where(Review.repository_id == uuid.UUID(repo_id))

    result = await db.execute(query)
    reviews = result.scalars().all()

    return [
        ReviewResponse(
            id=str(r.id),
            repository_id=str(r.repository_id),
            status=r.status,
            pr_number=r.pr_number,
            branch=r.branch,
            summary=r.summary,
            files_reviewed=r.files_reviewed,
            findings_count=r.findings_count,
            findings=None,
            created_at=r.created_at.isoformat(),
        )
        for r in reviews
    ]
