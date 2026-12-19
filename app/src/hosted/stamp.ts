/**
 * Hosted-build version stamper for `make build-hosted`.
 *
 * Computes deterministic 12-hex SHA-256 versions for the runtime sprite/manifest
 * set (`assets-<ver>`), `bear.js` (`bear-js-<ver>`), and `balloons.js`
 * (`balloons-js-<ver>`), stamps `bear.html`, `index.html`, and `balloons.html`,
 * and writes active sentinel files under `versions/` so `bear-files` nginx can
 * refuse stale or unknown `?v=` requests with HTTP 404.
 */
import { createHash } from "node:crypto";
import { mkdirSync, readdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { join } from "node:path";

/** Subdirectory under `dist-hosted/` holding active version sentinel files. */
export const VERSIONS_DIR = "versions";

const MOONSTONE_SINK_CALL = "openBear(document, window, { reportSink: '/api/client-log' });";
const POSTER_PATH = "/bear/poster.webp";
const BEAR_JS_IMPORT = "./bear.js";
const BALLOONS_JS_IMPORT = "./balloons.js";

/** Content-addressed 12-hex version tokens emitted by one hosted build. */
export interface HostedVersions {
  readonly assetVersion: string;
  readonly bearJsVersion: string;
  readonly balloonsJsVersion: string;
}

function sha256Short(data: Buffer): string {
  return createHash("sha256").update(data).digest("hex").slice(0, 12);
}

function collectRuntimeAssets(hostedDir: string): readonly string[] {
  const bearFiles = readdirSync(join(hostedDir, "bear"))
    .filter(name => name.endsWith(".webp") || name === "sprites.json")
    .map(name => `bear/${name}`);
  const balloonSpriteFiles = readdirSync(join(hostedDir, "balloons", "sprites"))
    .filter(name => name.endsWith(".png"))
    .map(name => `balloons/sprites/${name}`);
  const balloonMetaFiles = readdirSync(join(hostedDir, "balloons"))
    .filter(name => name === "sprites.json")
    .map(name => `balloons/${name}`);
  if (!bearFiles.some(name => name.endsWith(".webp")) || balloonSpriteFiles.length === 0) {
    throw new Error("FAIRY_HOSTED_EMPTY: hosted tree must contain bear .webp and balloon .png sprites");
  }
  return [...bearFiles, ...balloonMetaFiles, ...balloonSpriteFiles].sort();
}

function requireReplace(source: string, needle: string, replacement: string, label: string): string {
  if (!source.includes(needle)) {
    throw new Error(`FAIRY_HOSTED_HTML: missing ${label} (${needle})`);
  }
  return source.replace(needle, replacement);
}

/**
 * Stamp hosted HTML files and emit active version sentinels under `hostedDir/versions/`.
 *
 * Removes any previous sentinel files before writing the current build's three
 * sentinels so rsync `--delete` retires old versions on `bear-files`.
 */
export function stampHosted(hostedDir: string): HostedVersions {
  const assetPaths = collectRuntimeAssets(hostedDir);
  const hash = createHash("sha256");
  for (const rel of assetPaths) {
    hash.update(`${rel}\0`, "utf8");
    hash.update(readFileSync(join(hostedDir, ...rel.split("/"))));
  }
  const assetVersion = hash.digest("hex").slice(0, 12);
  const bearJsVersion = sha256Short(readFileSync(join(hostedDir, "bear.js")));
  const balloonsJsVersion = sha256Short(readFileSync(join(hostedDir, "balloons.js")));

  const hostedCall =
    `openBear(document, window, { birthday: true, theme: "winter", plateFolder: "/bear", assetVersion: "${assetVersion}" });`;
  const rawBearHtml = readFileSync(join(hostedDir, "bear.html"), "utf8");
  let hostedBearHtml = requireReplace(rawBearHtml, POSTER_PATH, `${POSTER_PATH}?v=${assetVersion}`, "poster path");
  hostedBearHtml = requireReplace(hostedBearHtml, BEAR_JS_IMPORT, `${BEAR_JS_IMPORT}?v=${bearJsVersion}`, "bear.js import");
  hostedBearHtml = requireReplace(hostedBearHtml, MOONSTONE_SINK_CALL, hostedCall, "moonstone reportSink call");
  if (hostedBearHtml.includes("reportSink") || hostedBearHtml.includes("/api/client-log")) {
    throw new Error("FAIRY_HOSTED_BEACON: hosted HTML must not retain reportSink or /api/client-log");
  }
  writeFileSync(join(hostedDir, "bear.html"), hostedBearHtml, "utf8");
  writeFileSync(join(hostedDir, "index.html"), hostedBearHtml, "utf8");

  const rawBalloonsHtml = readFileSync(join(hostedDir, "balloons.html"), "utf8");
  const hostedBalloonsHtml = requireReplace(
    rawBalloonsHtml,
    BALLOONS_JS_IMPORT,
    `${BALLOONS_JS_IMPORT}?v=${balloonsJsVersion}`,
    "balloons.js import",
  );
  writeFileSync(join(hostedDir, "balloons.html"), hostedBalloonsHtml, "utf8");

  const versionsDir = join(hostedDir, VERSIONS_DIR);
  rmSync(versionsDir, { recursive: true, force: true });
  mkdirSync(versionsDir, { recursive: true });
  writeFileSync(join(versionsDir, `assets-${assetVersion}`), `${assetVersion}\n`, "utf8");
  writeFileSync(join(versionsDir, `bear-js-${bearJsVersion}`), `${bearJsVersion}\n`, "utf8");
  writeFileSync(join(versionsDir, `balloons-js-${balloonsJsVersion}`), `${balloonsJsVersion}\n`, "utf8");

  return { assetVersion, bearJsVersion, balloonsJsVersion };
}

/** CLI entry point invoked by `app/Makefile` `build-hosted`. */
export function runStampCli(argv: readonly string[]): HostedVersions {
  const target = argv[0];
  if (argv.length !== 1 || target === undefined || target === "") {
    throw new Error("FAIRY_HOSTED_USAGE: pass exactly one hosted build directory");
  }
  return stampHosted(target);
}
