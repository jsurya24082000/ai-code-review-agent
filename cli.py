#!/usr/bin/env python
"""
CLI tool for running code reviews locally without the full server.

Usage:
    python cli.py review owner/repo
    python cli.py review owner/repo --branch feature-x
    python cli.py review owner/repo --files src/main.py,src/utils.py
    python cli.py analyze path/to/file.py
    python cli.py test owner/repo
"""

import argparse
import asyncio
import json
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

from app.config import get_settings
from app.services.github_service import GitHubService
from app.services.gemini_service import GeminiService
from app.services.test_runner import TestRunnerService


def print_findings(findings: list[dict]):
    """Pretty-print findings to terminal."""
    if not findings:
        print("\n✅ No issues found!")
        return

    # Group by severity
    severity_order = ["critical", "high", "medium", "low", "info"]
    severity_icons = {
        "critical": "🔴",
        "high": "🟠",
        "medium": "🟡",
        "low": "🔵",
        "info": "⚪",
    }

    print(f"\n{'='*60}")
    print(f"  Found {len(findings)} issue(s)")
    print(f"{'='*60}")

    for severity in severity_order:
        group = [f for f in findings if f.get("severity") == severity]
        if not group:
            continue

        icon = severity_icons.get(severity, "•")
        print(f"\n{icon} {severity.upper()} ({len(group)})")
        print("-" * 40)

        for f in group:
            print(f"\n  📄 {f.get('file_path', 'unknown')}:{f.get('line_start', '?')}")
            print(f"  📌 {f.get('title', 'Issue')}")
            print(f"     {f.get('description', '')}")
            if f.get("suggestion"):
                print(f"  💡 Fix: {f['suggestion']}")
            if f.get("fixed_code"):
                print(f"  ✏️  Fixed code:")
                for line in f["fixed_code"].split("\n")[:5]:
                    print(f"       {line}")


async def cmd_review(args):
    """Run a full code review on a repository."""
    settings = get_settings()
    if not settings.gemini_api_key:
        print("❌ GEMINI_API_KEY not set. Add it to .env file.")
        return

    github = GitHubService()
    gemini = GeminiService()

    full_name = github.parse_repo_url(args.repo)
    print(f"🔍 Reviewing repository: {full_name}")
    print(f"   Branch: {args.branch or 'default'}")

    # Clone/pull repo
    print("📥 Fetching repository...")
    await github.clone_repo(full_name)

    # Get files to review
    if args.files:
        files = args.files.split(",")
    else:
        files = github.get_source_files(full_name)
        print(f"📂 Found {len(files)} source files")

    if args.max_files:
        files = files[:args.max_files]
        print(f"   (limited to {args.max_files} files)")

    # Analyze each file
    all_findings = []
    for i, file_path in enumerate(files):
        content = github.get_file_content(full_name, file_path)
        if not content or len(content) > 50000:
            continue

        print(f"   [{i+1}/{len(files)}] Analyzing {file_path}...", end="", flush=True)
        result = await gemini.analyze_code(content, file_path)
        findings = result.get("findings", [])
        for f in findings:
            f["file_path"] = file_path
        all_findings.extend(findings)
        print(f" ({len(findings)} issues)")

    # Print results
    print_findings(all_findings)

    # Generate summary
    if all_findings:
        print(f"\n{'='*60}")
        print("  SUMMARY")
        print(f"{'='*60}")
        summary = await gemini.generate_review_summary(all_findings, len(files))
        print(summary)

    # Save to JSON
    output_path = Path(f"review_{full_name.replace('/', '_')}.json")
    with open(output_path, "w") as f:
        json.dump({"findings": all_findings, "files_reviewed": len(files)}, f, indent=2)
    print(f"\n💾 Results saved to: {output_path}")


async def cmd_analyze(args):
    """Analyze a single local file."""
    settings = get_settings()
    if not settings.gemini_api_key:
        print("❌ GEMINI_API_KEY not set. Add it to .env file.")
        return

    file_path = Path(args.file)
    if not file_path.exists():
        print(f"❌ File not found: {file_path}")
        return

    gemini = GeminiService()
    content = file_path.read_text(encoding="utf-8")

    print(f"🔍 Analyzing: {file_path}")
    print(f"   Size: {len(content)} chars, {len(content.splitlines())} lines")

    result = await gemini.analyze_code(content, str(file_path))
    findings = result.get("findings", [])
    for f in findings:
        f["file_path"] = str(file_path)

    print_findings(findings)


async def cmd_test(args):
    """Run tests and explain failures."""
    settings = get_settings()
    github = GitHubService()
    test_runner = TestRunnerService()

    full_name = github.parse_repo_url(args.repo)
    repo_path = github.get_repo_path(full_name)

    if not repo_path.exists():
        print(f"📥 Cloning {full_name}...")
        await github.clone_repo(full_name)

    print(f"🧪 Running tests in {full_name}...")
    result = await test_runner.run_tests(repo_path, args.command)

    if result.get("success"):
        print("✅ All tests passed!")
    else:
        print("❌ Tests failed!")
        print(f"\nCommand: {result.get('command', 'unknown')}")
        print(f"Exit code: {result.get('return_code', '?')}")

        if result.get("stderr"):
            print(f"\nError output:\n{result['stderr'][-2000:]}")

        if settings.gemini_api_key:
            print("\n🤖 AI Explanation:")
            explanation = await test_runner.explain_failure(result, repo_path)
            print(explanation)


def main():
    parser = argparse.ArgumentParser(
        description="AI Code Review Agent - CLI",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    subparsers = parser.add_subparsers(dest="command")

    # Review command
    review_parser = subparsers.add_parser("review", help="Review a GitHub repository")
    review_parser.add_argument("repo", help="Repository (owner/repo or full URL)")
    review_parser.add_argument("--branch", "-b", help="Branch to review")
    review_parser.add_argument("--files", "-f", help="Comma-separated file paths")
    review_parser.add_argument("--max-files", "-m", type=int, default=20, help="Max files to review")

    # Analyze command
    analyze_parser = subparsers.add_parser("analyze", help="Analyze a local file")
    analyze_parser.add_argument("file", help="Path to file")

    # Test command
    test_parser = subparsers.add_parser("test", help="Run tests and explain failures")
    test_parser.add_argument("repo", help="Repository (owner/repo)")
    test_parser.add_argument("--command", "-c", help="Custom test command")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        return

    if args.command == "review":
        asyncio.run(cmd_review(args))
    elif args.command == "analyze":
        asyncio.run(cmd_analyze(args))
    elif args.command == "test":
        asyncio.run(cmd_test(args))


if __name__ == "__main__":
    main()
