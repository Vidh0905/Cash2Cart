.PHONY: dev test lint fmt eval migrate revision

dev:
	cd backend && uvicorn app.main:app --reload --port 8000

test:
	cd backend && python -m pytest -q --cov=app

lint:
	cd backend && ruff check . && ruff format --check .

fmt:
	cd backend && ruff check --fix . && ruff format .

eval:
	cd backend && python scripts/eval_real.py --synthetic --policy

migrate:
	cd backend && alembic upgrade head

revision:
	cd backend && alembic revision -m "$(m)"
