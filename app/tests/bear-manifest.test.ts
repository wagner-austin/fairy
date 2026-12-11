/** The studio's manifest: the shipped file decodes to the studio's numbers, and anything else is refused by name. */
import { readFileSync } from "node:fs";

import { expect, it } from "vitest";

import { CARRY_CLIPS, Clip, decodeManifest, pawAnchor, walkAdvance } from "../src/bear/manifest.js";
import type { CarryClip } from "../src/bear/manifest.js";

function writtenClips(): Record<Clip, number> {
  return {
    idle: 3, look: 2, wave: 5, turnR: 1, turnL: 1, stopR: 1, stopL: 1, walkR: 4, walkL: 4,
    sitDown: 2, standUp: 2, sitIdle: 3, sitLookL: 2, sitLookR: 2, sitFeet: 2, sitPat: 3, sitWave: 3,
    grabR: 2, grabL: 2, carryWalkR: 4, carryWalkL: 4, carryTurnR: 1, carryTurnL: 1,
    carryStopR: 1, carryStopL: 1, carryIdle: 3, carryRelease: 2,
  };
}

function writtenAnchors(clips: Record<Clip, number> = writtenClips()): Record<CarryClip, readonly (readonly [number, number])[]> {
  const fill = (count: number, u: number, v: number): readonly (readonly [number, number])[] =>
    Array.from({ length: count }, (): readonly [number, number] => [u, v]);
  return {
    grabR: fill(clips.grabR, 0.5, 0.4),
    grabL: fill(clips.grabL, 0.5, 0.4),
    carryWalkR: fill(clips.carryWalkR, 0.6, 0.45),
    carryWalkL: fill(clips.carryWalkL, 0.4, 0.45),
    carryTurnR: fill(clips.carryTurnR, 0.55, 0.45),
    carryTurnL: fill(clips.carryTurnL, 0.45, 0.45),
    carryStopR: fill(clips.carryStopR, 0.55, 0.45),
    carryStopL: fill(clips.carryStopL, 0.45, 0.45),
    carryIdle: fill(clips.carryIdle, 0.35, 0.45),
    carryRelease: fill(clips.carryRelease, 0.35, 0.5),
  };
}

/** A manifest as the studio writes it, built fresh so a case can break one thing. */
function written(): Record<string, unknown> {
  const clips = writtenClips();
  return {
    fps: 12,
    frame_heights_per_bear: 1.14,
    frame_aspect: 1.25,
    ground_in_frame: 0.94,
    walk_advance: [0.06, 0.04, 0.01, 0.01],
    turn_advance: [0.02],
    stop_advance: [0.01],
    clips,
    paw_anchors: writtenAnchors(clips),
    grip_events: { grab_contact_frame: 1, release_frame: 0 },
  };
}

function withClips(change: Record<string, unknown>): Record<string, unknown> {
  return { ...written(), clips: { ...writtenClips(), ...change } };
}

it("decodes the shipped manifest to the studio's own numbers", () => {
  const shipped: unknown = JSON.parse(readFileSync("static/bear/sprites.json", "utf8"));
  const manifest = decodeManifest(shipped);
  expect(manifest.fps).toBe(12);
  expect(manifest.frames).toEqual({
    idle: 16, look: 20, wave: 24, turnR: 12, turnL: 12, stopR: 12, stopL: 12, walkR: 12, walkL: 12,
    sitDown: 10, standUp: 12, sitIdle: 12, sitLookL: 16, sitLookR: 16, sitFeet: 16, sitPat: 20, sitWave: 20,
    grabR: 8, grabL: 8, carryWalkR: 12, carryWalkL: 12, carryTurnR: 12, carryTurnL: 12,
    carryStopR: 12, carryStopL: 12, carryIdle: 12, carryRelease: 8,
  });
  expect(manifest.frameHeightsPerBear).toBeCloseTo(1.24 * 36 / 85 / 0.46, 12);
  expect(manifest.frameAspect).toBe(1.25);
  expect(manifest.groundInFrame).toBeCloseTo(0.9389, 4);
  const half = manifest.walkAdvance.slice(0, 6).reduce((sum, step) => sum + step, 0);
  expect(half).toBeCloseTo(2 * 0.33 * Math.sin(12 * Math.PI / 180), 3);
  expect(manifest.walkAdvance.slice(6)).toEqual(manifest.walkAdvance.slice(0, 6));
  expect(manifest.turnAdvance).toHaveLength(12);
  expect(manifest.stopAdvance).toHaveLength(12);
  expect(manifest.turnAdvance.reduce((sum, step) => sum + step, 0)).toBeGreaterThan(0.1);
  expect(manifest.stopAdvance.reduce((sum, step) => sum + step, 0)).toBeGreaterThan(0.05);
  for (const clip of CARRY_CLIPS) {
    expect(manifest.pawAnchors[clip]).toHaveLength(manifest.frames[clip]);
  }
  expect(manifest.gripEvents).toEqual({ grabContactFrame: 5, releaseFrame: 2 });
  // Continuity across carry transitions: stop ends match carryIdle and carryRelease start.
  expect(manifest.pawAnchors.carryStopR.at(-1)).toEqual(manifest.pawAnchors.carryIdle[0]);
  expect(manifest.pawAnchors.carryStopL.at(-1)).toEqual(manifest.pawAnchors.carryIdle[0]);
  expect(manifest.pawAnchors.carryRelease[0]).toEqual(manifest.pawAnchors.carryIdle[0]);
});

