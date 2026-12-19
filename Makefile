.PHONY: help install test lint typecheck ingest eval eval-live dev-backend dev-frontend build-frontend up down

help:
	@echo "Clearance commands:"
	@echo "  make install         - install backend and frontend dependencies"
	@echo "  make test            - run backend pytest suite"
	@echo "  make lint            - run ruff lint and format check"
	@echo "  make typecheck       - run mypy type checks"
	@echo "  make ingest          - ingest 45 knowledge documents into Qdrant"
	@echo "  make eval            - run 40-scenario eval harness in mock mode"
	@echo "  make eval-live       - run 40-scenario eval harness against live LLM + Qdrant"
	@echo "  make dev-backend     - run FastAPI backend locally with reload"
	@echo "  make dev-frontend    - run Vite React frontend locally"
	@echo "  make build-frontend  - type-check and build React frontend"
	@echo "  make up              - start Qdrant, backend, and frontend with Docker Compose"
	@echo "  make down            - stop Docker Compose services"

install:
	uv sync
	cd frontend && npm install

test:
	uv run pytest backend/tests -v

lint:
	uv run ruff check backend scripts evals
	uv run ruff format --check backend scripts evals

typecheck:
	uv run mypy backend/app

ingest:
	uv run python scripts/ingest.py

eval:
	uv run python -m evals.runner --mode mock

eval-live:
	uv run python -m evals.runner --mode live

dev-backend:
	uv run uvicorn app.main:app --app-dir backend --reload --host 0.0.0.0 --port 8000

dev-frontend:
	cd frontend && npm run dev

build-frontend:
	cd frontend && npm run build

up:
	docker compose up --build

down:
	docker compose down
