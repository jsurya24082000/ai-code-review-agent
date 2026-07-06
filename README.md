# 🤖 AI Code Review Agent

An intelligent code review and debugging agent built with **LangGraph**, **Google Gemini**, and **FastAPI**. It connects to GitHub repositories, analyzes code for bugs and security issues, generates fix suggestions, posts PR review comments, runs tests, and maintains a vector-searchable codebase memory.

## Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                        GitHub (Webhook / API)                        │
└──────────────────────────────────┬──────────────────────────────────┘
                                   │
                                   ▼
┌─────────────────────────────────────────────────────────────────────┐
│                     FastAPI Application Server                        │
│  ┌──────────┐  ┌──────────┐  ┌──────────────┐  ┌────────────────┐  │
│  │  Repos   │  │ Reviews  │  │   Webhook    │  │    Health      │  │
│  │  Routes  │  │  Routes  │  │   Handler    │  │    Check       │  │
│  └────┬─────┘  └────┬─────┘  └──────┬───────┘  └────────────────┘  │
└───────┼──────────────┼───────────────┼──────────────────────────────┘
        │              │               │
        ▼              ▼               ▼
┌─────────────────────────────────────────────────────────────────────┐
│                      Celery Task Queue (Redis)                       │
└──────────────────────────────────┬──────────────────────────────────┘
                                   │
                                   ▼
┌─────────────────────────────────────────────────────────────────────┐
│                   LangGraph Agent Pipeline                            │
│                                                                       │
│  ┌────────────┐   ┌──────────────┐   ┌───────────┐                  │
│  │   Fetch    │──▶│   Analyze    │──▶│  Run      │                  │
│  │   Files    │   │   Code       │   │  Tests    │                  │
│  └────────────┘   └──────────────┘   └─────┬─────┘                  │
│                                             │                        │
│  ┌────────────┐   ┌──────────────┐         │                        │
│  │   Post     │◀──│  Generate    │◀────────┘                        │
│  │   Comment  │   │  Summary     │                                   │
│  └────────────┘   └──────────────┘                                   │
└──────────────────────────────────┬──────────────────────────────────┘
                                   │
                    ┌──────────────┬┴──────────────┐
                    ▼              ▼               ▼
           ┌──────────────┐ ┌──────────┐  ┌────────────────┐
           │  PostgreSQL   │ │  Redis   │  │  Google Gemini │
           │  + pgvector   │ │  Cache   │  │  (LLM + Embed) │
           └──────────────┘ └──────────┘  └────────────────┘
```

## Features

| Feature | Description |
|---------|-------------|
| **GitHub Integration** | Connect repos, auto-trigger on PR events via webhook |
| **LangGraph Pipeline** | Multi-step agent: fetch → analyze → test → summarize → comment |
| **Code Analysis** | Bug detection, security scanning, style checks via Gemini |
| **Test Runner** | Auto-detect & run tests, explain failures with LLM |
| **PR Comments** | Auto-post structured review comments with severity levels |
| **Repo Memory** | pgvector-based code embeddings for context-aware analysis |
| **Async Processing** | Celery workers for non-blocking review processing |
| **GitHub Action** | Drop-in CI workflow for any repository |

## Tech Stack

- **Backend:** Python 3.11, FastAPI, Pydantic v2
- **Agent:** LangGraph (stateful multi-step workflows)
- **LLM:** Google Gemini 1.5 Pro (code analysis + embeddings)
- **Database:** PostgreSQL 16 + pgvector (vector similarity search)
- **Cache/Queue:** Redis 7 + Celery
- **VCS:** PyGithub + GitPython
- **Container:** Docker + docker-compose

## Quick Start

### Prerequisites
- Docker & Docker Compose
- Google Gemini API key ([Get one here](https://makersuite.google.com/app/apikey))
- GitHub Personal Access Token ([Create one](https://github.com/settings/tokens))

### 1. Clone & Configure

```bash
git clone https://github.com/yourusername/ai-code-review-agent.git
cd ai-code-review-agent
cp .env.example .env
# Edit .env with your API keys
```

### 2. Start Services

```bash
docker-compose up -d
```

This starts:
- FastAPI app on `http://localhost:8000`
- Celery worker for async processing
- PostgreSQL with pgvector
- Redis for caching and task queue

