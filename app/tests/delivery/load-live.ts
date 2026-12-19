/**
 * Live-site measurement harness for bear.austinwagner.org (never run in `make check`
 * because it reads the network). One harness covering:
 * - `--mode poke`: 5 real pointer pokes (press/release timing, per-frame trace, pixel box)
 * - `--mode load`: 5 runs per condition (cold fresh profile, returning visitor relaunched on
 *   same profile, same-tab reload, cold 20 Mbps / 40 ms RTT) with poster/awake/whole/bytes
 * - `--mode raf`: emulated S23 Ultra rAF (384x824 CSS px, DPR 3.75, touch, CDP CPU 4x) over
 *   first 10 s after awake (while decoding), 60 s idle once whole, and 60 s repeated pokes
 *
 * Usage:
 *   node tests/delivery/load-live.ts <url> [--mode all|poke|load|raf] [--pokes <N>] [--runs <N>] [--raf-seconds <N>]
 */
import assert from "node:assert/strict";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { chromium } from "playwright";
import type { Browser, Page } from "playwright";

const STAGE_WIDTH = 1600;
const STAGE_HEIGHT = 720;
const DEFAULT_POKES = 5;
const DEFAULT_RUNS = 5;
const DEFAULT_RAF_SECONDS = 60;
const DECODING_RAF_SECONDS = 10;
const MAX_MEDIAN_PRESS_MS = 40;
const MAX_MEDIAN_RELEASE_MS = 120;
const MAX_CHANGED_BOX_PX = 76;
const MIN_RAF_MEDIAN_FPS = 55;
const S23_VIEWPORT = { width: 384, height: 824 } as const;
const S23_DPR = 3.75;
const S23_CPU_THROTTLE = 4;
const CROP_HALF_PX = 100;
const CROP_SIZE_PX = CROP_HALF_PX * 2;

const LOAD_TARGETS = {
  returningWholeMs: 4500,
  coldWholeMs: 5000,
  reloadWholeMs: 5000,
  cold20WholeMs: 21_000,
  coldAwakeMs: 1330,
  cold20AwakeMs: 3210,
  cold20PosterMs: 580,
} as const;

/** 2026-12-19 poke baseline constants at fairy 463a877, printed beside the new values. */
const BASELINE = {
  radius: 72,
  patch: 144,
  pressMs: 60,
  releaseMs: 220,
  inwardX: 15,
  inwardY: 10,
  inwardYBias: 4,
  shadowAlpha: 0.11,
} as const;

type RunMode = "all" | "poke" | "load" | "raf";

interface CliOptions {
  readonly url: string;
  readonly mode: RunMode;
  readonly pokes: number;
  readonly runs: number;
  readonly rafSeconds: number;
}

interface FrameSample {
  readonly dtFromDownMs: number;
  readonly poke: number;
  readonly clip: string;
  readonly picture: string;
  readonly x: number;
}

interface PixelBox {
  readonly sameFrame: boolean;
  readonly postSameFrame: boolean;
  readonly changedPixels: number;
  readonly width: number;
  readonly height: number;
  readonly rawWidth: number;
  readonly rawHeight: number;
  readonly minDx: number;
  readonly maxDx: number;
  readonly minDy: number;
  readonly maxDy: number;
  readonly controlChangedPixels: number;
  readonly centerBrightnessRatio: number;
}

interface PokeResult {
  readonly index: number;
  readonly stageX: number;
  readonly stageY: number;
  readonly posture: string;
  readonly pressMs: number;
  readonly releaseMs: number;
  readonly frames: readonly FrameSample[];
  readonly box: PixelBox;
}

interface InPageCapture {
  readonly downAt: number;
  readonly upAt: number;
  readonly pressedAt: number;
  readonly restedAt: number;
  readonly frames: readonly FrameSample[];
  readonly sameFrame: boolean;
  readonly postSameFrame: boolean;
  readonly preCrop: readonly number[];
  readonly controlCrop: readonly number[];
  readonly pressedCrop: readonly number[];
  readonly postCrop: readonly number[];
}

interface RafWindowResult {
  readonly startedIso: string;
  readonly endedIso: string;
  readonly frames: number;
  readonly medianDtMs: number;
  readonly p95DtMs: number;
  readonly medianFps: number;
  readonly observedPokeFrames: number;
}

interface LoadRunResult {
  readonly condition: string;
  readonly runIndex: number;
  readonly instant: string;
  readonly requests: number;
  readonly networkRequests: number;
  readonly wireBytes: number;
  readonly manifestRequests: number;
  readonly beaconRequests: number;
  readonly notFoundResponses: number;
  readonly posterMs: number;
  readonly awakeMs: number;
  readonly wholeMs: number;
  readonly pageErrors: readonly string[];
}

function parsePositiveInt(flag: string, value: string | undefined): number {
  if (value === undefined || !/^[1-9]\d*$/.test(value)) {
    throw new Error(`LOAD_LIVE_USAGE: ${flag} requires a positive integer, got ${String(value)}.`);
  }
  return Number(value);
}

