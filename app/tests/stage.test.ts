/** The stage's fit, against figures worked by hand and a property over generated screens. */

import { describe, expect, it } from "vitest";

import { STAGE_HEIGHT, STAGE_WIDTH, ViewportError, fitStage } from "../src/stage.js";

describe("the stage", () => {
  it("is the touchscreen's 1600 x 720", () => {
    expect([STAGE_WIDTH, STAGE_HEIGHT]).toEqual([1600, 720]);
  });

  it("fills the touchscreen itself with nothing scaled or moved", () => {
    expect(fitStage(1600, 720)).toEqual({ scale: 1, offsetX: 0, offsetY: 0, width: 1600, height: 720 });
  });

  it("fits the S23 Ultra's landscape viewport 824 wide, with bars above and below", () => {
    // 824 / 1600 = 0.515 < 384 / 720 = 0.5333, so the width decides:
    // 720 * 0.515 = 370.8 tall, (384 - 370.8) / 2 = 6.6 above.
    const fit = fitStage(824, 384);
    expect(fit.scale).toBeCloseTo(0.515, 12);
    expect(fit.width).toBeCloseTo(824, 9);
    expect(fit.height).toBeCloseTo(370.8, 9);
    expect(fit.offsetX).toBeCloseTo(0, 9);
    expect(fit.offsetY).toBeCloseTo(6.6, 9);
  });

  it("fits a screen wider than 20:9 by its height, with bars at the sides", () => {
    // 1920 x 720: 720 / 720 = 1 < 1920 / 1600 = 1.2, so (1920 - 1600) / 2 = 160.
    expect(fitStage(1920, 720)).toEqual({ scale: 1, offsetX: 160, offsetY: 0, width: 1600, height: 720 });
  });

  it("keeps 20:9 and stays inside every screen, centred", () => {
    let seed = 7;
    const draw = (): number => {
      seed = (seed * 48271) % 2147483647;
      return 1 + (seed % 4000);
    };
    for (let case_ = 0; case_ < 500; case_ += 1) {
      const [width, height] = [draw(), draw()];
      const fit = fitStage(width, height);
      expect(fit.width / fit.height).toBeCloseTo(STAGE_WIDTH / STAGE_HEIGHT, 9);
      expect(fit.width).toBeLessThanOrEqual(width + 1e-9);
      expect(fit.height).toBeLessThanOrEqual(height + 1e-9);
      expect(Math.min(width - fit.width, height - fit.height)).toBeCloseTo(0, 9);
      expect(fit.offsetX * 2 + fit.width).toBeCloseTo(width, 9);
      expect(fit.offsetY * 2 + fit.height).toBeCloseTo(height, 9);
    }
  });

  it.each([
    [0, 720],
    [1600, 0],
    [-1, 720],
    [Number.NaN, 720],
    [1600, Number.NaN],
  ])("refuses a %s x %s viewport by name", (width, height) => {
    expect(() => fitStage(width, height)).toThrow(ViewportError);
    try {
      fitStage(width, height);
    } catch (error: unknown) {
      expect(error).toBeInstanceOf(ViewportError);
      expect(error instanceof ViewportError && [error.code, error.width, error.height]).toEqual([
        "FAIRY_VIEWPORT_EMPTY",
        width,
        height,
      ]);
    }
  });
});
