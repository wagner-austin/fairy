/** Frame cadence for the bear's stop-motion loop: walks step at 1.4x, turns at 0.8x, calm idles breathe slowly at 0.25x, and all other clips stay at base fps. */
import { expect, it } from "vitest";

import { frameStepMs } from "../src/bear/entry.js";
import { Clip } from "../src/bear/manifest.js";

it("paces walk clips at 1.4x, turn clips at 0.8x, calm resting idles at 0.25x, and every other clip at manifest fps", () => {
  expect(frameStepMs(12, Clip.WalkRight)).toBeCloseTo(1000 / (12 * 1.4), 10);
  expect(frameStepMs(12, Clip.WalkLeft)).toBeCloseTo(1000 / (12 * 1.4), 10);
  expect(frameStepMs(12, Clip.TurnRight)).toBeCloseTo(1000 / (12 * 0.8), 10);
  expect(frameStepMs(12, Clip.TurnLeft)).toBeCloseTo(1000 / (12 * 0.8), 10);
  expect(frameStepMs(12, Clip.Idle)).toBeCloseTo(1000 / (12 * 0.25), 10);
  expect(frameStepMs(12, Clip.SitIdle)).toBeCloseTo(1000 / (12 * 0.25), 10);
  for (const clip of [Clip.Look, Clip.Wave, Clip.SitDown, Clip.StandUp, Clip.SitLookLeft, Clip.SitLookRight, Clip.SitFeet, Clip.SitPat, Clip.SitWave]) {
    expect(frameStepMs(12, clip), clip).toBeCloseTo(1000 / 12, 10);
  }
});