function parseArgs(argv: readonly string[]): CliOptions {
  let url: string | null = null;
  let mode: RunMode = "all";
  let pokes = DEFAULT_POKES;
  let runs = DEFAULT_RUNS;
  let rafSeconds = DEFAULT_RAF_SECONDS;
  for (let index = 0; index < argv.length; index += 1) {
    const arg = argv[index];
    if (arg === undefined) continue;
    if (arg === "--pokes") {
      pokes = parsePositiveInt("--pokes", argv[index + 1]);
      index += 1;
      continue;
    }
    if (arg === "--runs") {
      runs = parsePositiveInt("--runs", argv[index + 1]);
      index += 1;
      continue;
    }
    if (arg === "--raf-seconds") {
      rafSeconds = parsePositiveInt("--raf-seconds", argv[index + 1]);
      index += 1;
      continue;
    }
    if (arg === "--mode") {
      const next = argv[index + 1];
      if (next !== "all" && next !== "poke" && next !== "load" && next !== "raf") {
        throw new Error(`LOAD_LIVE_USAGE: --mode must be all, poke, load, or raf, got ${String(next)}.`);
      }
      mode = next;
      index += 1;
      continue;
    }
    if (arg.startsWith("-")) throw new Error(`LOAD_LIVE_USAGE: Unknown option ${arg}.`);
    if (url !== null) throw new Error(`LOAD_LIVE_USAGE: Unexpected extra positional argument ${arg}.`);
    let parsed: URL;
    try {
      parsed = new URL(arg);
    } catch {
      throw new Error(`LOAD_LIVE_USAGE: Invalid URL ${arg}.`);
    }
    if (parsed.protocol !== "http:" && parsed.protocol !== "https:") {
      throw new Error(`LOAD_LIVE_USAGE: URL must use http or https, got ${parsed.protocol}.`);
    }
    url = parsed.toString();
  }
  if (url === null) throw new Error("LOAD_LIVE_USAGE: Expected <url> (e.g. https://bear.austinwagner.org/).");
  return { url, mode, pokes, runs, rafSeconds };
}

function percentile(values: readonly number[], fraction: number): number {
  assert(values.length > 0, "LOAD_LIVE_EMPTY: Cannot take percentile of empty series.");
  const sorted = [...values].sort((a, b) => a - b);
  if (fraction === 0.5 && sorted.length % 2 === 0) {
    const low = sorted[sorted.length / 2 - 1];
    const high = sorted[sorted.length / 2];
    assert(low !== undefined && high !== undefined);
    return (low + high) / 2;
  }
  const index = Math.min(sorted.length - 1, Math.floor(sorted.length * fraction));
  const picked = sorted[index];
  assert(picked !== undefined);
  return picked;
}

function measurePixelBox(
  pre: readonly number[],
  control: readonly number[],
  pressed: readonly number[],
  post: readonly number[],
  sameFrame: boolean,
  postSameFrame: boolean,
): PixelBox {
  let controlChanged = 0;
  let changed = 0;
  let minX = CROP_SIZE_PX, maxX = -1, minY = CROP_SIZE_PX, maxY = -1;
  let rawMinX = CROP_SIZE_PX, rawMaxX = -1, rawMinY = CROP_SIZE_PX, rawMaxY = -1;
  let preSum = 0, pressedSum = 0;

  for (let y = 0; y < CROP_SIZE_PX; y += 1) {
    for (let x = 0; x < CROP_SIZE_PX; x += 1) {
      const offset = (y * CROP_SIZE_PX + x) * 4;
      const pr = pre[offset] ?? 0, pg = pre[offset + 1] ?? 0, pb = pre[offset + 2] ?? 0;
      const xr = pressed[offset] ?? 0, xg = pressed[offset + 1] ?? 0, xb = pressed[offset + 2] ?? 0;
      const cr = control[offset] ?? 0, cg = control[offset + 1] ?? 0, cb = control[offset + 2] ?? 0;

      if (Math.abs(x - CROP_HALF_PX) < 8 && y >= CROP_HALF_PX - 11 && y < CROP_HALF_PX + 5) {
        preSum += pr + pg + pb;
        pressedSum += xr + xg + xb;
      }

      const controlDiff = Math.max(Math.abs(pr - cr), Math.abs(pg - cg), Math.abs(pb - cb));
      if (controlDiff > 2) controlChanged += 1;
      const pressDiff = Math.max(Math.abs(xr - pr), Math.abs(xg - pg), Math.abs(xb - pb));
      if (pressDiff > 2 && controlDiff <= 2) {
        if (x < rawMinX) rawMinX = x;
        if (x > rawMaxX) rawMaxX = x;
        if (y < rawMinY) rawMinY = y;
        if (y > rawMaxY) rawMaxY = y;
        let isPoke = true;
        if (postSameFrame) {
          const qr = post[offset] ?? 0, qg = post[offset + 1] ?? 0, qb = post[offset + 2] ?? 0;
          const revertDiff = Math.max(Math.abs(pr - qr), Math.abs(pg - qg), Math.abs(pb - qb));
          const releaseDiff = Math.max(Math.abs(xr - qr), Math.abs(xg - qg), Math.abs(xb - qb));
          isPoke = revertDiff <= 4 && releaseDiff > 2;
        }
        if (isPoke) {
          changed += 1;
          if (x < minX) minX = x;
          if (x > maxX) maxX = x;
          if (y < minY) minY = y;
          if (y > maxY) maxY = y;
        }
      }
    }
  }
  return {
    sameFrame,
    postSameFrame,
    changedPixels: changed,
    width: maxX >= minX ? maxX - minX + 1 : 0,
    height: maxY >= minY ? maxY - minY + 1 : 0,
    rawWidth: rawMaxX >= rawMinX ? rawMaxX - rawMinX + 1 : 0,
    rawHeight: rawMaxY >= rawMinY ? rawMaxY - rawMinY + 1 : 0,
    minDx: maxX >= minX ? minX - CROP_HALF_PX : 0,
    maxDx: maxX >= minX ? maxX - CROP_HALF_PX : 0,
    minDy: maxY >= minY ? minY - CROP_HALF_PX : 0,
    maxDy: maxY >= minY ? maxY - CROP_HALF_PX : 0,
    controlChangedPixels: controlChanged,
    centerBrightnessRatio: preSum > 0 ? pressedSum / preSum : 1,
  };
}

