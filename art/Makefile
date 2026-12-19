# Bear studio and sprite verification (art/blender/ + app/static/bear/).
#
# `make check` verifies and writes nothing in this tree: the guards, ruff,
# mypy, the suite at 100% of statements and branches, cosmic-ray mutation
# testing over what changed against origin/main, and `verify-bear` against
# the shipped sprite pack.
#
# mcp-shared-py and maketools come from the MCPs checkout beside this
# repository (MCPS), which is the fleet project's MCPs companion.

MCPS ?= ../../MCPs

include $(MCPS)/scripts/make/shell.mk

.PHONY: setup lint _lint-readonly test _test-unlocked check format

# mcp-shared-py computes its contract hash at runtime; setup installs only.
# uv sync --locked refuses a lock that no longer satisfies pyproject.toml
# instead of rewriting it, so no verification target re-locks.
setup:
	uv sync --locked

lint: setup _lint-readonly

_lint-readonly:
	uv run --no-sync python -m mcp_shared_py.guard src tests scripts blender
	uv run --no-sync python scripts/guard.py
	uv run --no-sync ruff check .
	uv run --no-sync ruff format --check .
	uv run --no-sync mypy src tests scripts

test: setup
	$(PYTHON) $(MAKETOOLS_RUN) check-lock

_test-unlocked:
	COVERAGE_CORE=ctrace uv run --no-sync pytest --cov-branch --cov-report=term-missing --cov=src --cov=scripts --cov-context=test --cov-fail-under=100 $(PYTEST_RESULTS)
	uv run --no-sync python -m mcp_shared_py.mutation $(MAKETOOLS_RUN) record-span --suite-report $(PYTEST_REPORT)

check: setup
	$(PYTHON) $(MAKETOOLS_RUN) check-lock --beside-lint
	uv run --no-sync python -m fairy_art verify-bear --studio blender ../app/static/bear
	uv run --no-sync python -m fairy_art verify-winter ../app/static/winter
	uv run --no-sync python -m fairy_art verify-balloons --studio blender ../assets/balloons
	@echo "=== ALL CHECKS PASSED ==="

format: setup
	uv run --no-sync ruff check --fix .
	uv run --no-sync ruff format .
