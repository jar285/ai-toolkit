.PHONY: install dev lint format test test-unit test-integration test-cli coverage clean

install:
	pip install -e .

dev:
	pip install -e ".[dev]"

lint:
	ruff check src/ tests/
	black --check src/ tests/

format:
	ruff check --fix src/ tests/
	black src/ tests/

test:
	pytest tests/

test-unit:
	pytest tests/unit/

test-integration:
	pytest tests/integration/

test-cli:
	pytest tests/cli/

coverage:
	coverage run -m pytest tests/
	coverage report -m
	coverage html

clean:
	find . -type d -name __pycache__ -exec rm -rf {} +
	find . -type d -name '*.egg-info' -exec rm -rf {} +
	rm -rf dist/ build/ .pytest_cache/ htmlcov/ .coverage

quality-report:
	@echo "=== Quality Gate Report ==="
	@echo ""
	@echo "1. Lint ........" && ruff check src/ tests/ && black --check src/ tests/ && echo "  PASS" || echo "  FAIL"
	@echo "2. Unit tests .." && pytest tests/unit/ -q && echo "  PASS" || echo "  FAIL"
	@echo "3. Integration ." && pytest tests/integration/ -q && echo "  PASS" || echo "  FAIL"
	@echo "4. CLI tests ..." && pytest tests/cli/ -q && echo "  PASS" || echo "  FAIL"
	@echo "5. All tests ..." && pytest tests/ -q && echo "  PASS" || echo "  FAIL"
	@echo ""
	@echo "==========================="
