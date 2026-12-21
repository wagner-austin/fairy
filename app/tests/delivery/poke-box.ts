/**
 * Connected-component poke dent measurement and acceptance boundary.
 *
 * Single owner shared by `tests/delivery/load-live.ts` (live CLI) and
 * `tests/poke-box.test.ts` (normal-suite verification). Never clips changed
 * pixels to the expected dent radius and never selects a single arbitrary
 * island: only disconnected transient front snowflakes outside the immediate
 * poke center matching `src/winter/snow.ts` size and brightening-only color
 * bounds are excluded.
 */
import assert from "node:assert/strict";

export const MAX_MEDIAN_PRESS_MS = 40;
export const MAX_MEDIAN_RELEASE_MS = 120;
export const MAX_CHANGED_BOX_PX = 76;
export const CROP_HALF_PX = 100;
export const CROP_SIZE_PX = CROP_HALF_PX * 2;
export const FLAKE_CENTER_EXCLUSION_PX = 8;
export const MAX_FLAKE_SPAN_PX = 12;
export const MAX_FLAKE_AREA_PX = 110;

export interface FrameSample {
  readonly dtFromDownMs: number;
  readonly poke: number;
  readonly clip: string;
  readonly picture: string;
  readonly x: number;
}

export interface PixelBox {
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
  readonly componentCount: number;
  readonly filteredFlakeComponents: number;
  readonly filteredFlakePixels: number;
}

export interface PokeResult {
  readonly index: number;
  readonly stageX: number;
  readonly stageY: number;
  readonly posture: string;
  readonly pressMs: number;
  readonly releaseMs: number;
  readonly frames: readonly FrameSample[];
  readonly box: PixelBox;
}

export interface PokeSummary {
  readonly medianPressMs: number;
  readonly medianReleaseMs: number;
  readonly sameFrameCount: number;
  readonly maxWidth: number;
  readonly maxHeight: number;
  readonly maxRawWidth: number;
  readonly maxRawHeight: number;
  readonly minChangedPixels: number;
  readonly medianBrightnessRatio: number;
}

