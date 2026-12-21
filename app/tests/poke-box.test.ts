import { expect, it } from "vitest";
import {
  CROP_HALF_PX,
  CROP_SIZE_PX,
  assertPokeSuite,
  measurePixelBox,
} from "./delivery/poke-box.ts";
import type { PixelBox, PokeResult } from "./delivery/poke-box.ts";

function blankCrop(r = 140, g = 105, b = 78): number[] {
  const data = new Array<number>(CROP_SIZE_PX * CROP_SIZE_PX * 4);
  for (let i = 0; i < CROP_SIZE_PX * CROP_SIZE_PX; i += 1) {
    const offset = i * 4;
    data[offset] = r;
    data[offset + 1] = g;
    data[offset + 2] = b;
    data[offset + 3] = 255;
  }
  return data;
}

function paintDisc(
  crop: number[],
  cx: number,
  cy: number,
  radius: number,
  color: readonly [number, number, number],
): void {
  const r2 = radius * radius;
  for (let y = Math.max(0, Math.floor(cy - radius)); y <= Math.min(CROP_SIZE_PX - 1, Math.ceil(cy + radius)); y += 1) {
    for (let x = Math.max(0, Math.floor(cx - radius)); x <= Math.min(CROP_SIZE_PX - 1, Math.ceil(cx + radius)); x += 1) {
      const dx = x - cx;
      const dy = y - cy;
      if (dx * dx + dy * dy <= r2) {
        const offset = (y * CROP_SIZE_PX + x) * 4;
        crop[offset] = color[0];
        crop[offset + 1] = color[1];
        crop[offset + 2] = color[2];
      }
    }
  }
}

function paintBox(
  crop: number[],
  left: number,
  top: number,
  width: number,
  height: number,
  color: readonly [number, number, number],
): void {
  for (let y = top; y < top + height; y += 1) {
    for (let x = left; x < left + width; x += 1) {
      const offset = (y * CROP_SIZE_PX + x) * 4;
      crop[offset] = color[0];
      crop[offset + 1] = color[1];
      crop[offset + 2] = color[2];
    }
  }
}

function pokeResult(box: PixelBox): PokeResult {
  return {
    index: 1,
    stageX: 620,
    stageY: 530,
    posture: "standing",
    pressMs: 26,
    releaseMs: 85,
    frames: [],
    box,
  };
}

it("measures clean 72px dent and snow-contaminated 72px dent identically through the live poke acceptance boundary", () => {
  const pre = blankCrop();
  const control = [...pre];
  const post = [...pre];

  // Clean 72px dent (diameter 72: pixels [64..135] around center 100 -> width=72, height=72).
  const cleanPressed = [...pre];
  paintDisc(cleanPressed, CROP_HALF_PX - 0.5, CROP_HALF_PX - 0.5, 35.8, [120, 88, 64]);
  const cleanBox = measurePixelBox(pre, control, cleanPressed, post, true, true);
  expect(cleanBox.width).toBe(72);
  expect(cleanBox.height).toBe(72);
  expect(cleanBox.filteredFlakeComponents).toBe(0);
  expect(cleanBox.filteredFlakePixels).toBe(0);
  expect(cleanBox.changedPixels).toBeGreaterThan(3500);

  // Add two transient front snowflakes (max snow.ts radius 4.1 px, bright white) entering during pressed only.
  const snowPressed = [...cleanPressed];
  paintDisc(snowPressed, 168, 182, 4.1, [238, 240, 245]);
  paintDisc(snowPressed, 24, 18, 3.25, [235, 238, 244]);
  const snowBox = measurePixelBox(pre, control, snowPressed, post, true, true);

  // Raw box sees the full snow-contaminated span (>140px), while filtered dent matches clean control pixel-for-pixel.
  expect(snowBox.rawWidth).toBeGreaterThan(140);
  expect(snowBox.rawHeight).toBeGreaterThan(160);
  expect(snowBox.filteredFlakeComponents).toBe(2);
  expect(snowBox.filteredFlakePixels).toBeGreaterThan(60);
  expect(snowBox.width).toBe(cleanBox.width);
  expect(snowBox.height).toBe(cleanBox.height);
  expect(snowBox.changedPixels).toBe(cleanBox.changedPixels);
  expect(snowBox.minDx).toBe(cleanBox.minDx);
  expect(snowBox.maxDx).toBe(cleanBox.maxDx);
  expect(snowBox.minDy).toBe(cleanBox.minDy);
  expect(snowBox.maxDy).toBe(cleanBox.maxDy);

  const summary = assertPokeSuite([pokeResult(cleanBox), pokeResult(snowBox)], []);
  expect(summary.maxWidth).toBe(72);
  expect(summary.maxHeight).toBe(72);
});

