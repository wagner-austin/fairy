# The fairy's app (board task 72b47a51): TypeScript and PixiJS, laid out at
# the touchscreen's 1600x720.
#
# `make setup` installs node_modules and Playwright's Chromium. `make check`
# then verifies and writes nothing in this tree: tsc, eslint, and the node
# and browser suites at 100% of statements, branches, functions and lines.
# It reads no network, so the fleet project fairy/app runs `make setup` as
# its install phase in the host's network and `make check` in a namespace
# holding only loopback, where Chromium's in-flight requests survive the
# host's addresses changing (MCPs board task 2f112284). `make build` writes
# dist/, the page moonstone serves; `make deploy` copies it there.
#
# maketools and its make prologue come from the MCPs checkout beside this
# repository (MCPS), as fairy/art's do.

MCPS ?= ../../MCPs
include $(MCPS)/scripts/make/shell.mk

# Where the page is served from: moonstone, the Pi behind the touchscreen,
# over the tailnet (approved by the operator on 2026-11-23).
DEPLOY_HOST ?= moonstone
DEPLOY_DIR ?= fairy-app

.PHONY: setup lint _lint-readonly test _test-unlocked check build verify-visual poster deploy

setup:
	npm ci
	npx playwright install chromium

lint: setup _lint-readonly

_lint-readonly:
	npx tsc --noEmit
	npx eslint "src/**/*.ts" "tests/**/*.ts" vitest.config.ts --max-warnings=0

test: setup
	$(PYTHON) $(MAKETOOLS_RUN) check-lock

_test-unlocked:
	npx vitest run --coverage

check:
	$(PYTHON) $(MAKETOOLS_RUN) check-lock --beside-lint
	@echo "=== ALL CHECKS PASSED ==="

# The page: the bundle, the HTML and manifest, and the home plate the link
# in static/ points at, copied as a file.
build: setup
	npx esbuild src/entry.ts --bundle --format=esm --target=es2022 --minify --sourcemap --outfile=dist/app.js --log-level=warning
	npx esbuild src/trial/entry.ts --bundle --format=esm --target=es2022 --minify --sourcemap --outfile=dist/trial.js --log-level=warning
	npx esbuild src/storybook/entry.ts --bundle --format=esm --target=es2022 --minify --sourcemap --outfile=dist/storybook.js --log-level=warning
	cp -L static/index.html static/manifest.webmanifest static/plate.png static/character.png dist/
	cp static/trial.html dist/
	cp -rL static/rose3d dist/
	cp static/storybook.html dist/
	cp -rL static/storybook dist/
	npx esbuild src/bear/entry.ts --bundle --format=esm --target=es2022 --minify --sourcemap --outfile=dist/bear.js --log-level=warning
	cp static/bear.html dist/
	cp -rL static/bear dist/

deploy: build
	rsync -a --delete dist/ $(DEPLOY_HOST):$(DEPLOY_DIR)/

# Run on a browser-capable worker; photographs the delivered bundle, not Vite.
verify-visual: build
	node tests/delivery/verify.ts
	node tests/delivery/trial.ts
	node tests/delivery/storybook.ts
	node tests/delivery/bear.ts

# The bear page's poster is the built page's own first picture, which its
# delivery check prints before it checks anything; asked for `poster`, it
# prints and checks nothing. Run this after his art or the clearing's layout
# changes, then record the new file's SHA-256 in static/bear/provenance.json;
# tests/browser/bear-art.test.ts fails while the poster and the first picture
# differ.
poster: build
	node tests/delivery/bear.ts poster
	cp .check-results/bear/first-picture.webp static/bear/poster.webp
