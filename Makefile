.PHONY: install format lint typecheck test cov check build publish-test publish clean run

install:          ## Install the project and dev dependencies
	uv sync

format:           ## Format code
	uv run ruff format src tests
	uv run ruff check src tests --fix

lint:             ## Lint code
	uv run ruff check src tests
	uv run ruff format --check src tests

typecheck:        ## Static type checking
	uv run mypy src tests

test:             ## Run tests
	uv run pytest

cov:              ## Run tests with coverage
	uv run pytest --cov --cov-report=term-missing

check: lint typecheck test   ## Everything CI runs

pre-commit:
	uv run pre-commit run --all-files

build: clean      ## Build sdist and wheel into dist/
	uv build

publish-test: build   ## Upload to TestPyPI
	uv publish --publish-url https://test.pypi.org/legacy/

publish: build    ## Upload to PyPI
	uv publish

clean:
	rm -rf dist build .pytest_cache .mypy_cache .ruff_cache .coverage

run:              ## Run the example app
	cd examples && uv run uvicorn example:app --reload --port 8088
