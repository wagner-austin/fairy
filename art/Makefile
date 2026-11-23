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
# The launcher's path alone, as MCPs' own Makefiles name it: the mutation step
# takes it as one argument and runs it with its own interpreter.
MAKETOOLS_RUN := $(MCPS)/packages/maketools/scripts/run.py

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
KEY_FILE ?= $(HOME)/PROJECTS/MCPs/.env

.PHONY: setup lint test check check-fleet plates paint format

# check-fleet: this package's HEAD checked on a fleet node as the registry's
# fairy/art (API tools/fleet/registry/projects/fairy/art.json), the verdict
# waited for and printed. A session host runs no make check of its own.
# `make check-fleet TASK=<uuid>` addresses the verdict to that task.
check-fleet:
	python3 -u $(MAKETOOLS_RUN) check-fleet

# mcp-shared-py's contract hash is a gitignored module it imports at load,
# generated into the MCPs checkout, never into this tree.
setup:
	poetry install --no-cache --with dev
	poetry run python $(MCPS)/mcp-shared-py/scripts/generate_contract_hash.py

lint: setup
	poetry run python -m mcp_shared_py.guard
	poetry run python scripts/guard.py
	poetry run ruff check .
	poetry run ruff format --check .
	poetry run mypy src tests scripts

test: setup
	poetry run pytest --cov-branch --cov-report=term-missing --cov=src --cov=scripts --cov-context=test --cov-fail-under=100
	poetry run python -m mcp_shared_py.mutation $(MAKETOOLS_RUN) record-span

check: lint test
	poetry run python -m fairy_art verify $(ASSETS)
	@echo "=== ALL CHECKS PASSED ==="

# Writing targets.
plates: setup
	poetry run python -m fairy_art derive $(ASSET)

paint: setup
	poetry run python -m fairy_art paint --key-file $(KEY_FILE) $(ASSET)

format: setup
	poetry run ruff check --fix .
	poetry run ruff format .
