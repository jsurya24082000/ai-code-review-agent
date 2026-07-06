"""Agent state definitions for LangGraph."""

from dataclasses import dataclass, field
from typing import Any


@dataclass
class ReviewState:
    """State passed between agent nodes during code review."""

    # Input
    repo_full_name: str = ""
    branch: str = "main"
    files_to_review: list[str] = field(default_factory=list)
    pr_number: int | None = None

    # Processing
    current_file: str = ""
    current_content: str = ""
    files_reviewed: list[str] = field(default_factory=list)
    all_findings: list[dict] = field(default_factory=list)
    context_chunks: list[dict] = field(default_factory=list)

    # Output
    summary: str = ""
    pr_comment: str = ""
    test_results: dict = field(default_factory=dict)
    error: str | None = None

    # Control
    should_run_tests: bool = False
    should_post_comment: bool = False
    iteration: int = 0
    max_files: int = 50
