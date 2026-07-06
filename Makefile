.PHONY: help install dev up down logs test lint clean migrate

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'

install: ## Install production dependencies
	pip install -e .

dev: ## Install development dependencies
	pip install -e ".[dev]"
	pre-commit install

up: ## Start all services with Docker
	docker-compose up -d
	@echo "Services started. API at http://localhost:8000/docs"

down: ## Stop all services
	docker-compose down

logs: ## Tail logs for all services
	docker-compose logs -f

test: ## Run tests
	pytest tests/ -v --cov=app --cov-report=term-missing

lint: ## Run linter
	ruff check app/ tests/
	ruff format --check app/ tests/

format: ## Auto-format code
	ruff format app/ tests/
	ruff check --fix app/ tests/

migrate: ## Run database migrations
	alembic upgrade head

migrate-new: ## Create a new migration
	@read -p "Migration message: " msg; alembic revision --autogenerate -m "$$msg"

clean: ## Clean up
	find . -type d -name __pycache__ -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete
	rm -rf .pytest_cache htmlcov .coverage

review: ## Run a local review (usage: make review REPO=owner/repo)
	python cli.py review $(REPO)

analyze: ## Analyze a local file (usage: make analyze FILE=path/to/file.py)
	python cli.py analyze $(FILE)
