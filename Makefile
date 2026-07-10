.PHONY: install test lint format typecheck schemas demo api docker-build docker-up docker-down clean

install:
	python -m pip install -e .[dev]

test:
	pytest

lint:
	ruff check .
	black --check .

typecheck:
	mypy src

format:
	black src tests
	ruff check --fix src tests

schemas:
	python scripts/export_schemas.py

demo:
	python scripts/demo.py

api:
	uvicorn hardware_spec_compiler.api:app --host 127.0.0.1 --port 8000

docker-build:
	docker build -t hardware-spec-compiler:local .

docker-up:
	docker compose up --build

docker-down:
	docker compose down

clean:
	rm -rf output evaluation schemas .pytest_cache .ruff_cache .mypy_cache
