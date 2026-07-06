"""Google Gemini LLM integration service."""

import json
from typing import Any

import google.generativeai as genai
import structlog

from app.config import get_settings

logger = structlog.get_logger()
settings = get_settings()


class GeminiService:
    """Service for interacting with Google Gemini API."""

    def __init__(self):
        genai.configure(api_key=settings.gemini_api_key)
        self.model = genai.GenerativeModel(settings.gemini_model)

    async def analyze_code(self, code: str, file_path: str, context: str = "") -> dict:
        """Analyze code for bugs, security issues, and improvements."""
        prompt = f"""You are an expert code reviewer. Analyze the following code for:
1. Bugs and logic errors
2. Security vulnerabilities
3. Performance issues
4. Code style and best practices
5. Type errors
6. Dead or unreachable code

File: {file_path}
{f"Context: {context}" if context else ""}

Code:
```
{code}
```

Respond with a JSON array of findings. Each finding should have:
- "severity": "critical" | "high" | "medium" | "low" | "info"
- "category": "bug" | "security" | "performance" | "style" | "best_practice" | "logic_error" | "type_error" | "dead_code"
- "title": brief title
- "description": detailed explanation
- "line_start": starting line number (1-indexed)
- "line_end": ending line number
- "suggestion": how to fix it
- "code_snippet": the problematic code
- "fixed_code": the corrected code
- "confidence": 0.0 to 1.0

If no issues found, return an empty array [].
Return ONLY valid JSON, no markdown formatting."""

        try:
            response = self.model.generate_content(prompt)
            text = response.text.strip()

            # Clean up response (remove markdown code fences if present)
            if text.startswith("```"):
                text = text.split("\n", 1)[1]
            if text.endswith("```"):
                text = text.rsplit("```", 1)[0]
            text = text.strip()

            findings = json.loads(text)
            if not isinstance(findings, list):
                findings = [findings]

            logger.info("Code analysis complete", file=file_path, findings=len(findings))
            return {"findings": findings}

        except json.JSONDecodeError as e:
            logger.error("Failed to parse Gemini response", error=str(e), response=text[:500])
            return {"findings": [], "error": "Failed to parse LLM response"}
        except Exception as e:
            logger.error("Gemini API error", error=str(e))
            return {"findings": [], "error": str(e)}

    async def generate_review_summary(self, findings: list[dict], files_reviewed: int) -> str:
        """Generate a human-readable summary of all findings."""
        if not findings:
            return f"✅ Code review complete. Reviewed {files_reviewed} files. No issues found."

        prompt = f"""Generate a concise code review summary for the following findings.
Group by severity, highlight the most critical issues, and provide an overall assessment.

Total files reviewed: {files_reviewed}
Total findings: {len(findings)}

Findings:
{json.dumps(findings[:20], indent=2)}

Write a professional, actionable summary in markdown format. Keep it under 500 words."""

        try:
            response = self.model.generate_content(prompt)
            return response.text.strip()
        except Exception as e:
            logger.error("Failed to generate summary", error=str(e))
            severity_counts = {}
            for f in findings:
                sev = f.get("severity", "unknown")
                severity_counts[sev] = severity_counts.get(sev, 0) + 1
            return (
                f"## Code Review Summary\n\n"
                f"Reviewed {files_reviewed} files, found {len(findings)} issues.\n\n"
                f"**By severity:** {severity_counts}"
            )

    async def explain_test_failure(self, test_output: str, source_code: str = "") -> str:
        """Explain why a test is failing and suggest a fix."""
        prompt = f"""A test is failing with the following output. Explain:
1. What the test is checking
2. Why it's failing (root cause)
3. How to fix it (with code)

Test output:
```
{test_output[:3000]}
```

{f"Relevant source code:\n```\n{source_code[:2000]}\n```" if source_code else ""}

Provide a clear, actionable explanation."""

        try:
            response = self.model.generate_content(prompt)
            return response.text.strip()
        except Exception as e:
            logger.error("Failed to explain test failure", error=str(e))
            return f"Error analyzing test failure: {e}"

    async def generate_embeddings(self, text: str) -> list[float]:
        """Generate embeddings for code using Gemini embedding model."""
        try:
            result = genai.embed_content(
                model="models/embedding-001",
                content=text,
                task_type="retrieval_document",
            )
            return result["embedding"]
        except Exception as e:
            logger.error("Failed to generate embeddings", error=str(e))
            return []

    async def query_with_context(self, query: str, context_chunks: list[str]) -> str:
        """Answer a question using retrieved code context (RAG)."""
        context = "\n\n---\n\n".join(context_chunks[:5])

        prompt = f"""You are a code expert. Answer the following question using the provided code context.

Question: {query}

Code Context:
{context}

Provide a clear, accurate answer with code references where appropriate."""

        try:
            response = self.model.generate_content(prompt)
            return response.text.strip()
        except Exception as e:
            logger.error("Failed to query with context", error=str(e))
            return f"Error: {e}"