/** Exact percentile helper with even-length median averaging. */
export function percentile(values: readonly number[], fraction: number): number {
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

/**
 * Measure the changed-pixel bounding box of a poke without cropping to the expected radius.
 *
 * Connected 8-neighborhood components of the poke-changed mask are measured across the full
 * 200x200 crop. Only disconnected islands outside the immediate poke center (`> 8 px`) that
 * match the `snow.ts` front-flake size (`<= 12x12 px`, `<= 110 px` area, from max radius
 * `4.1 px`) and brightening-only color delta (`minChannelDelta >= -2`, `lumaDeltaSum > 0`)
 * are excluded; all other components remain in the reported union bounding box.
 */
export function measurePixelBox(
  pre: readonly number[],
  control: readonly number[],
  pressed: readonly number[],
  post: readonly number[],
  sameFrame: boolean,
  postSameFrame: boolean,
): PixelBox {
  const totalPixels = CROP_SIZE_PX * CROP_SIZE_PX;
  const mask = new Uint8Array(totalPixels);
  let controlChanged = 0;
  let preSum = 0;
  let pressedSum = 0;
  let rawMinX = CROP_SIZE_PX, rawMaxX = -1, rawMinY = CROP_SIZE_PX, rawMaxY = -1;

  for (let y = 0; y < CROP_SIZE_PX; y += 1) {
    for (let x = 0; x < CROP_SIZE_PX; x += 1) {
      const pixelIndex = y * CROP_SIZE_PX + x;
      const offset = pixelIndex * 4;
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
        rawMinX = Math.min(rawMinX, x);
        rawMaxX = Math.max(rawMaxX, x);
        rawMinY = Math.min(rawMinY, y);
        rawMaxY = Math.max(rawMaxY, y);
        let isPoke = true;
        if (postSameFrame) {
          const qr = post[offset] ?? 0, qg = post[offset + 1] ?? 0, qb = post[offset + 2] ?? 0;
          const revertDiff = Math.max(Math.abs(pr - qr), Math.abs(pg - qg), Math.abs(pb - qb));
          const releaseDiff = Math.max(Math.abs(xr - qr), Math.abs(xg - qg), Math.abs(xb - qb));
          isPoke = revertDiff <= 4 && releaseDiff > 2;
        }
        if (isPoke) mask[pixelIndex] = 1;
      }
    }
  }

  const visited = new Uint8Array(totalPixels);
  const queue = new Int32Array(totalPixels);
  let changed = 0;
  let componentCount = 0;
  let filteredFlakeComponents = 0;
  let filteredFlakePixels = 0;
  let minX = CROP_SIZE_PX, maxX = -1, minY = CROP_SIZE_PX, maxY = -1;

  for (let start = 0; start < totalPixels; start += 1) {
    if (mask[start] !== 1 || visited[start] === 1) continue;
    componentCount += 1;
    visited[start] = 1;
    let head = 0;
    let tail = 1;
    queue[0] = start;
    let cMinX = CROP_SIZE_PX, cMaxX = -1, cMinY = CROP_SIZE_PX, cMaxY = -1;
    let minDistToCenter = Infinity;
    let minChannelDelta = Infinity;
    let lumaDeltaSum = 0;

    while (head < tail) {
      const current = queue[head] ?? 0;
      head += 1;
      const px = current % CROP_SIZE_PX;
      const py = (current - px) / CROP_SIZE_PX;
      cMinX = Math.min(cMinX, px);
      cMaxX = Math.max(cMaxX, px);
      cMinY = Math.min(cMinY, py);
      cMaxY = Math.max(cMaxY, py);
      minDistToCenter = Math.min(minDistToCenter, Math.hypot(px - CROP_HALF_PX, py - CROP_HALF_PX));
      const offset = current * 4;
      const dr = (pressed[offset] ?? 0) - (pre[offset] ?? 0);
      const dg = (pressed[offset + 1] ?? 0) - (pre[offset + 1] ?? 0);
      const db = (pressed[offset + 2] ?? 0) - (pre[offset + 2] ?? 0);
      minChannelDelta = Math.min(minChannelDelta, dr, dg, db);
      lumaDeltaSum += dr + dg + db;
      for (let ny = Math.max(0, py - 1); ny <= Math.min(CROP_SIZE_PX - 1, py + 1); ny += 1) {
        for (let nx = Math.max(0, px - 1); nx <= Math.min(CROP_SIZE_PX - 1, px + 1); nx += 1) {
          const next = ny * CROP_SIZE_PX + nx;
          if (mask[next] === 1 && visited[next] === 0) {
            visited[next] = 1;
            queue[tail] = next;
            tail += 1;
          }
        }
      }
    }

    const isTransientFlake = minDistToCenter > FLAKE_CENTER_EXCLUSION_PX
      && cMaxX - cMinX + 1 <= MAX_FLAKE_SPAN_PX
      && cMaxY - cMinY + 1 <= MAX_FLAKE_SPAN_PX
      && tail <= MAX_FLAKE_AREA_PX
      && minChannelDelta >= -2
      && lumaDeltaSum > 0;
    if (isTransientFlake) {
      filteredFlakeComponents += 1;
      filteredFlakePixels += tail;
    } else {
      changed += tail;
      minX = Math.min(minX, cMinX);
      maxX = Math.max(maxX, cMaxX);
      minY = Math.min(minY, cMinY);
      maxY = Math.max(maxY, cMaxY);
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
    componentCount,
    filteredFlakeComponents,
    filteredFlakePixels,
  };
}

/** Summarize poke timing and bounding-box metrics across a captured series. */
export function summarizePokeResults(results: readonly PokeResult[]): PokeSummary {
  const medianPressMs = percentile(results.map(item => item.pressMs), 0.5);
  const medianReleaseMs = percentile(results.map(item => item.releaseMs), 0.5);
  const sameFrameBoxes = results.map(item => item.box).filter(box => box.sameFrame);
  return {
    medianPressMs,
    medianReleaseMs,
    sameFrameCount: sameFrameBoxes.length,
    maxWidth: sameFrameBoxes.reduce((max, box) => Math.max(max, box.width), 0),
    maxHeight: sameFrameBoxes.reduce((max, box) => Math.max(max, box.height), 0),
    maxRawWidth: sameFrameBoxes.reduce((max, box) => Math.max(max, box.rawWidth), 0),
    maxRawHeight: sameFrameBoxes.reduce((max, box) => Math.max(max, box.rawHeight), 0),
    minChangedPixels: sameFrameBoxes.length > 0
      ? sameFrameBoxes.reduce((min, box) => Math.min(min, box.changedPixels), Infinity)
      : 0,
    medianBrightnessRatio: sameFrameBoxes.length > 0
      ? percentile(sameFrameBoxes.map(box => box.centerBrightnessRatio), 0.5)
      : Number.NaN,
  };
}

/** Canonical poke acceptance boundary shared by the live CLI and unit tests. */
export function assertPokeSuite(results: readonly PokeResult[], pageErrors: readonly string[]): PokeSummary {
  const summary = summarizePokeResults(results);
  assert.equal(pageErrors.length, 0, `LOAD_LIVE_PAGE_ERRORS: ${pageErrors.join("; ")}`);
  assert(summary.sameFrameCount === results.length, `LOAD_LIVE_FRAME_SHIFT: Only ${String(summary.sameFrameCount)}/${String(results.length)} pokes stayed on the same bear frame.`);
  assert(summary.minChangedPixels > 100, `LOAD_LIVE_NO_DENT: Expected visible dent pixels, got min ${String(summary.minChangedPixels)}.`);
  assert(summary.medianPressMs <= MAX_MEDIAN_PRESS_MS, `LOAD_LIVE_PRESS_SLOW: median press ${summary.medianPressMs.toFixed(2)} ms > ${String(MAX_MEDIAN_PRESS_MS)} ms.`);
  assert(summary.medianReleaseMs <= MAX_MEDIAN_RELEASE_MS, `LOAD_LIVE_RELEASE_SLOW: median release ${summary.medianReleaseMs.toFixed(2)} ms > ${String(MAX_MEDIAN_RELEASE_MS)} ms.`);
  assert(summary.maxWidth <= MAX_CHANGED_BOX_PX && summary.maxHeight <= MAX_CHANGED_BOX_PX, `LOAD_LIVE_BOX_LARGE: changed-pixel box ${String(summary.maxWidth)}x${String(summary.maxHeight)} > ${String(MAX_CHANGED_BOX_PX)}x${String(MAX_CHANGED_BOX_PX)} stage px.`);
  return summary;
}
