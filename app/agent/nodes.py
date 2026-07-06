"""Agent nodes — individual steps in the code review pipeline."""

import structlog

from app.agent.state import ReviewState
from app.services.github_service import GitHubService
from app.services.gemini_service import GeminiService
from app.services.test_runner import TestRunnerService

logger = structlog.get_logger()


async def fetch_files_node(state: ReviewState) -> ReviewState:
    """Node 1: Fetch list of files to review from the repository."""
    logger.info("Fetching files", repo=state.repo_full_name)

    github = GitHubService()

    # Ensure repo is cloned/updated
    await github.pull_repo(state.repo_full_name)

    if not state.files_to_review:
        # Get all source files
        files = github.get_source_files(state.repo_full_name)
        state.files_to_review = files[: state.max_files]

    logger.info("Files to review", count=len(state.files_to_review))
    return state


async def analyze_code_node(state: ReviewState) -> ReviewState:
    """Node 2: Analyze each file for issues using Gemini."""
    logger.info("Analyzing code", files=len(state.files_to_review))

    github = GitHubService()
    gemini = GeminiService()

    for file_path in state.files_to_review:
        content = github.get_file_content(state.repo_full_name, file_path)
        if not content:
            continue

        # Skip very large files
        if len(content) > 50000:
            logger.info("Skipping large file", file=file_path, size=len(content))
            continue

        state.current_file = file_path
        state.current_content = content

        # Analyze with Gemini
        result = await gemini.analyze_code(content, file_path)

        for finding in result.get("findings", []):
            finding["file_path"] = file_path
            state.all_findings.append(finding)

        state.files_reviewed.append(file_path)

    logger.info(
        "Analysis complete",
        files_reviewed=len(state.files_reviewed),
        findings=len(state.all_findings),
    )
    return state


async def run_tests_node(state: ReviewState) -> ReviewState:
    """Node 3: Run tests if configured."""
    if not state.should_run_tests:
        return state

    logger.info("Running tests", repo=state.repo_full_name)

    github = GitHubService()
    test_runner = TestRunnerService()
    repo_path = github.get_repo_path(state.repo_full_name)

    state.test_results = await test_runner.run_tests(repo_path)

    if not state.test_results.get("success"):
        explanation = await test_runner.explain_failure(state.test_results, repo_path)
        state.test_results["explanation"] = explanation

    return state


async def generate_summary_node(state: ReviewState) -> ReviewState:
    """Node 4: Generate a summary of all findings."""
    logger.info("Generating summary")

    gemini = GeminiService()
    state.summary = await gemini.generate_review_summary(
        state.all_findings, len(state.files_reviewed)
    )

    return state


async def generate_pr_comment_node(state: ReviewState) -> ReviewState:
    """Node 5: Format findings into a PR comment."""
    if not state.pr_number:
        return state

    logger.info("Generating PR comment", pr=state.pr_number)

    # Build structured comment
    lines = [
        "## 🤖 AI Code Review\n",
        state.summary,
        "",
    ]

    # Group findings by severity
    critical = [f for f in state.all_findings if f.get("severity") == "critical"]
    high = [f for f in state.all_findings if f.get("severity") == "high"]
    medium = [f for f in state.all_findings if f.get("severity") == "medium"]

    if critical:
        lines.append("\n### 🔴 Critical Issues\n")
        for f in critical:
            lines.append(f"- **{f['title']}** (`{f['file_path']}:{f.get('line_start', '?')}`)")
            lines.append(f"  {f['description']}")
            if f.get("suggestion"):
                lines.append(f"  💡 {f['suggestion']}")

    if high:
        lines.append("\n### 🟠 High Priority\n")
        for f in high:
            lines.append(f"- **{f['title']}** (`{f['file_path']}:{f.get('line_start', '?')}`)")
            lines.append(f"  {f['description']}")

    if medium:
        lines.append(f"\n### 🟡 Medium ({len(medium)} issues)\n")
        for f in medium[:5]:  # Show top 5
            lines.append(f"- **{f['title']}** (`{f['file_path']}:{f.get('line_start', '?')}`)")

    # Test results
    if state.test_results:
        status = "✅ Passed" if state.test_results.get("success") else "❌ Failed"
        lines.append(f"\n### 🧪 Tests: {status}\n")
        if state.test_results.get("explanation"):
            lines.append(state.test_results["explanation"])

    lines.append(f"\n---\n*Reviewed {len(state.files_reviewed)} files | {len(state.all_findings)} findings*")

    state.pr_comment = "\n".join(lines)
    return state


async def post_comment_node(state: ReviewState) -> ReviewState:
    """Node 6: Post the review comment to GitHub PR."""
    if not state.pr_number or not state.should_post_comment:
        return state

    logger.info("Posting PR comment", repo=state.repo_full_name, pr=state.pr_number)

    github = GitHubService()
    await github.create_pr_comment(
        state.repo_full_name, state.pr_number, state.pr_comment
    )

    return state
