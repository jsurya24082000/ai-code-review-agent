"""Tests for the LangGraph agent pipeline."""

import pytest

from app.agent.state import ReviewState


class TestReviewState:
    def test_default_state(self):
        state = ReviewState()
        assert state.repo_full_name == ""
        assert state.files_to_review == []
        assert state.all_findings == []
        assert state.iteration == 0
        assert state.max_files == 50

    def test_state_with_values(self):
        state = ReviewState(
            repo_full_name="owner/repo",
            branch="feature",
            pr_number=42,
            should_run_tests=True,
        )
        assert state.repo_full_name == "owner/repo"
        assert state.branch == "feature"
        assert state.pr_number == 42
        assert state.should_run_tests is True
