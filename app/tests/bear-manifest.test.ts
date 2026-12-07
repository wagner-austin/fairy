/** The studio's manifest: the shipped file decodes to the studio's numbers, and anything else is refused by name. */
import { readFileSync } from "node:fs";

import { expect, it } from "vitest";

import { Clip, decodeManifest, walkAdvance } from "../src/bear/manifest.js";

/** A manifest as the studio writes it, built fresh so a case can break one thing. */
function written(): Record<string, unknown> {
  return {
    fps: 12,
    frame_heights_per_bear: 1.14,
    frame_aspect: 1.25,
    ground_in_frame: 0.94,
    walk_advance: [0.06, 0.04, 0.01, 0.01],
    turn_advance: [0.02],
    stop_advance: [0.01],
    clips: { idle: 3, look: 2, wave: 5, turnR: 1, turnL: 1, stopR: 1, stopL: 1, walkR: 4, walkL: 4, sitDown: 2, standUp: 2, sitIdle: 3, sitLookL: 2, sitLookR: 2, sitFeet: 2, sitPat: 3, sitWave: 3 },
  };
}

function withClips(change: Record<string, unknown>): Record<string, unknown> {
  return { ...written(), clips: { idle: 3, look: 2, wave: 5, turnR: 1, turnL: 1, stopR: 1, stopL: 1, walkR: 4, walkL: 4, sitDown: 2, standUp: 2, sitIdle: 3, sitLookL: 2, sitLookR: 2, sitFeet: 2, sitPat: 3, sitWave: 3, ...change } };
}

it("decodes the shipped manifest to the studio's own numbers", () => {
  const shipped: unknown = JSON.parse(readFileSync("static/bear/sprites.json", "utf8"));
  const manifest = decodeManifest(shipped);
  // bear_poses.py's SCENE_CLIPS, and its 12 pictures a second.
  expect(manifest.fps).toBe(12);
  expect(manifest.frames).toEqual({ idle: 16, look: 20, wave: 24, turnR: 12, turnL: 12, stopR: 12, stopL: 12, walkR: 12, walkL: 12, sitDown: 10, standUp: 12, sitIdle: 12, sitLookL: 16, sitLookR: 16, sitFeet: 16, sitPat: 20, sitWave: 20 });
  // The studio's camera: a 36 mm tall film gate behind an 85 mm lens, 1.24 m from a 0.46 m bear.
  expect(manifest.frameHeightsPerBear).toBeCloseTo(1.24 * 36 / 85 / 0.46, 12);
  expect(manifest.frameAspect).toBe(1.25);
  // Worked by hand from that camera, 0.276 m up and aimed at a point 0.2323 m up:
  // the ground under him lies 0.4389 of a picture below its middle.
  expect(manifest.groundInFrame).toBeCloseTo(0.9389, 4);
  // A 12 degree swing of a leg hinged 0.33 of his height up carries him 2 * 0.33 * sin(12 deg) each half cycle.
  const half = manifest.walkAdvance.slice(0, 6).reduce((sum, step) => sum + step, 0);
  expect(half).toBeCloseTo(2 * 0.33 * Math.sin(12 * Math.PI / 180), 3);
  expect(manifest.walkAdvance.slice(6)).toEqual(manifest.walkAdvance.slice(0, 6));
  expect(manifest.turnAdvance).toHaveLength(12);
  expect(manifest.stopAdvance).toHaveLength(12);
  expect(manifest.turnAdvance.reduce((sum, step) => sum + step, 0)).toBeGreaterThan(0.1);
  expect(manifest.stopAdvance.reduce((sum, step) => sum + step, 0)).toBeGreaterThan(0.05);
});

it("carries every written value across unchanged", () => {
  expect(decodeManifest(written())).toEqual({
    fps: 12,
    frameHeightsPerBear: 1.14,
    frameAspect: 1.25,
    groundInFrame: 0.94,
    walkAdvance: [0.06, 0.04, 0.01, 0.01],
    turnAdvance: [0.02],
    stopAdvance: [0.01],
    frames: { idle: 3, look: 2, wave: 5, turnR: 1, turnL: 1, stopR: 1, stopL: 1, walkR: 4, walkL: 4, sitDown: 2, standUp: 2, sitIdle: 3, sitLookL: 2, sitLookR: 2, sitFeet: 2, sitPat: 3, sitWave: 3 },
  });
});

it("refuses what is not a manifest object", () => {
  for (const value of [null, undefined, 7, "manifest", [], [written()]]) expect(() => decodeManifest(value)).toThrow("FAIRY_BEAR_MANIFEST: The manifest must be an object.");
  for (const clips of [null, 7, [3]]) expect(() => decodeManifest({ ...written(), clips })).toThrow("FAIRY_BEAR_MANIFEST: clips must be an object.");
  expect(() => decodeManifest({ ...written(), clips: undefined })).toThrow("FAIRY_BEAR_MANIFEST: clips must be an object.");
});

