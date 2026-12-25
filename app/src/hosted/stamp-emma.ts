/**
 * Hosted-build version stamper and privacy/allowlist guard for `make build-emma`.
 *
 * Enforces the closed allowlist of files served for `emma.austinwagner.org`,
 * rejects private paths or studio names anywhere in served outputs, computes
 * deterministic 12-hex SHA-256 versions (`assets-<ver>`, `emma-js-<ver>`),
 * stamps `index.html`, writes active sentinels under `versions/`, and records
 * output hashes in non-served `.emma-build-provenance.json`.
 */
import { createHash } from "node:crypto";
import { existsSync, mkdirSync, readdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { join } from "node:path";

/** Subdirectory under `dist-emma/` holding active version sentinel files. */
export const EMMA_VERSIONS_DIR = "versions";

/** Non-served local provenance file kept beside `dist-emma/` outputs (excluded from mirror/nginx). */
export const EMMA_PROVENANCE_FILE = ".emma-build-provenance.json";

/** Closed set of versioned media files hashed into `assets-<12hex>`. */
export const EMMA_MEDIA_FILES: readonly string[] = [
  "emma/parker-desktop.mp4",
  "emma/parker-phone.mp4",
  "emma/poster-desktop.webp",
  "emma/poster-phone.webp",
];

/** Closed set of top-level served files. */
export const EMMA_TOP_FILES: readonly string[] = [
  "index.html",
  "emma.js",
  "manifest.webmanifest",
];

const FORBIDDEN_MARKERS: readonly string[] = [
  "ref-photos",
  "sculpt.npz",
  "tones.npz",
  "/home/",
  "/users/",
  "blender",
  "lavf",
];

const PHONE_POSTER_PATH = "/emma/poster-phone.webp";
const DESKTOP_POSTER_PATH = "/emma/poster-desktop.webp";
const EMMA_JS_IMPORT = "./emma.js";
const OPEN_EMMA_CALL = 'openEmma(document, window, { assetVersion: "" });';

/** Content-addressed 12-hex version tokens and served-file SHA-256 map emitted by one build. */
export interface EmmaVersions {
  readonly assetVersion: string;
  readonly emmaJsVersion: string;
  readonly servedSha256: Readonly<Record<string, string>>;
}

function sha256Hex(data: Buffer): string {
  return createHash("sha256").update(data).digest("hex");
}

function listFiles(root: string, prefix = ""): string[] {
  const found: string[] = [];
  for (const entry of readdirSync(join(root, ...prefix.split("/").filter(Boolean)), { withFileTypes: true })) {
    const rel = prefix === "" ? entry.name : `${prefix}/${entry.name}`;
    if (entry.isDirectory()) {
      found.push(...listFiles(root, rel));
    } else {
      found.push(rel);
    }
  }
  return found.sort();
}

function requireReplace(source: string, needle: string, replacement: string, label: string): string {
  if (!source.includes(needle)) {
    throw new Error(`FAIRY_EMMA_HTML: missing ${label} (${needle})`);
  }
  return source.replace(needle, replacement);
}

function assertNoPrivateMarkers(rel: string, data: Buffer): void {
  const text = data.toString("latin1").toLowerCase();
  for (const marker of FORBIDDEN_MARKERS) {
    if (text.includes(marker)) {
      throw new Error(`FAIRY_EMMA_PRIVATE: served file ${rel} contains forbidden marker ${marker}`);
    }
  }
}

function readExistingProvenance(path: string): Record<string, unknown> {
  if (!existsSync(path)) {
    return {};
  }
  const parsed: unknown = JSON.parse(readFileSync(path, "utf8"));
  if (typeof parsed !== "object" || parsed === null || Array.isArray(parsed)) {
    throw new Error(`FAIRY_EMMA_PROVENANCE: ${EMMA_PROVENANCE_FILE} must be a JSON object`);
  }
  const out: Record<string, unknown> = {};
  for (const [key, value] of Object.entries(parsed)) {
    out[key] = value;
  }
  return out;
}

/**
 * Validate, stamp, and write version sentinels for an Emma build directory (`dist-emma`).
 *
 * Refuses missing or unexpected files and private markers before retiring old sentinels.
 */
export function stampEmma(emmaDir: string): EmmaVersions {
  const expectedFiles = new Set<string>([...EMMA_TOP_FILES, ...EMMA_MEDIA_FILES]);
  const actualFiles = listFiles(emmaDir).filter(
    rel => rel !== EMMA_PROVENANCE_FILE && !rel.startsWith(`${EMMA_VERSIONS_DIR}/`),
  );

  for (const required of expectedFiles) {
    if (!actualFiles.includes(required)) {
      throw new Error(`FAIRY_EMMA_FILES: missing required served file ${required}`);
    }
  }
  const unexpected = actualFiles.filter(rel => !expectedFiles.has(rel));
  if (unexpected.length > 0) {
    throw new Error(`FAIRY_EMMA_FILES: unexpected file(s) in served tree: ${unexpected.join(", ")}`);
  }

  const assetHash = createHash("sha256");
  const servedSha256: Record<string, string> = {};
  for (const rel of [...EMMA_MEDIA_FILES].sort()) {
    const bytes = readFileSync(join(emmaDir, ...rel.split("/")));
    assertNoPrivateMarkers(rel, bytes);
    servedSha256[rel] = sha256Hex(bytes);
    assetHash.update(`${rel}\0`, "utf8");
    assetHash.update(bytes);
  }
  const assetVersion = assetHash.digest("hex").slice(0, 12);

  const emmaJsBytes = readFileSync(join(emmaDir, "emma.js"));
  assertNoPrivateMarkers("emma.js", emmaJsBytes);
  const emmaJsHash = sha256Hex(emmaJsBytes);
  const emmaJsVersion = emmaJsHash.slice(0, 12);
  servedSha256["emma.js"] = emmaJsHash;

  const manifestBytes = readFileSync(join(emmaDir, "manifest.webmanifest"));
  assertNoPrivateMarkers("manifest.webmanifest", manifestBytes);
  servedSha256["manifest.webmanifest"] = sha256Hex(manifestBytes);

  const rawHtml = readFileSync(join(emmaDir, "index.html"), "utf8");
  let stampedHtml = requireReplace(
    rawHtml,
    PHONE_POSTER_PATH,
    `${PHONE_POSTER_PATH}?v=${assetVersion}`,
    "phone poster path",
  );
  stampedHtml = requireReplace(
    stampedHtml,
    DESKTOP_POSTER_PATH,
    `${DESKTOP_POSTER_PATH}?v=${assetVersion}`,
    "desktop poster path",
  );
  stampedHtml = requireReplace(
    stampedHtml,
    EMMA_JS_IMPORT,
    `${EMMA_JS_IMPORT}?v=${emmaJsVersion}`,
    "emma.js import",
  );
  stampedHtml = requireReplace(
    stampedHtml,
    OPEN_EMMA_CALL,
    `openEmma(document, window, { assetVersion: "${assetVersion}" });`,
    "openEmma call",
  );
  const stampedHtmlBytes = Buffer.from(stampedHtml, "utf8");
  assertNoPrivateMarkers("index.html", stampedHtmlBytes);
  writeFileSync(join(emmaDir, "index.html"), stampedHtmlBytes);
  servedSha256["index.html"] = sha256Hex(stampedHtmlBytes);

  const versionsDir = join(emmaDir, EMMA_VERSIONS_DIR);
  rmSync(versionsDir, { recursive: true, force: true });
  mkdirSync(versionsDir, { recursive: true });
  writeFileSync(join(versionsDir, `assets-${assetVersion}`), `${assetVersion}\n`, "utf8");
  writeFileSync(join(versionsDir, `emma-js-${emmaJsVersion}`), `${emmaJsVersion}\n`, "utf8");

  const provenancePath = join(emmaDir, EMMA_PROVENANCE_FILE);
  const provenance = {
    ...readExistingProvenance(provenancePath),
    assetVersion,
    emmaJsVersion,
    servedSha256,
  };
  writeFileSync(provenancePath, `${JSON.stringify(provenance, null, 2)}\n`, "utf8");

  return { assetVersion, emmaJsVersion, servedSha256 };
}

/** CLI entry point invoked by `app/Makefile` `build-emma`. */
export function runEmmaStampCli(argv: readonly string[]): EmmaVersions {
  const target = argv[0];
  if (argv.length !== 1 || target === undefined || target === "") {
    throw new Error("FAIRY_EMMA_USAGE: pass exactly one emma build directory");
  }
  return stampEmma(target);
}
