import { execFileSync } from "node:child_process";
import { mkdirSync, mkdtempSync, readdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { runStampCli, stampHosted, VERSIONS_DIR } from "../src/hosted/stamp.js";

const APP_ROOT = resolve(fileURLToPath(new URL("..", import.meta.url)));

const BASE_BEAR_HTML = [
  "<!doctype html>",
  "<img src=\"/bear/poster.webp\">",
  "<script type=\"module\">",
  "import { openBear } from './bear.js';",
  "openBear(document, window, { reportSink: '/api/client-log' });",
  "</script>",
].join("\n");

const BASE_BALLOONS_HTML = [
  "<!doctype html>",
  "<script type=\"module\">",
  "import { startBalloons } from './balloons.js';",
  "startBalloons(document, window);",
  "</script>",
].join("\n");

function makeHostedFixture(overrides: {
  readonly bearHtml?: string;
  readonly balloonsHtml?: string;
  readonly spriteBytes?: string;
  readonly omitBearWebp?: boolean;
  readonly omitBalloonPng?: boolean;
} = {}): string {
  const dir = mkdtempSync(join(tmpdir(), "fairy-hosted-stamp-"));
  mkdirSync(join(dir, "bear"), { recursive: true });
  mkdirSync(join(dir, "balloons", "sprites"), { recursive: true });
  writeFileSync(join(dir, "bear.html"), overrides.bearHtml ?? BASE_BEAR_HTML, "utf8");
  writeFileSync(join(dir, "index.html"), overrides.bearHtml ?? BASE_BEAR_HTML, "utf8");
  writeFileSync(join(dir, "balloons.html"), overrides.balloonsHtml ?? BASE_BALLOONS_HTML, "utf8");
  writeFileSync(join(dir, "bear.js"), "console.log('bear');\n", "utf8");
  writeFileSync(join(dir, "balloons.js"), "console.log('balloons');\n", "utf8");
  writeFileSync(join(dir, "bear", "sprites.json"), "{\"fps\":12}\n", "utf8");
  writeFileSync(join(dir, "balloons", "sprites.json"), "{\"version\":1}\n", "utf8");
  if (overrides.omitBearWebp !== true) {
    writeFileSync(join(dir, "bear", "poster.webp"), "RIFFposter", "utf8");
    writeFileSync(join(dir, "bear", "spr_idle_00.webp"), "RIFFidle", "utf8");
  }
  if (overrides.omitBalloonPng !== true) {
    writeFileSync(join(dir, "balloons", "sprites", "01_M.png"), overrides.spriteBytes ?? "PNG-v1", "utf8");
  }
  return dir;
}

describe("hosted-build version stamper", () => {
  it("stamps HTML with active versions, writes three sentinels, and retires old sentinels on rebuild", () => {
    const dir = makeHostedFixture();
    try {
      const first = stampHosted(dir);
      expect(first.assetVersion).toMatch(/^[0-9a-f]{12}$/);
      expect(first.bearJsVersion).toMatch(/^[0-9a-f]{12}$/);
      expect(first.balloonsJsVersion).toMatch(/^[0-9a-f]{12}$/);

      const bearHtml = readFileSync(join(dir, "bear.html"), "utf8");
      const indexHtml = readFileSync(join(dir, "index.html"), "utf8");
      expect(indexHtml).toBe(bearHtml);
      expect(bearHtml).toContain(`/bear/poster.webp?v=${first.assetVersion}`);
      expect(bearHtml).toContain(`./bear.js?v=${first.bearJsVersion}`);
      expect(bearHtml).toContain(`assetVersion: "${first.assetVersion}"`);
      expect(bearHtml).not.toContain("reportSink");
      expect(bearHtml).not.toContain("/api/client-log");

      const balloonsHtml = readFileSync(join(dir, "balloons.html"), "utf8");
      expect(balloonsHtml).toContain(`./balloons.js?v=${first.balloonsJsVersion}`);

      expect(readdirSync(join(dir, VERSIONS_DIR)).sort()).toEqual([
        `assets-${first.assetVersion}`,
        `balloons-js-${first.balloonsJsVersion}`,
        `bear-js-${first.bearJsVersion}`,
      ].sort());

      // Broken-invariant rebuild: sprite bytes change -> old sentinel must be removed, new one written.
      writeFileSync(join(dir, "bear.html"), BASE_BEAR_HTML, "utf8");
      writeFileSync(join(dir, "balloons.html"), BASE_BALLOONS_HTML, "utf8");
      writeFileSync(join(dir, "balloons", "sprites", "01_M.png"), "PNG-v2", "utf8");
      const second = stampHosted(dir);
      expect(second.assetVersion).not.toBe(first.assetVersion);
      const afterSentinels = readdirSync(join(dir, VERSIONS_DIR));
      expect(afterSentinels).not.toContain(`assets-${first.assetVersion}`);
      expect(afterSentinels).toContain(`assets-${second.assetVersion}`);
    } finally {
      rmSync(dir, { recursive: true, force: true });
    }
  });

  it("refuses empty sprite sets, missing HTML hooks, stray reportSink beacons, and bad CLI argv", () => {
    const noWebp = makeHostedFixture({ omitBearWebp: true });
    const noPng = makeHostedFixture({ omitBalloonPng: true });
    const noSink = makeHostedFixture({ bearHtml: "<img src=\"/bear/poster.webp\"><script>./bear.js</script>" });
    const strayBeacon = makeHostedFixture({
      bearHtml: `${BASE_BEAR_HTML}\n<!-- /api/client-log -->`,
    });
    const straySink = makeHostedFixture({
      bearHtml: `${BASE_BEAR_HTML}\n<!-- reportSink -->`,
    });
    const noBalloonsJs = makeHostedFixture({ balloonsHtml: "<!doctype html><script></script>" });
    try {
      expect(() => stampHosted(noWebp)).toThrow(/FAIRY_HOSTED_EMPTY/);
      expect(() => stampHosted(noPng)).toThrow(/FAIRY_HOSTED_EMPTY/);
      expect(() => stampHosted(noSink)).toThrow(/FAIRY_HOSTED_HTML/);
      expect(() => stampHosted(strayBeacon)).toThrow(/FAIRY_HOSTED_BEACON/);
      expect(() => stampHosted(straySink)).toThrow(/FAIRY_HOSTED_BEACON/);
      expect(() => stampHosted(noBalloonsJs)).toThrow(/FAIRY_HOSTED_HTML/);
      expect(() => runStampCli([])).toThrow(/FAIRY_HOSTED_USAGE/);
      expect(() => runStampCli([""])).toThrow(/FAIRY_HOSTED_USAGE/);
      expect(() => runStampCli(["a", "b"])).toThrow(/FAIRY_HOSTED_USAGE/);
    } finally {
      for (const dir of [noWebp, noPng, noSink, strayBeacon, straySink, noBalloonsJs]) {
        rmSync(dir, { recursive: true, force: true });
      }
    }
  });

  it("executes via runStampCli in-process and through the Makefile node invocation", () => {
    const dir = makeHostedFixture();
    try {
      const viaFn = runStampCli([dir]);
      expect(readFileSync(join(dir, VERSIONS_DIR, `assets-${viaFn.assetVersion}`), "utf8")).toBe(
        `${viaFn.assetVersion}\n`,
      );

      writeFileSync(join(dir, "bear.html"), BASE_BEAR_HTML, "utf8");
      writeFileSync(join(dir, "balloons.html"), BASE_BALLOONS_HTML, "utf8");
      execFileSync(
        process.execPath,
        ["-e", "import('./src/hosted/stamp.ts').then(m => m.runStampCli(process.argv.slice(1)))", dir],
        { cwd: APP_ROOT, stdio: "pipe" },
      );
      expect(readdirSync(join(dir, VERSIONS_DIR))).toContain(`assets-${viaFn.assetVersion}`);
    } finally {
      rmSync(dir, { recursive: true, force: true });
    }
  });
});