it("carries every written value across unchanged", () => {
  const decoded = decodeManifest(written());
  expect(decoded.fps).toBe(12);
  expect(decoded.frameHeightsPerBear).toBe(1.14);
  expect(decoded.frameAspect).toBe(1.25);
  expect(decoded.groundInFrame).toBe(0.94);
  expect(decoded.walkAdvance).toEqual([0.06, 0.04, 0.01, 0.01]);
  expect(decoded.turnAdvance).toEqual([0.02]);
  expect(decoded.stopAdvance).toEqual([0.01]);
  expect(decoded.frames).toEqual(writtenClips());
  expect(decoded.pawAnchors.grabR).toEqual([{ u: 0.5, v: 0.4 }, { u: 0.5, v: 0.4 }]);
  expect(decoded.gripEvents).toEqual({ grabContactFrame: 1, releaseFrame: 0 });
});

it("refuses what is not a manifest object", () => {
  for (const value of [null, undefined, 7, "manifest", [], [written()]]) expect(() => decodeManifest(value)).toThrow("FAIRY_BEAR_MANIFEST: The manifest must be an object.");
  for (const clips of [null, 7, [3]]) expect(() => decodeManifest({ ...written(), clips })).toThrow("FAIRY_BEAR_MANIFEST: clips must be an object.");
  expect(() => decodeManifest({ ...written(), clips: undefined })).toThrow("FAIRY_BEAR_MANIFEST: clips must be an object.");
  expect(() => decodeManifest({ ...written(), paw_anchors: null })).toThrow("FAIRY_BEAR_MANIFEST: paw_anchors must be an object.");
  expect(() => decodeManifest({ ...written(), grip_events: null })).toThrow("FAIRY_BEAR_MANIFEST: grip_events must be an object.");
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
  expect(() => decodeManifest({ ...written(), paw_anchors: { ...writtenAnchors(), extra: [] } })).toThrow("FAIRY_BEAR_MANIFEST: paw_anchors has the unknown key extra.");
  expect(() => decodeManifest({ ...written(), grip_events: { grab_contact_frame: 1, release_frame: 0, extra: 0 } })).toThrow("FAIRY_BEAR_MANIFEST: grip_events has the unknown key extra.");
});

it("holds each number inside the range a picture can have", () => {
  for (const [key, most] of [["frame_heights_per_bear", 4], ["frame_aspect", 4], ["ground_in_frame", 1]]) {
    if (typeof key !== "string" || typeof most !== "number") throw new Error("Malformed range case");
    expect(() => decodeManifest({ ...written(), [key]: most })).not.toThrow();
    expect(() => decodeManifest({ ...written(), [key]: most + 0.001 })).toThrow(`FAIRY_BEAR_MANIFEST: ${key} must be a number`);
  }
  for (const [key, above] of [["frame_heights_per_bear", 1], ["frame_aspect", 0.25], ["ground_in_frame", 0.5]]) {
    if (typeof key !== "string" || typeof above !== "number") throw new Error("Malformed range case");
    expect(() => decodeManifest({ ...written(), [key]: above })).toThrow(`FAIRY_BEAR_MANIFEST: ${key} must be a number`);
  }
});

