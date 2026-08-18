.PHONY: install dev test lint format run migrate seed clean

install:
	pip install -e .

dev:
	pip install -e ".[dev]"

test:
	pytest tests/ -v --tb=short

test-unit:
	pytest tests/unit/ -v --tb=short

test-integration:
	pytest tests/integration/ -v --tb=short -m integration

lint:
	ruff check src/ tests/

format:
	ruff format src/ tests/

run:
	uvicorn src.api.main:app --host 0.0.0.0 --port 8000 --reload

migrate:
	alembic upgrade head

migrate-create:
	alembic revision --autogenerate -m "$(msg)"

migrate-rollback:
	alembic downgrade -1

seed:
	python -m src.scripts.seed_data

clean:
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete 2>/dev/null || true
