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
include $(MCPS)/scripts/make/shell.mk

# Where the page is served from: moonstone, the Pi behind the touchscreen,
# over the tailnet.
DEPLOY_HOST ?= moonstone
DEPLOY_DIR ?= fairy-app

.PHONY: setup lint _lint-readonly test _test-unlocked check build build-balloons build-hosted verify-visual poster winter-poster deploy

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
build: setup
	mkdir -p dist
	npx esbuild src/bear/page.ts --bundle --format=esm --target=es2022 --minify --sourcemap --outfile=dist/bear.js --log-level=warning
	cp static/index.html static/bear.html static/manifest.webmanifest dist/
	cp -rL static/bear dist/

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
	$(PYTHON) -c 'import hashlib, pathlib; root = pathlib.Path("dist-hosted"); h = hashlib.sha256(); [h.update((p.relative_to(root).as_posix() + "\0").encode() + p.read_bytes()) for p in sorted([*root.glob("bear/*.webp"), *root.glob("balloons/sprites/*.png")])]; ver = h.hexdigest()[:12]; js_ver = hashlib.sha256((root / "bear.js").read_bytes()).hexdigest()[:12]; src = pathlib.Path("dist/bear.html").read_text(); sink_call = "openBear(document, window, { reportSink: '\''/api/client-log'\'' });"; assert sink_call in src, "Expected moonstone reportSink call in dist/bear.html"; hosted_call = f"openBear(document, window, {{ birthday: true, theme: \"winter\", plateFolder: \"/bear\", assetVersion: \"{ver}\" }});"; html = src.replace("/bear/poster.webp", f"/bear/poster.webp?v={ver}").replace("./bear.js", f"./bear.js?v={js_ver}").replace(sink_call, hosted_call); assert "reportSink" not in html and "/api/client-log" not in html, "Hosted HTML must not carry a reportSink"; pathlib.Path("dist-hosted/bear.html").write_text(html); pathlib.Path("dist-hosted/index.html").write_text(html)'

# Run on a browser-capable worker; photographs the delivered bundle, not Vite.
verify-visual: build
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

winter-poster: build
	node tests/delivery/bear.ts winter-poster
	cp .check-results/bear/winter-first-picture.webp static/winter/winter-poster.webp
