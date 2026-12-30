.PHONY: help setup lint typecheck test eval-smoke up down logs

help: ## Show available targets
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-16s\033[0m %s\n", $$1, $$2}'

setup: ## Install backend dependencies in editable mode
	cd backend && pip install -e ".[dev]"

lint: ## Run Ruff linter and format check
	cd backend && ruff check app tests && ruff format --check app tests

typecheck: ## Run Mypy strict type-checking
	cd backend && mypy app

test: ## Run backend unit tests
	cd backend && pytest -m "not integration"

eval-smoke: ## Run evaluation suite smoke check (placeholder until Step 11)
	@echo "Evaluation suite will be implemented in Step 11"

up: ## Start local Docker Compose stack
	docker compose -f infra/docker/docker-compose.yml up -d

down: ## Stop local Docker Compose stack
	docker compose -f infra/docker/docker-compose.yml down

logs: ## Tail Docker Compose logs
	docker compose -f infra/docker/docker-compose.yml logs -f
