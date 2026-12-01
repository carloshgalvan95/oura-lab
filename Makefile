# One-line tasks for this repository. uv is the standard workflow.

.PHONY: install lint format typecheck test secrets check

UV ?= uv

install:
	$(UV) sync --locked

lint:
	$(UV) run ruff check .
	$(UV) run ruff format --check .

format:
	$(UV) run ruff format .
	$(UV) run ruff check --fix .

typecheck:
	$(UV) run mypy

test:
	$(UV) run pytest

secrets:
	@if command -v gitleaks >/dev/null 2>&1; then \
		gitleaks detect --source . --redact --verbose; \
	else \
		echo "gitleaks is not installed; skipped"; \
	fi

check: lint typecheck test