async function waitForPageWhole(page: Page, url: string): Promise<string> {
  await page.goto(url, { waitUntil: "domcontentloaded", timeout: 30_000 });
  await page.waitForFunction(() => {
    const canvas = document.querySelector("canvas");
    const meter = document.querySelector("progress");
    return canvas instanceof HTMLCanvasElement
      && canvas.dataset.clip !== undefined
      && canvas.dataset.balloons === "ready"
      && meter instanceof HTMLProgressElement
      && meter.hidden;
  }, undefined, { timeout: 60_000 });
  return page.evaluate(() => [...document.querySelectorAll("script")].map(el => el.getAttribute("src") ?? el.textContent ?? "").join(" | "));
}

async function waitForStationaryBear(page: Page): Promise<{ readonly x: number; readonly y: number; readonly posture: string }> {
  for (let attempt = 0; attempt < 3; attempt += 1) {
    await page.waitForFunction(() => {
      const canvas = document.querySelector("canvas");
      if (!(canvas instanceof HTMLCanvasElement)) return false;
      const clip = canvas.dataset.clip;
      const poke = Number(canvas.dataset.poke ?? "NaN");
      return (clip === "idle" || clip === "sitIdle") && poke === 0;
    }, undefined, { timeout: 25_000 });
    const info = await page.locator("canvas").evaluate(canvas => ({
      x: Number(canvas.dataset.x ?? "NaN"),
      posture: canvas.dataset.posture ?? "",
    }));
    assert(Number.isFinite(info.x), "LOAD_LIVE_BEAR_X: canvas.dataset.x is missing.");
    if (info.x >= 320 && info.x <= 1280) {
      return { x: info.x, y: info.posture === "sitting" ? 580 : 530, posture: info.posture };
    }
    const rect = await page.locator("canvas").boundingBox();
    assert(rect !== null, "LOAD_LIVE_CANVAS_BOX: canvas has no bounding box.");
    await page.mouse.click(rect.x + (620 * rect.width) / STAGE_WIDTH, rect.y + (690 * rect.height) / STAGE_HEIGHT);
    await page.waitForTimeout(400);
  }
  throw new Error("LOAD_LIVE_BEAR_RANGE: Bear did not return to open meadow [320, 1280].");
}