### 3. Use the API

```bash
# Connect a repository
curl -X POST http://localhost:8000/api/repos/connect \
  -H "Content-Type: application/json" \
  -d '{"repo_url": "owner/repo"}'

# Trigger a code review
curl -X POST http://localhost:8000/api/reviews/ \
  -H "Content-Type: application/json" \
  -d '{"repo_id": "<repo-uuid>", "branch": "main"}'

# Get review results
curl http://localhost:8000/api/reviews/<review-uuid>
```

### 4. Set Up GitHub Webhook (Optional)

1. Go to your repo's Settings → Webhooks → Add webhook
2. Payload URL: `https://your-server.com/api/webhook/github`
3. Content type: `application/json`
4. Secret: your `GITHUB_WEBHOOK_SECRET`
5. Events: Pull requests

## Local Development (without Docker)

```bash
# Create virtual environment
python -m venv .venv
source .venv/bin/activate  # or .venv\Scripts\activate on Windows

# Install dependencies
pip install -e ".[dev]"

# Start PostgreSQL and Redis (or use Docker for just these)
docker-compose up postgres redis -d

# Run migrations
alembic upgrade head

# Start the server
uvicorn app.main:app --reload --port 8000

# Start worker (separate terminal)
celery -A app.worker.celery_app worker --loglevel=info
```

## API Documentation

Once running, visit:
- **Swagger UI:** http://localhost:8000/docs
- **ReDoc:** http://localhost:8000/redoc

## GitHub Action Integration

Add to any repo as `.github/workflows/code-review.yml`:

```yaml
name: AI Code Review
on:
  pull_request:
    types: [opened, synchronize]

jobs:
  review:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0
      - name: Trigger AI Review
        env:
          REVIEW_API_URL: ${{ secrets.REVIEW_API_URL }}
        run: |
          curl -X POST "$REVIEW_API_URL/api/reviews/" \
            -H "Content-Type: application/json" \
            -d '{"repo_id": "${{ github.repository }}", "pr_number": ${{ github.event.pull_request.number }}}'
```

## Project Structure

```
ai-code-review-agent/
├── app/
│   ├── agent/              # LangGraph pipeline
│   │   ├── graph.py        # Workflow definition
│   │   ├── nodes.py        # Pipeline steps
│   │   └── state.py        # Agent state
│   ├── models/             # SQLAlchemy models
│   │   ├── repository.py
│   │   ├── review.py
│   │   └── embedding.py
│   ├── routes/             # FastAPI endpoints
│   │   ├── repos.py
│   │   ├── reviews.py
│   │   └── github_webhook.py
│   ├── services/           # Business logic
│   │   ├── github_service.py
│   │   ├── gemini_service.py
│   │   ├── vector_store.py
│   │   └── test_runner.py
│   ├── config.py           # Settings
│   ├── database.py         # DB connection
│   ├── main.py             # FastAPI app
│   └── worker.py           # Celery tasks
├── tests/
├── .github/workflows/      # CI/CD
├── docker-compose.yml
├── Dockerfile
└── pyproject.toml
```

## Sample Output

When triggered on a PR, the agent posts:

> ## 🤖 AI Code Review
>
> Reviewed 12 files, found 5 issues.
>
> ### 🔴 Critical Issues
> - **SQL Injection in user query** (`app/routes/users.py:45`)
>   User input passed directly to raw SQL query without parameterization.
>   💡 Use parameterized queries: `db.execute(text("SELECT * FROM users WHERE id = :id"), {"id": user_id})`
>
> ### 🟠 High Priority
> - **Uncaught exception in file upload** (`app/routes/upload.py:23`)
>   Missing try/except around file I/O operations.
>
> ### 🟡 Medium (3 issues)
> - **Unused import** (`app/utils.py:1`)
> - **Magic number** (`app/services/pricing.py:67`)
> - **Missing type hint** (`app/models/order.py:12`)
>
> ---
> *Reviewed 12 files | 5 findings*

## License

MIT
