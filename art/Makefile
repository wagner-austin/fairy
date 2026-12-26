# Bear, balloon, winter, and Parker cat/room studio and asset verification
# (art/blender/, app/static/, assets/{balloons,cat-sources,room-sources}/).
#
# `make check` verifies and writes nothing in this tree: the guards, ruff,
# mypy, the suite at 100% of statements and branches, cosmic-ray mutation
# testing over what changed against origin/main, and `verify-bear`,
# `verify-winter`, `verify-balloons`, and `verify-cat`.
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
	uv run --no-sync python $(PY_GUARD)
	uv run --no-sync python scripts/guard.py
	uv run --no-sync ruff check .
	uv run --no-sync ruff format --check .
	uv run --no-sync mypy src tests scripts blender/cat_fields.py blender/cat_lids.py blender/cat_sculpt.py blender/cat_pose_bend.py blender/cat_pose.py blender/cat_motion.py blender/cat_visibility.py blender/cat_fold.py blender/cat_comb_record.py blender/cat_comb.py blender/cat_comb_worker.py blender/cat_clip_state.py blender/cat_print.py blender/cat_sources.py blender/lamp_exr.py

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
	uv run --no-sync python -m fairy_art verify-cat --studio blender --room-sources ../assets/room-sources/sources.sha256 --build-record ../assets/cat-sources/build-record.json
	@echo "=== ALL CHECKS PASSED ==="

format: setup
	uv run --no-sync ruff check --fix .
	uv run --no-sync ruff format .
