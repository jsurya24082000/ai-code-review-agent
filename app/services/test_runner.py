"""Test runner service — runs tests locally and explains failures."""

import asyncio
import subprocess
from pathlib import Path

import structlog

from app.config import get_settings
from app.services.gemini_service import GeminiService

logger = structlog.get_logger()
settings = get_settings()


class TestRunnerService:
    """Service for running tests and analyzing failures."""

    def __init__(self):
        self.gemini = GeminiService()

    async def run_tests(self, repo_path: Path, test_command: str | None = None) -> dict:
        """Run tests in a repository and return results."""
        if not repo_path.exists():
            return {"success": False, "error": "Repository path does not exist"}

        # Auto-detect test command
        if not test_command:
            test_command = self._detect_test_command(repo_path)

        if not test_command:
            return {"success": False, "error": "Could not detect test framework"}

        logger.info("Running tests", path=str(repo_path), command=test_command)

        try:
            result = await asyncio.to_thread(
                subprocess.run,
                test_command,
                shell=True,
                cwd=str(repo_path),
                capture_output=True,
                text=True,
                timeout=300,  # 5 min timeout
            )

            output = result.stdout + "\n" + result.stderr
            passed = result.returncode == 0

            return {
                "success": passed,
                "return_code": result.returncode,
                "stdout": result.stdout[-5000:],  # Last 5000 chars
                "stderr": result.stderr[-5000:],
                "command": test_command,
            }
        except subprocess.TimeoutExpired:
            return {"success": False, "error": "Tests timed out after 300s"}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def explain_failure(self, test_result: dict, repo_path: Path) -> str:
        """Analyze test failure and provide explanation with fix suggestions."""
        if test_result.get("success"):
            return "All tests passed! ✅"

        output = test_result.get("stdout", "") + "\n" + test_result.get("stderr", "")

        # Try to extract relevant source code from failure
        source_code = self._extract_failing_source(output, repo_path)

        explanation = await self.gemini.explain_test_failure(output, source_code)
        return explanation

    def _detect_test_command(self, repo_path: Path) -> str | None:
        """Auto-detect the appropriate test command for a repository."""
        # Python (pytest)
        if (repo_path / "pytest.ini").exists() or (repo_path / "pyproject.toml").exists():
            if (repo_path / "pyproject.toml").exists():
                content = (repo_path / "pyproject.toml").read_text()
                if "pytest" in content:
                    return "python -m pytest -v --tb=short"

        if (repo_path / "tests").exists() or (repo_path / "test").exists():
            return "python -m pytest -v --tb=short"

        # JavaScript/TypeScript (jest, vitest, mocha)
        package_json = repo_path / "package.json"
        if package_json.exists():
            import json
            pkg = json.loads(package_json.read_text())
            scripts = pkg.get("scripts", {})
            if "test" in scripts:
                return "npm test"

        # Go
        if list(repo_path.glob("*_test.go")) or (repo_path / "go.mod").exists():
            return "go test ./..."

        # Java (Maven)
        if (repo_path / "pom.xml").exists():
            return "mvn test"

        # Java (Gradle)
        if (repo_path / "build.gradle").exists():
            return "gradle test"

        return None

    def _extract_failing_source(self, test_output: str, repo_path: Path) -> str:
        """Try to extract source code related to a test failure."""
        import re

        # Look for file:line patterns in test output
        file_patterns = re.findall(r"([^\s]+\.(?:py|js|ts|java|go)):(\d+)", test_output)

        source_snippets = []
        for file_path, line_num in file_patterns[:3]:  # Max 3 files
            full_path = repo_path / file_path
            if full_path.exists():
                try:
                    lines = full_path.read_text().split("\n")
                    line_idx = int(line_num) - 1
                    start = max(0, line_idx - 5)
                    end = min(len(lines), line_idx + 10)
                    snippet = "\n".join(
                        f"{i+1}: {lines[i]}" for i in range(start, end)
                    )
                    source_snippets.append(f"# {file_path}:{line_num}\n{snippet}")
                except Exception:
                    pass

        return "\n\n".join(source_snippets)
