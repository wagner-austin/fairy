# The bear companion app: TypeScript and Canvas 2D, laid out at the
# touchscreen's 1600x720 (20:9).
#
# `make setup` installs node_modules and Playwright's Chromium. `make check`
# then verifies and writes nothing in this tree: tsc, eslint, and the node
# and browser suites at 100% of statements, branches, functions and lines.
# It reads no network, so the fleet project fairy/app runs `make setup` as
# its install phase in the host's network and `make check` in a namespace
# holding only loopback. `make build` writes dist/, the page moonstone
# serves at both `/` (index.html) and `/bear.html`; `make deploy` copies it there.
#
# maketools and its make prologue come from the MCPs checkout beside this
# repository (MCPS), as fairy/art's do.

MCPS ?= ../../MCPs
ifneq ($(GITHUB_ACTIONS),true)
include $(MCPS)/scripts/make/shell.mk
endif

# Where the page is served from: moonstone, the Pi behind the touchscreen,
# over the tailnet.
DEPLOY_HOST ?= moonstone
DEPLOY_DIR ?= fairy-app

.PHONY: setup lint _lint-readonly test _test-unlocked check _build-unlocked build build-balloons build-hosted build-emma rollback-emma restore-emma _verify-visual-unlocked verify-visual poster winter-poster deploy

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

# The page: the bear bundle, index.html (and bear.html alias), manifest, and bear art.
_build-unlocked:
	mkdir -p dist
	npx esbuild src/bear/page.ts --bundle --format=esm --target=es2022 --minify --sourcemap --outfile=dist/bear.js --log-level=warning
	cp static/index.html static/bear.html static/manifest.webmanifest dist/
	cp -rL static/bear dist/

build: setup _build-unlocked

deploy: build
	rsync -a --delete dist/ $(DEPLOY_HOST):$(DEPLOY_DIR)/

# Separate private preview; never copied by the bear's build or deploy targets.
build-balloons: setup
	mkdir -p dist-balloons/balloons/sprites
	npx esbuild src/balloons/entry.ts --bundle --format=esm --target=es2022 --minify --outfile=dist-balloons/balloons.js --log-level=warning
	cp static/balloons.html dist-balloons/
	cp ../assets/balloons/sprites.json dist-balloons/balloons/
	cp ../assets/balloons/sprites/*.png dist-balloons/balloons/sprites/

# Authenticated external hosting receives runtime assets alone. Moonstone's
# existing build/deploy still uses dist/ and never receives this combined tree.
build-hosted: build build-balloons
	rm -rf dist-hosted
	mkdir -p dist-hosted/bear dist-hosted/balloons/sprites
	cp dist/bear.js dist/manifest.webmanifest dist-hosted/
	cp dist/bear.html dist-hosted/bear.html
	cp dist-hosted/bear.html dist-hosted/index.html
	cp dist/bear/sprites.json dist/bear/spr_*.webp dist-hosted/bear/
	cp static/winter/winter-clearing.webp dist-hosted/bear/winter-clearing.webp
	cp static/winter/winter-poster.webp dist-hosted/bear/poster.webp
	cp dist-balloons/balloons.html dist-balloons/balloons.js dist-hosted/
	cp dist-balloons/balloons/sprites.json dist-hosted/balloons/
	cp dist-balloons/balloons/sprites/*.png dist-hosted/balloons/sprites/
	node -e "import('./src/hosted/stamp.ts').then(m => m.runStampCli(process.argv.slice(1)))" dist-hosted

# Emma's hosted tree (emma.austinwagner.org): built from local renders supplied
# via EMMA_STILL, EMMA_BREATHE_DIR, and optional EMMA_TAIL_DIR /
# EMMA_HEAD_DOWN_DIR, never committed to git and never mixed into dist/ or
# dist-hosted/.
build-emma:
	test -n "$(EMMA_STILL)" && test -n "$(EMMA_BREATHE_DIR)"
	rm -rf dist-emma.next
	mkdir -p dist-emma.next/emma
	npx esbuild src/emma/page.ts --bundle --format=esm --target=es2022 --minify --outfile=dist-emma.next/emma.js --log-level=warning
	cp static/emma.html dist-emma.next/index.html
	cp static/emma-manifest.webmanifest dist-emma.next/manifest.webmanifest
	python3 scripts/build-emma-media.py --still "$(EMMA_STILL)" --breathe-dir "$(EMMA_BREATHE_DIR)" $(if $(EMMA_TAIL_DIR),--tail-dir "$(EMMA_TAIL_DIR)") $(if $(EMMA_HEAD_DOWN_DIR),--head-down-dir "$(EMMA_HEAD_DOWN_DIR)") $(if $(EMMA_HEAD_DOWN_HOLD_SECONDS),--head-down-hold-seconds "$(EMMA_HEAD_DOWN_HOLD_SECONDS)") --out dist-emma.next
	node -e "import('./src/hosted/stamp-emma.ts').then(m => m.runEmmaStampCli(process.argv.slice(1)))" dist-emma.next
	if [ -d dist-emma ]; then rm -rf .dist-emma-rollback && cp -a dist-emma .dist-emma-rollback; fi
	mkdir -p dist-emma
	rsync -a --delete dist-emma.next/ dist-emma/
	rm -rf dist-emma.next

# One-step 404 rollback carried by session-mirror-pull (removes index.html and
# version sentinels = 3 of 9 files, under the mirror's 50% deletion cap while
# keeping 6 files served so the mirror never refuses an empty tree).
rollback-emma:
	test -d dist-emma
	rm -rf .dist-emma-rollback
	cp -a dist-emma .dist-emma-rollback
	rm -f dist-emma/index.html dist-emma/versions/*

restore-emma:
	test -d .dist-emma-rollback
	mkdir -p dist-emma
	rsync -a --delete .dist-emma-rollback/ dist-emma/

# Run on a browser-capable worker; photographs the delivered bundle, not Vite.
_verify-visual-unlocked: _build-unlocked
	node tests/delivery/bear.ts

verify-visual: setup _verify-visual-unlocked

# The bear page's poster is the built page's own first picture, which its
# delivery check prints before it checks anything; asked for `poster`, it
# prints and checks nothing. Run this after his art or the clearing's layout
# changes, then record the new file's SHA-256 in static/bear/provenance.json;
# tests/browser/bear-art.test.ts fails while the poster and the first picture
# differ.
poster: build
	node tests/delivery/bear.ts poster
	cp .check-results/bear/first-picture.webp static/bear/poster.webp

winter-poster: build
	node tests/delivery/bear.ts winter-poster
	cp .check-results/bear/winter-first-picture.webp static/winter/winter-poster.webp