it("refuses a missing key, a key it does not know and a value of the wrong kind, each by name", () => {
  for (const key of ["fps", "frame_heights_per_bear", "frame_aspect", "ground_in_frame"]) {
    for (const value of [undefined, "12", null, Number.NaN, Number.POSITIVE_INFINITY, -1, 0]) {
      expect(() => decodeManifest({ ...written(), [key]: value }), `${key} = ${String(value)}`).toThrow(`FAIRY_BEAR_MANIFEST: ${key} must be a number`);
    }
  }
  for (const clip of Object.values(Clip)) {
    for (const value of [undefined, "2", 0, -2, 241]) expect(() => decodeManifest(withClips({ [clip]: value })), `${clip} = ${String(value)}`).toThrow(`FAIRY_BEAR_MANIFEST: ${clip} must be a number`);
    expect(() => decodeManifest(withClips({ [clip]: 2.5 }))).toThrow(`FAIRY_BEAR_MANIFEST: ${clip} must be a whole number.`);
  }
  expect(() => decodeManifest({ ...written(), fps: 12.5 })).toThrow("FAIRY_BEAR_MANIFEST: fps must be a whole number.");
  expect(() => decodeManifest({ ...written(), shadow: true })).toThrow("FAIRY_BEAR_MANIFEST: The manifest has the unknown key shadow.");
  expect(() => decodeManifest(withClips({ sit: 4 }))).toThrow("FAIRY_BEAR_MANIFEST: clips has the unknown key sit.");
});

it("holds each number inside the range a picture can have", () => {
  // At most: 4 bear heights of picture, 4 wide for 1 tall, the ground at the picture's foot.
  for (const [key, most] of [["frame_heights_per_bear", 4], ["frame_aspect", 4], ["ground_in_frame", 1]]) {
    if (typeof key !== "string" || typeof most !== "number") throw new Error("Malformed range case");
    expect(() => decodeManifest({ ...written(), [key]: most })).not.toThrow();
    expect(() => decodeManifest({ ...written(), [key]: most + 0.001 })).toThrow(`FAIRY_BEAR_MANIFEST: ${key} must be a number`);
  }
  // At least: a picture taller than the bear in it, not a sliver, the ground in its lower half.
  for (const [key, above] of [["frame_heights_per_bear", 1], ["frame_aspect", 0.25], ["ground_in_frame", 0.5]]) {
    if (typeof key !== "string" || typeof above !== "number") throw new Error("Malformed range case");
    expect(() => decodeManifest({ ...written(), [key]: above })).toThrow(`FAIRY_BEAR_MANIFEST: ${key} must be a number`);
  }
});

it("refuses steps that are not distances and clips that disagree", () => {
  for (const steps of [undefined, null, 4, "0.06", { 0: 0.06 }]) expect(() => decodeManifest({ ...written(), walk_advance: steps })).toThrow("FAIRY_BEAR_MANIFEST: walk_advance must be a list.");
  for (const step of ["0.01", null, Number.NaN, 0, -0.01, 1.01]) {
    expect(() => decodeManifest({ ...written(), walk_advance: [0.06, 0.04, step, 0.01] }), String(step)).toThrow("FAIRY_BEAR_MANIFEST: walk_advance 2 must be a number above 0 and at most 1.");
  }
  expect(() => decodeManifest({ ...written(), turn_advance: [-0.01] })).toThrow("FAIRY_BEAR_MANIFEST: turn_advance 0 must be a number from 0 and at most 1.");
  expect(() => decodeManifest({ ...written(), stop_advance: [1.01] })).toThrow("FAIRY_BEAR_MANIFEST: stop_advance 0 must be a number from 0 and at most 1.");
  expect(() => decodeManifest({ ...written(), turn_advance: [0] })).not.toThrow();
  const steps = "FAIRY_BEAR_MANIFEST: walkR, walkL and walk_advance must hold the same even number of steps.";
  expect(() => decodeManifest(withClips({ walkL: 6 }))).toThrow(steps);
  expect(() => decodeManifest({ ...withClips({ walkR: 3, walkL: 3 }), walk_advance: [0.06, 0.04, 0.01] })).toThrow(steps);
  expect(() => decodeManifest({ ...written(), walk_advance: [0.06, 0.04, 0.01] })).toThrow(steps);
  const turnSteps = "FAIRY_BEAR_MANIFEST: turnR, turnL and turn_advance must hold the same number of pictures.";
  expect(() => decodeManifest(withClips({ turnL: 3 }))).toThrow(turnSteps);
  expect(() => decodeManifest({ ...written(), turn_advance: [0.01, 0.02] })).toThrow(turnSteps);
  const stopSteps = "FAIRY_BEAR_MANIFEST: stopR, stopL and stop_advance must hold the same number of pictures.";
  expect(() => decodeManifest(withClips({ stopL: 3 }))).toThrow(stopSteps);
  expect(() => decodeManifest({ ...written(), stop_advance: [0.01, 0.02] })).toThrow(stopSteps);
});

it("gives each walk picture its own distance and refuses a picture the walk does not hold", () => {
  const manifest = decodeManifest(written());
  expect([0, 1, 2, 3].map(index => walkAdvance(manifest, index))).toEqual([0.06, 0.04, 0.01, 0.01]);
  for (const index of [-1, 4, 0.5]) expect(() => walkAdvance(manifest, index)).toThrow(`FAIRY_BEAR_STRIDE: The walk holds no picture ${String(index)}.`);
});
