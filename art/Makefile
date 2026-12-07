# The fairy's art pipeline (board task 5211b20a).
#
# `make check` verifies and writes nothing in this tree: the guards, ruff,
# mypy, the suite at 100% of statements and branches, and the mutation step
# over what changed against origin/main, each read-only. `make plates` and
# `make paint` are the two writing targets, run deliberately and reached by
# no verification target.
#
# mcp-shared-py and maketools come from the MCPs checkout beside this
# repository (MCPS), which is the fleet project's MCPs companion.

MCPS ?= ../../MCPs

# MCPs' OWN MAKE PROLOGUE, INCLUDED FROM THE COMPANION, NOT COPIED. It sets
# the shell, names the maketools launcher (MAKETOOLS_RUN, its path alone),
# starts the check's clock, refuses a check on a session host, and declares
# check-fleet. The suite and the mutation step run under its check lock
# (`check-lock`), as every MCPs package's do: the lock names the spans file
# the mutation step records its diagnostic duration in (CORVIS_CHECK_SPANS,
# MCPs board task 8ac6826d), and without it the step refused
# MUTATION_SPAN_UNRECORDED in fleet job 55a91ec7.
# Its PYTEST_RESULTS writes the suite's JUnit report to PYTEST_REPORT, which
# the mutation step reads its case times from (--suite-report, required since
# MCPs board task 37ab1578). Outside the MCPs root the report's name is this
# directory's whole path with each / as +, still one file in the lock's
# results directory. MYPY_RESULTS is not used.
include $(MCPS)/scripts/make/shell.mk

# ZLIB FROM THE FLEET'S OWN NIXPKGS. Pillow's wheels stopped bundling zlib
# (12.2.0 and 13.0.0 both link the system's libz.so.1), and NixOS has none on
# the loader's path, so `from PIL import Image` fails unless something else
# loaded a zlib first, and then a plate's PNG bytes depend on whichever zlib
# that was. This build is taken from the nixpkgs input of the fleet's flake in
# the MCPs checkout, so every host derives plates with the same zlib and a
# second pin of nixpkgs is not written here.
ZLIB := $(shell nix build --no-link --print-out-paths --inputs-from $(MCPS)/fleet-mcp/nixos nixpkgs\#zlib.out)
export LD_LIBRARY_PATH := $(ZLIB)/lib
ASSETS := $(sort $(dir $(wildcard ../assets/*/*/asset.json)))
# Every animation's manifest (docs/animation-research/reproducibility.md),
# validated against the repository root its paths are relative to.
ANIMATIONS := $(sort $(dir $(wildcard ../animations/*/animation.json)))
KEY_FILE ?= $(HOME)/PROJECTS/MCPs/.env

.PHONY: setup lint _lint-readonly test _test-unlocked check plates paint format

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
	poetry run python -m fairy_art verify $(ASSETS)
	poetry run python -m fairy_art validate-animation --root .. $(ANIMATIONS)
	poetry run python -m fairy_art verify-bear --studio blender ../app/static/bear
	@echo "=== ALL CHECKS PASSED ==="

# Writing targets.
plates: setup
	poetry run python -m fairy_art derive $(ASSET)

paint: setup
	poetry run python -m fairy_art paint --key-file $(KEY_FILE) $(ASSET)

format: setup
	poetry run ruff check --fix .
	poetry run ruff format .
