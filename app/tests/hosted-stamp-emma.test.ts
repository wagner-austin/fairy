import { execFileSync } from "node:child_process";
import { mkdirSync, mkdtempSync, readdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import {
  EMMA_PROVENANCE_FILE,
  EMMA_VERSIONS_DIR,
  runEmmaStampCli,
  stampEmma,
} from "../src/hosted/stamp-emma.js";

const APP_ROOT = resolve(fileURLToPath(new URL("..", import.meta.url)));

const BASE_EMMA_HTML = [
  "<!doctype html>",
  '<main><img class="poster" src="/emma/poster.webp" width="1920" height="864">',
  '<video autoplay loop muted playsinline></video></main>',
  '<script type="module">',
  "import { openEmma } from './emma.js';",
  'openEmma(document, window, { assetVersion: "" });',
  "</script>",
].join("\n");

function makeEmmaFixture(overrides: {
  readonly html?: string;
  readonly js?: string;
  readonly videoBytes?: string;
  readonly omitFile?: string;
  readonly extraFile?: readonly [string, string];
  readonly provenance?: string;
} = {}): string {
  const dir = mkdtempSync(join(tmpdir(), "fairy-emma-stamp-"));
  mkdirSync(join(dir, "emma"), { recursive: true });
  const files: Readonly<Record<string, string>> = {
    "index.html": overrides.html ?? BASE_EMMA_HTML,
    "emma.js": overrides.js ?? "export function openEmma(){}\n",
    "manifest.webmanifest": '{"name":"Parker"}\n',
    "emma/parker.mp4": overrides.videoBytes ?? "ftypisom-stage-v1",
    "emma/poster.webp": "RIFFstage",
  };
  for (const [rel, content] of Object.entries(files)) {
    if (rel === overrides.omitFile) {
      continue;
    }
    writeFileSync(join(dir, ...rel.split("/")), content, "utf8");
  }
  if (overrides.extraFile !== undefined) {
    const [rel, content] = overrides.extraFile;
    writeFileSync(join(dir, ...rel.split("/")), content, "utf8");
  }
  if (overrides.provenance !== undefined) {
    writeFileSync(join(dir, EMMA_PROVENANCE_FILE), overrides.provenance, "utf8");
  }
  return dir;
}

describe("emma-build version stamper", () => {
  it("stamps HTML, writes two sentinels, records provenance, and retires stale sentinels", () => {
    const dir = makeEmmaFixture({ provenance: '{"fps":12}\n' });
    try {
      const first = stampEmma(dir);
      expect(first.assetVersion).toMatch(/^[0-9a-f]{12}$/);
      expect(first.emmaJsVersion).toMatch(/^[0-9a-f]{12}$/);

      const html = readFileSync(join(dir, "index.html"), "utf8");
      expect(html).toContain(`/emma/poster.webp?v=${first.assetVersion}`);
      expect(html).toContain(`./emma.js?v=${first.emmaJsVersion}`);
      expect(html).toContain(`assetVersion: "${first.assetVersion}"`);

      expect(readdirSync(join(dir, EMMA_VERSIONS_DIR)).sort()).toEqual([
        `assets-${first.assetVersion}`,
        `emma-js-${first.emmaJsVersion}`,
      ]);

      const prov: unknown = JSON.parse(readFileSync(join(dir, EMMA_PROVENANCE_FILE), "utf8"));
      expect(prov).toMatchObject({
        fps: 12,
        assetVersion: first.assetVersion,
        emmaJsVersion: first.emmaJsVersion,
      });

      writeFileSync(join(dir, "index.html"), BASE_EMMA_HTML, "utf8");
      writeFileSync(join(dir, "emma", "parker.mp4"), "ftypisom-stage-v2", "utf8");
      const second = stampEmma(dir);
      expect(second.assetVersion).not.toBe(first.assetVersion);
      const sentinels = readdirSync(join(dir, EMMA_VERSIONS_DIR));
      expect(sentinels).not.toContain(`assets-${first.assetVersion}`);
      expect(sentinels).toContain(`assets-${second.assetVersion}`);
    } finally {
      rmSync(dir, { recursive: true, force: true });
    }
  });

  it("refuses missing or unexpected files, retired phone crops, private markers, malformed HTML/provenance, and bad CLI argv", () => {
    const missing = makeEmmaFixture({ omitFile: "emma/parker.mp4" });
    const unexpected = makeEmmaFixture({ extraFile: ["emma/parker-phone.mp4", "MP4"] });
    const leakyMedia = makeEmmaFixture({ videoBytes: "contains /home/private path" });
    const leakyHtml = makeEmmaFixture({ html: `${BASE_EMMA_HTML}\n<!-- Blender 5.0 -->` });
    const badHtml = makeEmmaFixture({ html: "<!doctype html><video></video>" });
    const badProv = makeEmmaFixture({ provenance: "[1,2,3]\n" });
    const noProv = makeEmmaFixture();
    try {
      expect(() => stampEmma(missing)).toThrow(/FAIRY_EMMA_FILES: missing required served file/);
      expect(() => stampEmma(unexpected)).toThrow(/FAIRY_EMMA_FILES: unexpected file/);
      expect(() => stampEmma(leakyMedia)).toThrow(/FAIRY_EMMA_PRIVATE/);
      expect(() => stampEmma(leakyHtml)).toThrow(/FAIRY_EMMA_PRIVATE/);
      expect(() => stampEmma(badHtml)).toThrow(/FAIRY_EMMA_HTML/);
      expect(() => stampEmma(badProv)).toThrow(/FAIRY_EMMA_PROVENANCE/);
      expect(stampEmma(noProv).assetVersion).toMatch(/^[0-9a-f]{12}$/);
      expect(() => runEmmaStampCli([])).toThrow(/FAIRY_EMMA_USAGE/);
      expect(() => runEmmaStampCli([""])).toThrow(/FAIRY_EMMA_USAGE/);
      expect(() => runEmmaStampCli(["a", "b"])).toThrow(/FAIRY_EMMA_USAGE/);
    } finally {
      for (const dir of [missing, unexpected, leakyMedia, leakyHtml, badHtml, badProv, noProv]) {
        rmSync(dir, { recursive: true, force: true });
      }
    }
  });

  it("executes via runEmmaStampCli in-process and through the Makefile node invocation", () => {
    const dir = makeEmmaFixture();
    try {
      const viaFn = runEmmaStampCli([dir]);
      expect(readFileSync(join(dir, EMMA_VERSIONS_DIR, `emma-js-${viaFn.emmaJsVersion}`), "utf8")).toBe(
        `${viaFn.emmaJsVersion}\n`,
      );
      writeFileSync(join(dir, "index.html"), BASE_EMMA_HTML, "utf8");
      execFileSync(
        process.execPath,
        ["-e", "import('./src/hosted/stamp-emma.ts').then(m => m.runEmmaStampCli(process.argv.slice(1)))", dir],
        { cwd: APP_ROOT, stdio: "pipe" },
      );
      expect(readdirSync(join(dir, EMMA_VERSIONS_DIR))).toContain(`assets-${viaFn.assetVersion}`);
    } finally {
      rmSync(dir, { recursive: true, force: true });
    }
  });
});
