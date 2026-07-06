"""GitHub API integration service."""

import os
import re
from pathlib import Path

import structlog
from github import Github, GithubException
from git import Repo as GitRepo

from app.config import get_settings

logger = structlog.get_logger()
settings = get_settings()


class GitHubService:
    """Service for interacting with GitHub API and git operations."""

    def __init__(self):
        self.github = Github(settings.github_token) if settings.github_token else None
        self.repos_dir = Path(settings.repos_dir)
        self.repos_dir.mkdir(parents=True, exist_ok=True)

    def parse_repo_url(self, url: str) -> str:
        """Parse repository URL or full name into owner/repo format."""
        # Handle full URLs
        match = re.match(r"(?:https?://github\.com/)?([^/]+/[^/]+?)(?:\.git)?$", url)
        if match:
            return match.group(1)
        # Handle owner/repo format
        if "/" in url and len(url.split("/")) == 2:
            return url
        raise ValueError(f"Invalid repository URL or name: {url}")

    async def get_repo_info(self, full_name: str) -> dict:
        """Get repository information from GitHub API."""
        if not self.github:
            raise RuntimeError("GitHub token not configured")

        try:
            repo = self.github.get_repo(full_name)
            return {
                "name": repo.name,
                "owner": repo.owner.login,
                "full_name": repo.full_name,
                "url": repo.html_url,
                "default_branch": repo.default_branch,
                "language": repo.language,
                "description": repo.description,
            }
        except GithubException as e:
            logger.error("Failed to fetch repo info", repo=full_name, error=str(e))
            raise

    async def clone_repo(self, full_name: str) -> int:
        """Clone repository locally and return file count."""
        repo_path = self.repos_dir / full_name.replace("/", "_")

        if repo_path.exists():
            # Pull latest
            return await self.pull_repo(full_name)

        clone_url = f"https://github.com/{full_name}.git"
        if settings.github_token:
            clone_url = f"https://{settings.github_token}@github.com/{full_name}.git"

        logger.info("Cloning repository", repo=full_name, path=str(repo_path))
        GitRepo.clone_from(clone_url, str(repo_path), depth=1)

        return self._count_source_files(repo_path)

    async def pull_repo(self, full_name: str) -> int:
        """Pull latest changes for a repository."""
        repo_path = self.repos_dir / full_name.replace("/", "_")

        if not repo_path.exists():
            return await self.clone_repo(full_name)

        logger.info("Pulling latest changes", repo=full_name)
        repo = GitRepo(str(repo_path))
        origin = repo.remotes.origin
        origin.pull()

        return self._count_source_files(repo_path)

    def get_repo_path(self, full_name: str) -> Path:
        """Get local path for a repository."""
        return self.repos_dir / full_name.replace("/", "_")

    def get_file_content(self, full_name: str, file_path: str) -> str | None:
        """Read file content from local clone."""
        repo_path = self.get_repo_path(full_name)
        target = repo_path / file_path

        if not target.exists() or not target.is_file():
            return None

        try:
            return target.read_text(encoding="utf-8", errors="replace")
        except Exception as e:
            logger.warning("Failed to read file", path=file_path, error=str(e))
            return None

    def get_source_files(self, full_name: str) -> list[str]:
        """Get list of source code files in the repository."""
        repo_path = self.get_repo_path(full_name)
        if not repo_path.exists():
            return []

        source_extensions = {
            ".py", ".js", ".ts", ".jsx", ".tsx", ".java", ".go", ".rs",
            ".rb", ".php", ".c", ".cpp", ".h", ".hpp", ".cs", ".swift",
            ".kt", ".scala", ".sql", ".sh", ".yaml", ".yml", ".toml",
        }

        files = []
        for path in repo_path.rglob("*"):
            if path.is_file() and path.suffix in source_extensions:
                # Skip hidden directories and common non-source
                rel_path = path.relative_to(repo_path)
                parts = rel_path.parts
                if any(p.startswith(".") or p in ("node_modules", "venv", "__pycache__", "dist", "build") for p in parts):
                    continue
                files.append(str(rel_path))

        return sorted(files)

    async def create_pr_comment(self, full_name: str, pr_number: int, body: str):
        """Post a review comment on a pull request."""
        if not self.github:
            logger.warning("GitHub token not configured, skipping PR comment")
            return

        repo = self.github.get_repo(full_name)
        pr = repo.get_pull(pr_number)
        pr.create_issue_comment(body)
        logger.info("Posted PR comment", repo=full_name, pr=pr_number)

    async def create_pr_review(
        self, full_name: str, pr_number: int, comments: list[dict], body: str
    ):
        """Create a full PR review with inline comments."""
        if not self.github:
            logger.warning("GitHub token not configured, skipping PR review")
            return

        repo = self.github.get_repo(full_name)
        pr = repo.get_pull(pr_number)

        # Create review with inline comments
        pr.create_review(
            body=body,
            event="COMMENT",
            comments=[
                {
                    "path": c["path"],
                    "position": c.get("position", 1),
                    "body": c["body"],
                }
                for c in comments
            ],
        )
        logger.info("Created PR review", repo=full_name, pr=pr_number, comments=len(comments))

    def _count_source_files(self, repo_path: Path) -> int:
        """Count source files in a repository."""
        source_extensions = {
            ".py", ".js", ".ts", ".jsx", ".tsx", ".java", ".go", ".rs",
            ".rb", ".php", ".c", ".cpp", ".h", ".hpp", ".cs",
        }
        count = 0
        for path in repo_path.rglob("*"):
            if path.is_file() and path.suffix in source_extensions:
                rel_parts = path.relative_to(repo_path).parts
                if not any(p.startswith(".") or p in ("node_modules", "venv", "__pycache__") for p in rel_parts):
                    count += 1
        return count
