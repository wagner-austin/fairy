/** Frame cadence for the bear's stop-motion loop: walks and curved walking turns step at 1.4x, calm idles breathe slowly at 0.25x, and all other clips stay at base fps. */
import { expect, it } from "vitest";

import { frameStepMs } from "../src/bear/entry.js";
import { Clip } from "../src/bear/manifest.js";

it("paces walk and curved walking-turn clips at 1.4x, calm resting idles at 0.25x, and every other clip at manifest fps", () => {
  for (const clip of [Clip.WalkRight, Clip.WalkLeft, Clip.TurnRight, Clip.TurnLeft, Clip.StopRight, Clip.StopLeft]) {
    expect(frameStepMs(12, clip), clip).toBeCloseTo(1000 / (12 * 1.4), 10);
  }
  expect(frameStepMs(12, Clip.Idle)).toBeCloseTo(1000 / (12 * 0.25), 10);
  expect(frameStepMs(12, Clip.SitIdle)).toBeCloseTo(1000 / (12 * 0.25), 10);
  for (const clip of [Clip.Look, Clip.Wave, Clip.SitDown, Clip.StandUp, Clip.SitLookLeft, Clip.SitLookRight, Clip.SitFeet, Clip.SitPat, Clip.SitWave]) {
    expect(frameStepMs(12, clip), clip).toBeCloseTo(1000 / 12, 10);
  }
});