async function runSinglePoke(page: Page, index: number): Promise<PokeResult> {
  const target = await waitForStationaryBear(page);
  const rect = await page.locator("canvas").boundingBox();
  assert(rect !== null, "LOAD_LIVE_CANVAS_BOX: canvas has no bounding box.");
  const clientX = rect.x + (target.x * rect.width) / STAGE_WIDTH;
  const clientY = rect.y + (target.y * rect.height) / STAGE_HEIGHT;

  await page.evaluate(() => new Promise<void>((resolve, reject) => {
    const canvas = document.querySelector("canvas");
    if (!(canvas instanceof HTMLCanvasElement)) { reject(new Error("Missing canvas")); return; }
    const startPicture = canvas.dataset.picture;
    const deadline = performance.now() + 2000;
    const poll = (): void => {
      if (canvas.dataset.picture !== startPicture) { resolve(); return; }
      if (performance.now() > deadline) { reject(new Error("Timed out waiting for picture tick")); return; }
      requestAnimationFrame(poll);
    };
    requestAnimationFrame(poll);
  }));

  await page.mouse.move(clientX, clientY);
  const capturePromise = page.evaluate(({ stageX, stageY, cropHalf, cropSize }) => new Promise<InPageCapture>((resolve, reject) => {
    const canvas = document.querySelector("canvas");
    if (!(canvas instanceof HTMLCanvasElement)) { reject(new Error("Missing canvas")); return; }
    const context = canvas.getContext("2d");
    if (context === null) { reject(new Error("Missing 2D canvas context")); return; }
    const cropLeft = Math.max(0, Math.min(canvas.width - cropSize, Math.round(stageX - cropHalf)));
    const cropTop = Math.max(0, Math.min(canvas.height - cropSize, Math.round(stageY - cropHalf)));
    const readCrop = (): number[] => [...context.getImageData(cropLeft, cropTop, cropSize, cropSize).data];

    let controlCrop: number[] | null = null;
    let preCrop: number[] | null = null;
    let preClip = "", prePicture = "", preX = 0;
    let pressedCrop: number[] | null = null;
    let sameFrame = false, readyForDown = false;
    let downAt: number | null = null, upAt: number | null = null;
    let pressedAt: number | null = null, restedAt: number | null = null;
    const frames: FrameSample[] = [];
    const deadline = performance.now() + 4000;

    const cleanup = (): void => {
      canvas.removeEventListener("pointerdown", onDown, true);
      canvas.removeEventListener("pointerup", onUp, true);
      Reflect.deleteProperty(window, "__loadLiveReady");
      Reflect.deleteProperty(window, "__loadLivePressed");
    };
    const onDown = (): void => { if (downAt === null) downAt = performance.now(); };
    const onUp = (): void => { if (downAt !== null && upAt === null) upAt = performance.now(); };
    canvas.addEventListener("pointerdown", onDown, true);
    canvas.addEventListener("pointerup", onUp, true);
    Reflect.set(window, "__loadLiveReady", false);
    Reflect.set(window, "__loadLivePressed", false);

    const tick = (): void => {
      const now = performance.now();
      if (now > deadline) {
        cleanup();
        reject(new Error(`Timed out capturing poke (downAt=${String(downAt)}, pressedAt=${String(pressedAt)}, upAt=${String(upAt)}, restedAt=${String(restedAt)})`));
        return;
      }
      const clip = canvas.dataset.clip ?? "";
      const picture = canvas.dataset.picture ?? "";
      const x = Number(canvas.dataset.x ?? "NaN");
      const poke = Number(canvas.dataset.poke ?? "NaN");
      if (!Number.isFinite(poke)) {
        cleanup();
        reject(new Error(`LOAD_LIVE_NO_POKE_DATASET: canvas.dataset.poke is ${String(canvas.dataset.poke)}.`));
        return;
      }
      if (controlCrop === null) { controlCrop = readCrop(); requestAnimationFrame(tick); return; }
      if (!readyForDown) {
        preCrop = readCrop(); preClip = clip; prePicture = picture; preX = x;
        readyForDown = true;
        Reflect.set(window, "__loadLiveReady", true);
        requestAnimationFrame(tick);
        return;
      }
      if (downAt !== null) {
        frames.push({ dtFromDownMs: Math.round((now - downAt) * 100) / 100, poke, clip, picture, x });
        if (pressedAt === null && poke >= 1) {
          pressedAt = now;
          pressedCrop = readCrop();
          sameFrame = clip === preClip && picture === prePicture && x === preX;
          Reflect.set(window, "__loadLivePressed", true);
        }
        if (upAt !== null && restedAt === null && poke === 0) {
          restedAt = now;
          const postCrop = readCrop();
          const postSameFrame = clip === preClip && picture === prePicture && x === preX;
          cleanup();
          resolve({
            downAt, upAt, pressedAt: pressedAt ?? now, restedAt, frames, sameFrame, postSameFrame,
            preCrop: preCrop ?? [], controlCrop, pressedCrop: pressedCrop ?? [], postCrop,
          });
          return;
        }
      }
      requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
  }), { stageX: target.x, stageY: target.y, cropHalf: CROP_HALF_PX, cropSize: CROP_SIZE_PX });

  await page.waitForFunction(() => Reflect.get(window, "__loadLiveReady") === true, undefined, { timeout: 2000 });
  await page.mouse.down();
  await page.waitForFunction(() => Reflect.get(window, "__loadLivePressed") === true, undefined, { timeout: 2000 });
  await page.waitForTimeout(20);
  await page.mouse.up();
  const captured = await capturePromise;

  return {
    index,
    stageX: target.x,
    stageY: target.y,
    posture: target.posture,
    pressMs: captured.pressedAt - captured.downAt,
    releaseMs: captured.restedAt - captured.upAt,
    frames: captured.frames,
    box: measurePixelBox(captured.preCrop, captured.controlCrop, captured.pressedCrop, captured.postCrop, captured.sameFrame, captured.postSameFrame),
  };
}

async function runPokeSuite(browser: Browser, url: string, pokes: number): Promise<void> {
  const pageErrors: string[] = [];
  const context = await browser.newContext({ viewport: { width: STAGE_WIDTH, height: STAGE_HEIGHT }, deviceScaleFactor: 1 });
  try {
    const page = await context.newPage();
    page.on("pageerror", error => { pageErrors.push(error.message); });
    const startedIso = new Date().toISOString();
    const bundleSrc = await waitForPageWhole(page, url);

    const results: PokeResult[] = [];
    for (let index = 1; index <= pokes; index += 1) results.push(await runSinglePoke(page, index));

    const medianPressMs = percentile(results.map(item => item.pressMs), 0.5);
    const medianReleaseMs = percentile(results.map(item => item.releaseMs), 0.5);
    const sameFrameBoxes = results.map(item => item.box).filter(box => box.sameFrame);
    const maxWidth = sameFrameBoxes.reduce((max, box) => Math.max(max, box.width), 0);
    const maxHeight = sameFrameBoxes.reduce((max, box) => Math.max(max, box.height), 0);
    const maxRawWidth = sameFrameBoxes.reduce((max, box) => Math.max(max, box.rawWidth), 0);
    const maxRawHeight = sameFrameBoxes.reduce((max, box) => Math.max(max, box.rawHeight), 0);
    const minChangedPixels = sameFrameBoxes.reduce((min, box) => Math.min(min, box.changedPixels), Infinity);
    const medianBrightnessRatio = sameFrameBoxes.length > 0 ? percentile(sameFrameBoxes.map(box => box.centerBrightnessRatio), 0.5) : Number.NaN;

    console.log(`MEASURED ${startedIso}: LOAD-LIVE POKE (${url})`);
    console.log(`page scripts: ${bundleSrc}`);
    console.log(`2026-12-19 baseline (fairy 463a877): radius=${String(BASELINE.radius)} px, patch=${String(BASELINE.patch)}x${String(BASELINE.patch)} px, press/release=${String(BASELINE.pressMs)}/${String(BASELINE.releaseMs)} ms, inward=${String(BASELINE.inwardX)}/${String(BASELINE.inwardY)}+${String(BASELINE.inwardYBias)} px, shadowAlpha=${String(BASELINE.shadowAlpha)}`);
    for (const item of results) {
      const trace = item.frames.map(frame => `${frame.dtFromDownMs.toFixed(1)}ms:${frame.poke.toFixed(3)}`).join(", ");
      console.log(`poke #${String(item.index)} (${item.posture} @ ${String(item.stageX)},${String(item.stageY)}): press=${item.pressMs.toFixed(2)} ms, release=${item.releaseMs.toFixed(2)} ms, box=${String(item.box.width)}x${String(item.box.height)} stage px (raw=${String(item.box.rawWidth)}x${String(item.box.rawHeight)}, sameFrame=${String(item.box.sameFrame)}, postSameFrame=${String(item.box.postSameFrame)}, changed=${String(item.box.changedPixels)}, controlChanged=${String(item.box.controlChangedPixels)}, brightnessRatio=${item.box.centerBrightnessRatio.toFixed(4)}, dx=[${String(item.box.minDx)},${String(item.box.maxDx)}], dy=[${String(item.box.minDy)},${String(item.box.maxDy)}])`);
      console.log(`  frames: ${trace}`);
    }
    console.log(`POKE SUMMARY (median of ${String(results.length)} pokes): press=${medianPressMs.toFixed(2)} ms (limit <= ${String(MAX_MEDIAN_PRESS_MS)} ms), release=${medianReleaseMs.toFixed(2)} ms (limit <= ${String(MAX_MEDIAN_RELEASE_MS)} ms), maxBox=${String(maxWidth)}x${String(maxHeight)} stage px (raw=${String(maxRawWidth)}x${String(maxRawHeight)}, limit <= ${String(MAX_CHANGED_BOX_PX)}x${String(MAX_CHANGED_BOX_PX)} stage px), medianCenterBrightnessRatio=${medianBrightnessRatio.toFixed(4)}, sameFramePokes=${String(sameFrameBoxes.length)}/${String(results.length)}, pageErrors=${String(pageErrors.length)}`);

    assert.equal(pageErrors.length, 0, `LOAD_LIVE_PAGE_ERRORS: ${pageErrors.join("; ")}`);
    assert(sameFrameBoxes.length === results.length, `LOAD_LIVE_FRAME_SHIFT: Only ${String(sameFrameBoxes.length)}/${String(results.length)} pokes stayed on the same bear frame.`);
    assert(minChangedPixels > 100, `LOAD_LIVE_NO_DENT: Expected visible dent pixels, got min ${String(minChangedPixels)}.`);
    assert(medianPressMs <= MAX_MEDIAN_PRESS_MS, `LOAD_LIVE_PRESS_SLOW: median press ${medianPressMs.toFixed(2)} ms > ${String(MAX_MEDIAN_PRESS_MS)} ms.`);
    assert(medianReleaseMs <= MAX_MEDIAN_RELEASE_MS, `LOAD_LIVE_RELEASE_SLOW: median release ${medianReleaseMs.toFixed(2)} ms > ${String(MAX_MEDIAN_RELEASE_MS)} ms.`);
    assert(maxWidth <= MAX_CHANGED_BOX_PX && maxHeight <= MAX_CHANGED_BOX_PX, `LOAD_LIVE_BOX_LARGE: changed-pixel box ${String(maxWidth)}x${String(maxHeight)} > ${String(MAX_CHANGED_BOX_PX)}x${String(MAX_CHANGED_BOX_PX)} stage px.`);
  } finally {
    await context.close();
  }
}

async function measureOneNavigation(
  page: Page,
  condition: string,
  runIndex: number,
  navigate: () => Promise<void>,
  throttle20Mbps: boolean,
): Promise<LoadRunResult> {
  const cdp = await page.context().newCDPSession(page);
  await cdp.send("Network.enable");
  if (throttle20Mbps) {
    await cdp.send("Network.emulateNetworkConditions", {
      offline: false,
      latency: 40,
      downloadThroughput: (20 * 1000 * 1000) / 8,
      uploadThroughput: (5 * 1000 * 1000) / 8,
    });
  }
  const cachedIds = new Set<string>();
  let requests = 0;
  let wireBytes = 0;
  let manifestRequests = 0;
  let beaconRequests = 0;
  let notFoundResponses = 0;
  const pageErrors: string[] = [];
  const onError = (error: Error): void => { pageErrors.push(error.message); };
  page.on("pageerror", onError);
  cdp.on("Network.requestWillBeSent", event => {
    requests += 1;
    if (event.request.url.includes("sprites.json")) manifestRequests += 1;
    if (event.request.url.includes("/api/client-log")) beaconRequests += 1;
  });
  cdp.on("Network.responseReceived", event => {
    if (event.response.status === 404) notFoundResponses += 1;
  });
  cdp.on("Network.requestServedFromCache", event => { cachedIds.add(event.requestId); });
  cdp.on("Network.loadingFinished", event => { wireBytes += event.encodedDataLength; });

  const instant = new Date().toISOString();
  const startedAt = performance.now();
  try {
    await navigate();
    await page.waitForFunction(() => document.querySelector("canvas")?.dataset.clip !== undefined, undefined, { timeout: 60_000 });
    const awakeMs = performance.now() - startedAt;
    await page.waitForFunction(() => {
      const canvas = document.querySelector("canvas");
      const meter = document.querySelector("progress");
      return canvas instanceof HTMLCanvasElement
        && canvas.dataset.balloons === "ready"
        && meter instanceof HTMLProgressElement
        && meter.hidden;
    }, undefined, { timeout: 90_000 });
    const wholeMs = performance.now() - startedAt;
    const posterMs = await page.evaluate(() => {
      const entries = performance.getEntriesByType("resource").filter(
        (entry): entry is PerformanceResourceTiming =>
          entry instanceof PerformanceResourceTiming && entry.name.includes("poster.webp"),
      );
      const last = entries.at(-1);
      return last === undefined ? Number.NaN : last.responseEnd;
    });
    const networkRequests = requests - cachedIds.size;
    return { condition, runIndex, instant, requests, networkRequests, wireBytes, manifestRequests, beaconRequests, notFoundResponses, posterMs, awakeMs, wholeMs, pageErrors };
  } finally {
    page.off("pageerror", onError);
    await cdp.detach();
  }
}

async function runLoadSuite(url: string, runs: number): Promise<void> {
  const coldRuns: LoadRunResult[] = [];
  const returningRuns: LoadRunResult[] = [];
  const reloadRuns: LoadRunResult[] = [];
  const cold20Runs: LoadRunResult[] = [];

  for (let index = 1; index <= runs; index += 1) {
    const profileDir = mkdtempSync(join(tmpdir(), "fairy-load-live-"));
    try {
      const coldCtx = await chromium.launchPersistentContext(profileDir, {
        headless: true,
        viewport: { width: STAGE_WIDTH, height: STAGE_HEIGHT },
        deviceScaleFactor: 1,
      });
      try {
        const page = coldCtx.pages()[0] ?? await coldCtx.newPage();
        coldRuns.push(await measureOneNavigation(page, "cold", index, async () => {
          await page.goto(url, { waitUntil: "commit", timeout: 30_000 });
        }, false));
      } finally {
        await coldCtx.close();
      }

      const retCtx = await chromium.launchPersistentContext(profileDir, {
        headless: true,
        viewport: { width: STAGE_WIDTH, height: STAGE_HEIGHT },
        deviceScaleFactor: 1,
      });
      try {
        const page = retCtx.pages()[0] ?? await retCtx.newPage();
        returningRuns.push(await measureOneNavigation(page, "returning", index, async () => {
          await page.goto(url, { waitUntil: "commit", timeout: 30_000 });
        }, false));
        reloadRuns.push(await measureOneNavigation(page, "reload", index, async () => {
          await page.reload({ waitUntil: "commit", timeout: 30_000 });
        }, false));
      } finally {
        await retCtx.close();
      }
    } finally {
      rmSync(profileDir, { recursive: true, force: true });
    }

    const slowDir = mkdtempSync(join(tmpdir(), "fairy-load-live-20m-"));
    try {
      const slowCtx = await chromium.launchPersistentContext(slowDir, {
        headless: true,
        viewport: { width: STAGE_WIDTH, height: STAGE_HEIGHT },
        deviceScaleFactor: 1,
      });
      try {
        const page = slowCtx.pages()[0] ?? await slowCtx.newPage();
        cold20Runs.push(await measureOneNavigation(page, "cold-20mbps", index, async () => {
          await page.goto(url, { waitUntil: "commit", timeout: 45_000 });
        }, true));
      } finally {
        await slowCtx.close();
      }
    } finally {
      rmSync(slowDir, { recursive: true, force: true });
    }
  }

  for (const group of [coldRuns, returningRuns, reloadRuns, cold20Runs]) {
    for (const r of group) {
      console.log(`MEASURED ${r.instant} [${r.condition} #${String(r.runIndex)}]: reqs=${String(r.requests)} (net=${String(r.networkRequests)}), manifestReqs=${String(r.manifestRequests)}, beaconReqs=${String(r.beaconRequests)}, http404=${String(r.notFoundResponses)}, wireBytes=${String(r.wireBytes)}, poster=${r.posterMs.toFixed(1)} ms, awake=${r.awakeMs.toFixed(1)} ms, whole=${r.wholeMs.toFixed(1)} ms, errors=${String(r.pageErrors.length)}`);
    }
  }

  const medColdWhole = percentile(coldRuns.map(r => r.wholeMs), 0.5);
  const medColdAwake = percentile(coldRuns.map(r => r.awakeMs), 0.5);
  const medRetWhole = percentile(returningRuns.map(r => r.wholeMs), 0.5);
  const medReloadWhole = percentile(reloadRuns.map(r => r.wholeMs), 0.5);
  const medSlowWhole = percentile(cold20Runs.map(r => r.wholeMs), 0.5);
  const medSlowAwake = percentile(cold20Runs.map(r => r.awakeMs), 0.5);
  const medSlowPoster = percentile(cold20Runs.map(r => r.posterMs), 0.5);
  const medColdReqs = percentile(coldRuns.map(r => r.requests), 0.5);
  const medColdBytes = percentile(coldRuns.map(r => r.wireBytes), 0.5);
  const allRuns = [...coldRuns, ...returningRuns, ...reloadRuns, ...cold20Runs];
  const totalManifestReqs = allRuns.reduce((sum, r) => sum + r.manifestRequests, 0);
  const totalBeaconReqs = allRuns.reduce((sum, r) => sum + r.beaconRequests, 0);
  const totalNotFound = allRuns.reduce((sum, r) => sum + r.notFoundResponses, 0);
  const totalErrors = allRuns.reduce((sum, r) => sum + r.pageErrors.length, 0);

  console.log(`LOAD SUMMARY (median of ${String(runs)} runs each):`);
  console.log(`  cold: whole=${medColdWhole.toFixed(1)} ms (<= ${String(LOAD_TARGETS.coldWholeMs)}), awake=${medColdAwake.toFixed(1)} ms (<= ${String(LOAD_TARGETS.coldAwakeMs)}), reqs=${String(medColdReqs)}, wireBytes=${String(Math.round(medColdBytes))}`);
  console.log(`  returning: whole=${medRetWhole.toFixed(1)} ms (<= ${String(LOAD_TARGETS.returningWholeMs)})`);
  console.log(`  reload: whole=${medReloadWhole.toFixed(1)} ms (<= ${String(LOAD_TARGETS.reloadWholeMs)})`);
  console.log(`  cold-20mbps: whole=${medSlowWhole.toFixed(1)} ms (<= ${String(LOAD_TARGETS.cold20WholeMs)}), awake=${medSlowAwake.toFixed(1)} ms (<= ${String(LOAD_TARGETS.cold20AwakeMs)}), poster=${medSlowPoster.toFixed(1)} ms (<= ${String(LOAD_TARGETS.cold20PosterMs)})`);
  console.log(`  manifestRequests=${String(totalManifestReqs)}, beaconRequests=${String(totalBeaconReqs)}, notFoundResponses=${String(totalNotFound)}, pageErrors=${String(totalErrors)}`);

  assert.equal(totalErrors, 0, "LOAD_LIVE_LOAD_ERRORS: One or more load runs reported page errors.");
  assert.equal(totalManifestReqs, 0, `LOAD_LIVE_MANIFEST_FETCHED: Expected 0 sprites.json fetches, saw ${String(totalManifestReqs)}.`);
  assert.equal(totalBeaconReqs, 0, `LOAD_LIVE_BEACONS_SENT: Expected 0 /api/client-log requests, saw ${String(totalBeaconReqs)}.`);
  assert.equal(totalNotFound, 0, `LOAD_LIVE_HTTP_404: Expected 0 HTTP 404 responses, saw ${String(totalNotFound)}.`);
  assert(medRetWhole <= LOAD_TARGETS.returningWholeMs, `returning median ${medRetWhole.toFixed(1)} ms > ${String(LOAD_TARGETS.returningWholeMs)} ms`);
  assert(medColdWhole <= LOAD_TARGETS.coldWholeMs, `cold median ${medColdWhole.toFixed(1)} ms > ${String(LOAD_TARGETS.coldWholeMs)} ms`);
  assert(medReloadWhole <= LOAD_TARGETS.reloadWholeMs, `reload median ${medReloadWhole.toFixed(1)} ms > ${String(LOAD_TARGETS.reloadWholeMs)} ms`);
  assert(medSlowWhole <= LOAD_TARGETS.cold20WholeMs, `cold-20mbps whole median ${medSlowWhole.toFixed(1)} ms > ${String(LOAD_TARGETS.cold20WholeMs)} ms`);
  assert(medColdAwake <= LOAD_TARGETS.coldAwakeMs, `cold awake median ${medColdAwake.toFixed(1)} ms > ${String(LOAD_TARGETS.coldAwakeMs)} ms`);
  assert(medSlowAwake <= LOAD_TARGETS.cold20AwakeMs, `cold-20mbps awake median ${medSlowAwake.toFixed(1)} ms > ${String(LOAD_TARGETS.cold20AwakeMs)} ms`);
  assert(medSlowPoster <= LOAD_TARGETS.cold20PosterMs, `cold-20mbps poster median ${medSlowPoster.toFixed(1)} ms > ${String(LOAD_TARGETS.cold20PosterMs)} ms`);
}

async function sampleRafWindow(page: Page, durationMs: number, withPokes: boolean): Promise<RafWindowResult> {
  const startedIso = new Date().toISOString();
  const samplePromise = page.evaluate(ms => new Promise<{ readonly deltas: readonly number[]; readonly observedPokeFrames: number }>(resolve => {
    const canvas = document.querySelector("canvas");
    const deltas: number[] = [];
    let observedPokeFrames = 0;
    let first: number | null = null;
    let last: number | null = null;
    const step = (now: number): void => {
      if (first === null) first = now;
      if (last !== null && now > last) deltas.push(now - last);
      last = now;
      if (canvas instanceof HTMLCanvasElement && Number(canvas.dataset.poke ?? "0") > 0) observedPokeFrames += 1;
      if (now - first >= ms) { resolve({ deltas, observedPokeFrames }); return; }
      requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  }), durationMs);

  if (withPokes) {
    const endAt = Date.now() + durationMs - 250;
    while (Date.now() < endAt) {
      const box = await page.locator("canvas").boundingBox();
      const bear = await page.locator("canvas").evaluate(canvas => ({
        x: Number(canvas.dataset.x ?? "620"),
        posture: canvas.dataset.posture ?? "standing",
      }));
      if (box !== null && Number.isFinite(bear.x)) {
        const yStage = bear.posture === "sitting" ? 580 : 530;
        await page.touchscreen.tap(
          box.x + (bear.x * box.width) / STAGE_WIDTH,
          box.y + (yStage * box.height) / STAGE_HEIGHT,
        );
      }
      await page.waitForTimeout(450);
    }
  }

  const sampled = await samplePromise;
  const endedIso = new Date().toISOString();
  const medianDtMs = percentile(sampled.deltas, 0.5);
  const p95DtMs = percentile(sampled.deltas, 0.95);
  return {
    startedIso,
    endedIso,
    frames: sampled.deltas.length,
    medianDtMs,
    p95DtMs,
    medianFps: 1000 / medianDtMs,
    observedPokeFrames: sampled.observedPokeFrames,
  };
}

async function runEmulatedS23RafSuite(browser: Browser, url: string, seconds: number): Promise<void> {
  const pageErrors: string[] = [];
  const context = await browser.newContext({
    viewport: S23_VIEWPORT,
    deviceScaleFactor: S23_DPR,
    hasTouch: true,
    isMobile: true,
  });
  try {
    const page = await context.newPage();
    page.on("pageerror", error => { pageErrors.push(error.message); });
    const cdp = await context.newCDPSession(page);
    await cdp.send("Emulation.setCPUThrottlingRate", { rate: S23_CPU_THROTTLE });
    await page.goto(url, { waitUntil: "domcontentloaded", timeout: 30_000 });
    await page.waitForFunction(() => document.querySelector("canvas")?.dataset.clip !== undefined, undefined, { timeout: 60_000 });
    const decoding = await sampleRafWindow(page, DECODING_RAF_SECONDS * 1000, false);
    await page.waitForFunction(() => {
      const canvas = document.querySelector("canvas");
      const meter = document.querySelector("progress");
      return canvas instanceof HTMLCanvasElement
        && canvas.dataset.balloons === "ready"
        && meter instanceof HTMLProgressElement
        && meter.hidden;
    }, undefined, { timeout: 60_000 });

    const idle = await sampleRafWindow(page, seconds * 1000, false);
    const poking = await sampleRafWindow(page, seconds * 1000, true);

    console.log(`EMULATED S23 ULTRA rAF RECEIPT (Chromium CDP, ${String(S23_VIEWPORT.width)}x${String(S23_VIEWPORT.height)} CSS px, DPR ${String(S23_DPR)}, touch, Emulation.setCPUThrottlingRate=${String(S23_CPU_THROTTLE)}, url=${url})`);
    console.log(`MEASURED ${decoding.startedIso}..${decoding.endedIso} [emulated-s23-decoding ${String(DECODING_RAF_SECONDS)}s]: frames=${String(decoding.frames)}, medianDt=${decoding.medianDtMs.toFixed(2)} ms, p95Dt=${decoding.p95DtMs.toFixed(2)} ms, medianFps=${decoding.medianFps.toFixed(2)} (limit >= ${String(MIN_RAF_MEDIAN_FPS)})`);
    console.log(`MEASURED ${idle.startedIso}..${idle.endedIso} [emulated-s23-idle ${String(seconds)}s]: frames=${String(idle.frames)}, medianDt=${idle.medianDtMs.toFixed(2)} ms, p95Dt=${idle.p95DtMs.toFixed(2)} ms, medianFps=${idle.medianFps.toFixed(2)} (limit >= ${String(MIN_RAF_MEDIAN_FPS)})`);
    console.log(`MEASURED ${poking.startedIso}..${poking.endedIso} [emulated-s23-poking ${String(seconds)}s]: frames=${String(poking.frames)}, medianDt=${poking.medianDtMs.toFixed(2)} ms, p95Dt=${poking.p95DtMs.toFixed(2)} ms, medianFps=${poking.medianFps.toFixed(2)} (limit >= ${String(MIN_RAF_MEDIAN_FPS)}), observedPokeFrames=${String(poking.observedPokeFrames)}, pageErrors=${String(pageErrors.length)}`);

    assert.equal(pageErrors.length, 0, `LOAD_LIVE_RAF_PAGE_ERRORS: ${pageErrors.join("; ")}`);
    assert(decoding.medianFps >= MIN_RAF_MEDIAN_FPS, `LOAD_LIVE_RAF_DECODING_LOW: emulated S23 decoding median ${decoding.medianFps.toFixed(2)} fps < ${String(MIN_RAF_MEDIAN_FPS)} fps.`);
    assert(idle.medianFps >= MIN_RAF_MEDIAN_FPS, `LOAD_LIVE_RAF_IDLE_LOW: emulated S23 idle median ${idle.medianFps.toFixed(2)} fps < ${String(MIN_RAF_MEDIAN_FPS)} fps.`);
    assert(poking.medianFps >= MIN_RAF_MEDIAN_FPS, `LOAD_LIVE_RAF_POKING_LOW: emulated S23 poking median ${poking.medianFps.toFixed(2)} fps < ${String(MIN_RAF_MEDIAN_FPS)} fps.`);
    assert(poking.observedPokeFrames > 0, "LOAD_LIVE_RAF_NO_POKES: No active poke frames were observed during repeated-poke rAF window.");
  } finally {
    await context.close();
  }
}

async function run(): Promise<void> {
  const options = parseArgs(process.argv.slice(2));
  if (options.mode === "all" || options.mode === "load") {
    await runLoadSuite(options.url, options.runs);
  }
  if (options.mode === "all" || options.mode === "poke" || options.mode === "raf") {
    const browser = await chromium.launch();
    try {
      if (options.mode === "all" || options.mode === "poke") {
        await runPokeSuite(browser, options.url, options.pokes);
      }
      if (options.mode === "all" || options.mode === "raf") {
        await runEmulatedS23RafSuite(browser, options.url, options.rafSeconds);
      }
    } finally {
      await browser.close();
    }
  }
  console.log("LOAD-LIVE: PASS");
}

await run();
