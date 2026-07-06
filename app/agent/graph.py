"""LangGraph workflow definition for the code review agent."""

import structlog
from langgraph.graph import StateGraph, END

from app.agent.state import ReviewState
from app.agent.nodes import (
    fetch_files_node,
    analyze_code_node,
    run_tests_node,
    generate_summary_node,
    generate_pr_comment_node,
    post_comment_node,
)

logger = structlog.get_logger()


def should_run_tests(state: ReviewState) -> str:
    """Conditional edge: decide whether to run tests."""
    if state.should_run_tests:
        return "run_tests"
    return "generate_summary"


def should_post_comment(state: ReviewState) -> str:
    """Conditional edge: decide whether to post PR comment."""
    if state.pr_number and state.should_post_comment:
        return "post_comment"
    return END


def build_review_graph() -> StateGraph:
    """Build the LangGraph workflow for code review.

    Pipeline:
        fetch_files → analyze_code → [run_tests?] → generate_summary → [generate_pr_comment → post_comment?] → END
    """
    workflow = StateGraph(ReviewState)

    # Add nodes
    workflow.add_node("fetch_files", fetch_files_node)
    workflow.add_node("analyze_code", analyze_code_node)
    workflow.add_node("run_tests", run_tests_node)
    workflow.add_node("generate_summary", generate_summary_node)
    workflow.add_node("generate_pr_comment", generate_pr_comment_node)
    workflow.add_node("post_comment", post_comment_node)

    # Define edges
    workflow.set_entry_point("fetch_files")
    workflow.add_edge("fetch_files", "analyze_code")

    # Conditional: run tests or skip to summary
    workflow.add_conditional_edges(
        "analyze_code",
        should_run_tests,
        {
            "run_tests": "run_tests",
            "generate_summary": "generate_summary",
        },
    )

    workflow.add_edge("run_tests", "generate_summary")
    workflow.add_edge("generate_summary", "generate_pr_comment")

    # Conditional: post comment or end
    workflow.add_conditional_edges(
        "generate_pr_comment",
        should_post_comment,
        {
            "post_comment": "post_comment",
            END: END,
        },
    )

    workflow.add_edge("post_comment", END)

    return workflow.compile()


# Singleton compiled graph
review_agent = build_review_graph()


async def run_review(
    repo_full_name: str,
    branch: str = "main",
    files: list[str] | None = None,
    pr_number: int | None = None,
    run_tests: bool = False,
    post_comment: bool = True,
) -> ReviewState:
    """Execute the full code review pipeline."""
    logger.info(
        "Starting code review",
        repo=repo_full_name,
        branch=branch,
        pr=pr_number,
    )

    initial_state = ReviewState(
        repo_full_name=repo_full_name,
        branch=branch,
        files_to_review=files or [],
        pr_number=pr_number,
        should_run_tests=run_tests,
        should_post_comment=post_comment and pr_number is not None,
    )

    # Run the graph
    final_state = await review_agent.ainvoke(initial_state)

    logger.info(
        "Code review complete",
        files_reviewed=len(final_state.files_reviewed),
        findings=len(final_state.all_findings),
    )

    return final_state
