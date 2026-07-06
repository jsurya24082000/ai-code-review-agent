"""Tests for GitHub service."""

import pytest

from app.services.github_service import GitHubService


class TestParseRepoUrl:
    def test_full_url(self):
        svc = GitHubService()
        assert svc.parse_repo_url("https://github.com/owner/repo") == "owner/repo"

    def test_full_url_with_git(self):
        svc = GitHubService()
        assert svc.parse_repo_url("https://github.com/owner/repo.git") == "owner/repo"

    def test_short_format(self):
        svc = GitHubService()
        assert svc.parse_repo_url("owner/repo") == "owner/repo"

    def test_invalid_url(self):
        svc = GitHubService()
        with pytest.raises(ValueError):
            svc.parse_repo_url("invalid")

    def test_invalid_single_word(self):
        svc = GitHubService()
        with pytest.raises(ValueError):
            svc.parse_repo_url("justarepo")
