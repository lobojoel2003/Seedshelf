# Common development tasks. Run `make help` for the list.
PYTHON ?= python3
VENV ?= .venv
BIN := $(VENV)/bin
export SEEDSHELF_DEBUG ?= 1

.PHONY: help install dev demo test lint format check docker docker-up release-notes clean

help:  ## Show this help
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  %-14s %s\n", $$1, $$2}'

$(BIN)/python:
	$(PYTHON) -m venv $(VENV)

install: $(BIN)/python  ## Create .venv and install development dependencies
	$(BIN)/pip install -r requirements-dev.txt
	$(BIN)/python manage.py migrate

dev:  ## Run the development server on http://localhost:8000
	$(BIN)/python manage.py runserver

demo:  ## Replace local data with the demo seed library
	$(BIN)/python manage.py seedshelf_demo --reset

test:  ## Run the test suite with coverage
	$(BIN)/pytest --cov --cov-report=term-missing

lint:  ## Lint and check formatting
	$(BIN)/ruff check .
	$(BIN)/ruff format --check .

format:  ## Auto-format the code
	$(BIN)/ruff format .
	$(BIN)/ruff check --fix .

check:  ## Django system checks and migration drift
	$(BIN)/python manage.py check
	$(BIN)/python manage.py makemigrations --check --dry-run

docker:  ## Build the Docker image
	docker build -t seedshelf:local .

docker-up:  ## Start Seedshelf and PostgreSQL with Docker Compose
	docker compose up -d --build

clean:  ## Remove build and test artifacts
	rm -rf build dist *.egg-info .pytest_cache .ruff_cache .coverage coverage.xml htmlcov staticfiles
