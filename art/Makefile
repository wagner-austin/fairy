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

# mcp-shared-py's contract hash is a gitignored module it imports at load,
# generated into the MCPs checkout, never into this tree.
setup:
	poetry install --no-cache --with dev
	poetry run python $(MCPS)/mcp-shared-py/scripts/generate_contract_hash.py

lint: setup _lint-readonly

_lint-readonly:
	poetry run python -m mcp_shared_py.guard src tests scripts blender
	poetry run python scripts/guard.py
	poetry run ruff check .
	poetry run ruff format --check .
	poetry run mypy src tests scripts

test: setup
	$(PYTHON) $(MAKETOOLS_RUN) check-lock

_test-unlocked:
	poetry run pytest --cov-branch --cov-report=term-missing --cov=src --cov=scripts --cov-context=test --cov-fail-under=100 $(PYTEST_RESULTS)
	poetry run python -m mcp_shared_py.mutation $(MAKETOOLS_RUN) record-span --suite-report $(PYTEST_REPORT)

check: setup
	$(PYTHON) $(MAKETOOLS_RUN) check-lock --beside-lint
	poetry run python -m fairy_art verify-bear --studio blender ../app/static/bear
	@echo "=== ALL CHECKS PASSED ==="

format: setup
	poetry run ruff check --fix .
	poetry run ruff format .