it("refuses steps, paw anchors, grip events and clip counts that disagree", () => {
  for (const steps of [undefined, null, 4, "0.06", { 0: 0.06 }]) expect(() => decodeManifest({ ...written(), walk_advance: steps })).toThrow("FAIRY_BEAR_MANIFEST: walk_advance must be a list.");
  for (const step of ["0.01", null, Number.NaN, 0, -0.01, 1.01]) {
    expect(() => decodeManifest({ ...written(), walk_advance: [0.06, 0.04, step, 0.01] }), String(step)).toThrow("FAIRY_BEAR_MANIFEST: walk_advance 2 must be a number above 0 and at most 1.");
  }
  expect(() => decodeManifest({ ...written(), turn_advance: [-0.01] })).toThrow("FAIRY_BEAR_MANIFEST: turn_advance 0 must be a number from 0 and at most 1.");
  expect(() => decodeManifest({ ...written(), stop_advance: [1.01] })).toThrow("FAIRY_BEAR_MANIFEST: stop_advance 0 must be a number from 0 and at most 1.");
  expect(() => decodeManifest({ ...written(), turn_advance: [0] })).not.toThrow();
  const steps = "FAIRY_BEAR_MANIFEST: walkR, walkL, carryWalkR, carryWalkL and walk_advance must hold the same even number of steps.";
  expect(() => decodeManifest(withClips({ walkL: 6 }))).toThrow(steps);
  expect(() => decodeManifest(withClips({ carryWalkR: 6 }))).toThrow(steps);
  expect(() => decodeManifest(withClips({ carryWalkL: 6 }))).toThrow(steps);
  expect(() => decodeManifest({ ...withClips({ walkR: 3, walkL: 3, carryWalkR: 3, carryWalkL: 3 }), walk_advance: [0.06, 0.04, 0.01] })).toThrow(steps);
  expect(() => decodeManifest({ ...written(), walk_advance: [0.06, 0.04, 0.01] })).toThrow(steps);
  const turnSteps = "FAIRY_BEAR_MANIFEST: turnR, turnL, carryTurnR, carryTurnL and turn_advance must hold the same number of pictures.";
  expect(() => decodeManifest(withClips({ turnL: 3 }))).toThrow(turnSteps);
  expect(() => decodeManifest(withClips({ carryTurnR: 3 }))).toThrow(turnSteps);
  expect(() => decodeManifest(withClips({ carryTurnL: 3 }))).toThrow(turnSteps);
  expect(() => decodeManifest({ ...written(), turn_advance: [0.01, 0.02] })).toThrow(turnSteps);
  const stopSteps = "FAIRY_BEAR_MANIFEST: stopR, stopL, carryStopR, carryStopL and stop_advance must hold the same number of pictures.";
  expect(() => decodeManifest(withClips({ stopL: 3 }))).toThrow(stopSteps);
  expect(() => decodeManifest(withClips({ carryStopR: 3 }))).toThrow(stopSteps);
  expect(() => decodeManifest(withClips({ carryStopL: 3 }))).toThrow(stopSteps);
  expect(() => decodeManifest({ ...written(), stop_advance: [0.01, 0.02] })).toThrow(stopSteps);
  expect(() => decodeManifest(withClips({ grabL: 3 }))).toThrow("FAIRY_BEAR_MANIFEST: grabR and grabL must hold the same number of pictures.");
  expect(() => decodeManifest({ ...written(), paw_anchors: { ...writtenAnchors(), grabR: [[0.5, 0.4]] } })).toThrow("FAIRY_BEAR_MANIFEST: paw_anchors.grabR must hold 2 pairs.");
  expect(() => decodeManifest({ ...written(), paw_anchors: { ...writtenAnchors(), grabR: [[0.5], [0.5, 0.4]] } })).toThrow("FAIRY_BEAR_MANIFEST: paw_anchors.grabR 0 must be a pair.");
  for (const bad of [[0, 0.4], [1, 0.4], [0.5, 0], [0.5, 1], ["0.5", 0.4], [0.5, "0.4"]]) {
    expect(() => decodeManifest({ ...written(), paw_anchors: { ...writtenAnchors(), grabR: [bad, [0.5, 0.4]] } })).toThrow("FAIRY_BEAR_MANIFEST: paw_anchors.grabR 0 coordinates must lie inside (0, 1).");
  }
  for (const bad of [-1, 2, 0.5, "1"]) {
    expect(() => decodeManifest({ ...written(), grip_events: { grab_contact_frame: bad, release_frame: 0 } })).toThrow("FAIRY_BEAR_MANIFEST: grab_contact_frame must be a whole number from 0 below 2.");
    expect(() => decodeManifest({ ...written(), grip_events: { grab_contact_frame: 1, release_frame: bad } })).toThrow("FAIRY_BEAR_MANIFEST: release_frame must be a whole number from 0 below 2.");
  }
});

it("gives each walk picture its own distance and each carry picture its projected paw anchor", () => {
  const manifest = decodeManifest(written());
  expect([0, 1, 2, 3].map(index => walkAdvance(manifest, index))).toEqual([0.06, 0.04, 0.01, 0.01]);
  for (const index of [-1, 4, 0.5]) expect(() => walkAdvance(manifest, index)).toThrow(`FAIRY_BEAR_STRIDE: The walk holds no picture ${String(index)}.`);
  expect(pawAnchor(manifest, Clip.Idle, 0)).toBeNull();
  expect(pawAnchor(manifest, Clip.GrabRight, 1)).toEqual({ u: 0.5, v: 0.4 });
  expect(() => pawAnchor(manifest, Clip.GrabRight, 5)).toThrow("FAIRY_BEAR_PAW_ANCHOR: grabR holds no picture 5.");
});
