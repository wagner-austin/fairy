/** Frame cadence for the bear's stop-motion loop: walks step at twice the base rate while all other clips stay at base fps. */
import { expect, it } from "vitest";

import { frameStepMs } from "../src/bear/entry.js";
import { Clip } from "../src/bear/manifest.js";

it("doubles the playback cadence for walkR and walkL while keeping every other clip at manifest fps", () => {
  expect(frameStepMs(12, Clip.WalkRight)).toBeCloseTo(1000 / 24, 10);
  expect(frameStepMs(12, Clip.WalkLeft)).toBeCloseTo(1000 / 24, 10);
  for (const clip of [Clip.Idle, Clip.Look, Clip.Wave, Clip.TurnRight, Clip.TurnLeft, Clip.SitDown, Clip.StandUp, Clip.SitIdle]) {
    expect(frameStepMs(12, clip), clip).toBeCloseTo(1000 / 12, 10);
  }
});
