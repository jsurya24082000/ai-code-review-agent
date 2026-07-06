"""Repository management endpoints."""

import uuid

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.repository import Repository
from app.services.github_service import GitHubService

router = APIRouter()


class ConnectRepoRequest(BaseModel):
    repo_url: str  # e.g., "https://github.com/owner/repo" or "owner/repo"


class RepoResponse(BaseModel):
    id: str
    name: str
    owner: str
    full_name: str
    url: str
    default_branch: str
    language: str | None
    description: str | None
    file_count: int

    class Config:
        from_attributes = True


@router.post("/connect", response_model=RepoResponse)
async def connect_repository(
    request: ConnectRepoRequest,
    db: AsyncSession = Depends(get_db),
):
    """Connect a GitHub repository for code review."""
    github = GitHubService()

    # Parse owner/repo from URL
    full_name = github.parse_repo_url(request.repo_url)

    # Check if already connected
    existing = await db.execute(
        select(Repository).where(Repository.full_name == full_name)
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail=f"Repository {full_name} already connected")

    # Fetch repo info from GitHub
    repo_info = await github.get_repo_info(full_name)

    # Clone and index the repository
    file_count = await github.clone_repo(full_name)

    # Create database record
    repo = Repository(
        name=repo_info["name"],
        owner=repo_info["owner"],
        full_name=full_name,
        url=repo_info["url"],
        default_branch=repo_info["default_branch"],
        language=repo_info.get("language"),
        description=repo_info.get("description"),
        file_count=file_count,
    )
    db.add(repo)
    await db.flush()

    return RepoResponse(
        id=str(repo.id),
        name=repo.name,
        owner=repo.owner,
        full_name=repo.full_name,
        url=repo.url,
        default_branch=repo.default_branch,
        language=repo.language,
        description=repo.description,
        file_count=repo.file_count,
    )


@router.get("/", response_model=list[RepoResponse])
async def list_repositories(db: AsyncSession = Depends(get_db)):
    """List all connected repositories."""
    result = await db.execute(select(Repository).order_by(Repository.created_at.desc()))
    repos = result.scalars().all()
    return [
        RepoResponse(
            id=str(r.id),
            name=r.name,
            owner=r.owner,
            full_name=r.full_name,
            url=r.url,
            default_branch=r.default_branch,
            language=r.language,
            description=r.description,
            file_count=r.file_count,
        )
        for r in repos
    ]


@router.post("/{repo_id}/sync")
async def sync_repository(repo_id: str, db: AsyncSession = Depends(get_db)):
    """Re-sync a repository (pull latest changes and re-index)."""
    result = await db.execute(
        select(Repository).where(Repository.id == uuid.UUID(repo_id))
    )
    repo = result.scalar_one_or_none()
    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found")

    github = GitHubService()
    file_count = await github.pull_repo(repo.full_name)
    repo.file_count = file_count

    return {"status": "synced", "file_count": file_count}