it("fails oversized 96px dents, disconnected deformations, and empty or snow-only frames at the acceptance boundary", () => {
  const pre = blankCrop();
  const control = [...pre];
  const post = [...pre];

  // 1) Continuous oversized 96px dent (never clipped to expected radius) fails LOAD_LIVE_BOX_LARGE.
  const oversizedPressed = [...pre];
  paintDisc(oversizedPressed, CROP_HALF_PX - 0.5, CROP_HALF_PX - 0.5, 47.8, [120, 88, 64]);
  const oversizedBox = measurePixelBox(pre, control, oversizedPressed, post, true, true);
  expect(oversizedBox.width).toBe(96);
  expect(oversizedBox.height).toBe(96);
  expect(() => assertPokeSuite([pokeResult(oversizedBox)], [])).toThrow("LOAD_LIVE_BOX_LARGE");

  // 2) Disconnected oversized brightening artifact (>12px span) is NOT masked by island selection.
  const disconnectedWide = [...pre];
  paintDisc(disconnectedWide, CROP_HALF_PX - 0.5, CROP_HALF_PX - 0.5, 35.8, [120, 88, 64]);
  paintBox(disconnectedWide, 158, 92, 16, 10, [220, 225, 232]);
  const wideBox = measurePixelBox(pre, control, disconnectedWide, post, true, true);
  expect(wideBox.width).toBeGreaterThan(100);
  expect(() => assertPokeSuite([pokeResult(wideBox)], [])).toThrow("LOAD_LIVE_BOX_LARGE");

  // 3) Disconnected small darkening deformation (even snowflake-sized) is NOT excluded as snow.
  const disconnectedDark = [...pre];
  paintDisc(disconnectedDark, CROP_HALF_PX - 0.5, CROP_HALF_PX - 0.5, 35.8, [120, 88, 64]);
  paintDisc(disconnectedDark, 168, 100, 3.5, [105, 76, 54]);
  const darkBox = measurePixelBox(pre, control, disconnectedDark, post, true, true);
  expect(darkBox.filteredFlakeComponents).toBe(0);
  expect(darkBox.width).toBeGreaterThan(100);
  expect(() => assertPokeSuite([pokeResult(darkBox)], [])).toThrow("LOAD_LIVE_BOX_LARGE");

  // 4) Empty frame fails LOAD_LIVE_NO_DENT.
  const emptyBox = measurePixelBox(pre, control, [...pre], post, true, true);
  expect(emptyBox.changedPixels).toBe(0);
  expect(() => assertPokeSuite([pokeResult(emptyBox)], [])).toThrow("LOAD_LIVE_NO_DENT");

  // 5) Snow-only frame with no actual dent also fails LOAD_LIVE_NO_DENT.
  const snowOnly = [...pre];
  paintDisc(snowOnly, 168, 182, 4.0, [242, 246, 252]);
  const snowOnlyBox = measurePixelBox(pre, control, snowOnly, post, true, true);
  expect(snowOnlyBox.filteredFlakeComponents).toBe(1);
  expect(snowOnlyBox.changedPixels).toBe(0);
  expect(() => assertPokeSuite([pokeResult(snowOnlyBox)], [])).toThrow("LOAD_LIVE_NO_DENT");
});
