/**
 * The manifest the bear studio writes beside its rendered frames.
 *
 * The studio (`bear_studio.py --studio scene --sprites`) renders each clip as
 * numbered pictures and one `sprites.json` saying how to play them, along with
 * rig-projected per-frame paw anchors and grip event frames for balloon carry.
 * Every key is required, every value is checked, and a key the page does not
 * know is refused, so the studio and the page cannot drift apart silently.
 */

/** The clips the studio renders, by the name in each picture's file name. */
export enum Clip {
  Idle = "idle",
  Look = "look",
  Wave = "wave",
  TurnRight = "turnR",
  TurnLeft = "turnL",
  StopRight = "stopR",
  StopLeft = "stopL",
  WalkRight = "walkR",
  WalkLeft = "walkL",
  SitDown = "sitDown",
  StandUp = "standUp",
  SitIdle = "sitIdle",
  SitLookLeft = "sitLookL",
  SitLookRight = "sitLookR",
  SitFeet = "sitFeet",
  SitPat = "sitPat",
  SitWave = "sitWave",
  GrabRight = "grabR",
  GrabLeft = "grabL",
  CarryWalkRight = "carryWalkR",
  CarryWalkLeft = "carryWalkL",
  CarryTurnRight = "carryTurnR",
  CarryTurnLeft = "carryTurnL",
  CarryStopRight = "carryStopR",
  CarryStopLeft = "carryStopL",
  CarryIdle = "carryIdle",
  CarryRelease = "carryRelease",
}

/** Grab and carry clips that publish normalized projected right-paw anchors. */
export type CarryClip =
  | Clip.GrabRight
  | Clip.GrabLeft
  | Clip.CarryWalkRight
  | Clip.CarryWalkLeft
  | Clip.CarryTurnRight
  | Clip.CarryTurnLeft
  | Clip.CarryStopRight
  | Clip.CarryStopLeft
  | Clip.CarryIdle
  | Clip.CarryRelease;

export const CARRY_CLIPS: readonly CarryClip[] = [
  Clip.GrabRight,
  Clip.GrabLeft,
  Clip.CarryWalkRight,
  Clip.CarryWalkLeft,
  Clip.CarryTurnRight,
  Clip.CarryTurnLeft,
  Clip.CarryStopRight,
  Clip.CarryStopLeft,
  Clip.CarryIdle,
  Clip.CarryRelease,
];

/** Normalized top-down frame position of the bear's right paw grip center. */
export interface PawAnchor {
  readonly u: number;
  readonly v: number;
}

/** Authored frame indices where the paw catches and releases the string. */
export interface GripEvents {
  readonly grabContactFrame: number;
  readonly releaseFrame: number;
}

/** How the bear's pictures are played and placed. */
export interface Manifest {
  readonly fps: number;
  readonly frameHeightsPerBear: number;
  readonly frameAspect: number;
  readonly groundInFrame: number;
  readonly walkAdvance: readonly number[];
  readonly turnAdvance: readonly number[];
  readonly stopAdvance: readonly number[];
  readonly frames: Readonly<Record<Clip, number>>;
  readonly pawAnchors: Readonly<Record<CarryClip, readonly PawAnchor[]>>;
  readonly gripEvents: GripEvents;
}

const KEYS = [
  "fps", "frame_heights_per_bear", "frame_aspect", "ground_in_frame",
  "walk_advance", "turn_advance", "stop_advance", "clips", "paw_anchors", "grip_events",
];
const GRIP_KEYS = ["grab_contact_frame", "release_frame"];

function record(value: unknown, name: string, keys: readonly string[]): ReadonlyMap<string, unknown> {
  if (typeof value !== "object" || value === null || Array.isArray(value)) throw new Error(`FAIRY_BEAR_MANIFEST: ${name} must be an object.`);
  const entries = new Map<string, unknown>(Object.entries(value));
  for (const key of entries.keys()) if (!keys.includes(key)) throw new Error(`FAIRY_BEAR_MANIFEST: ${name} has the unknown key ${key}.`);
  return entries;
}

function requireNumber(entries: ReadonlyMap<string, unknown>, key: string, above: number, most: number): number {
  const value = entries.get(key);
  if (typeof value !== "number" || !(value > above && value <= most)) throw new Error(`FAIRY_BEAR_MANIFEST: ${key} must be a number above ${String(above)} and at most ${String(most)}.`);
  return value;
}

function requireCount(entries: ReadonlyMap<string, unknown>, key: string): number {
  const value = requireNumber(entries, key, 0, 240);
  if (!Number.isInteger(value)) throw new Error(`FAIRY_BEAR_MANIFEST: ${key} must be a whole number.`);
  return value;
}

function requireFrameIndex(entries: ReadonlyMap<string, unknown>, key: string, limit: number): number {
  const value = entries.get(key);
  if (typeof value !== "number" || !Number.isInteger(value) || value < 0 || value >= limit) {
    throw new Error(`FAIRY_BEAR_MANIFEST: ${key} must be a whole number from 0 below ${String(limit)}.`);
  }
  return value;
}

function requireAdvance(value: unknown, key: string, allowZero = false): readonly number[] {
  if (!Array.isArray(value)) throw new Error(`FAIRY_BEAR_MANIFEST: ${key} must be a list.`);
  return value.map((step: unknown, index) => {
    const ok = typeof step === "number" && (allowZero ? step >= 0 && step <= 1 : step > 0 && step <= 1);
    if (!ok) throw new Error(`FAIRY_BEAR_MANIFEST: ${key} ${String(index)} must be a number ${allowZero ? "from 0" : "above 0"} and at most 1.`);
    return step;
  });
}

function requireAnchorList(entries: ReadonlyMap<string, unknown>, clip: CarryClip, count: number): readonly PawAnchor[] {
  const raw = entries.get(clip);
  if (!Array.isArray(raw) || raw.length !== count) {
    throw new Error(`FAIRY_BEAR_MANIFEST: paw_anchors.${clip} must hold ${String(count)} pairs.`);
  }
  return raw.map((pair: unknown, index) => {
    if (!Array.isArray(pair) || pair.length !== 2) {
      throw new Error(`FAIRY_BEAR_MANIFEST: paw_anchors.${clip} ${String(index)} must be a pair.`);
    }
    const [u, v] = pair;
    if (typeof u !== "number" || !(u > 0 && u < 1) || typeof v !== "number" || !(v > 0 && v < 1)) {
      throw new Error(`FAIRY_BEAR_MANIFEST: paw_anchors.${clip} ${String(index)} coordinates must lie inside (0, 1).`);
    }
    return { u, v };
  });
}

function isCarryClip(clip: Clip): clip is CarryClip {
  return CARRY_CLIPS.some(item => item === clip);
}

/**
 * Decode the studio's `sprites.json`.
 *
 * @param value - The parsed JSON.
 * @returns The manifest.
 * @throws Error `FAIRY_BEAR_MANIFEST` naming the first key that is missing, unknown or out of range, or the clips that disagree.
 */
export function decodeManifest(value: unknown): Manifest {
  const top = record(value, "The manifest", KEYS);
  const clips = record(top.get("clips"), "clips", Object.values(Clip));
  const frames: Readonly<Record<Clip, number>> = {
    idle: requireCount(clips, Clip.Idle),
    look: requireCount(clips, Clip.Look),
    wave: requireCount(clips, Clip.Wave),
    turnR: requireCount(clips, Clip.TurnRight),
    turnL: requireCount(clips, Clip.TurnLeft),
    stopR: requireCount(clips, Clip.StopRight),
    stopL: requireCount(clips, Clip.StopLeft),
    walkR: requireCount(clips, Clip.WalkRight),
    walkL: requireCount(clips, Clip.WalkLeft),
    sitDown: requireCount(clips, Clip.SitDown),
    standUp: requireCount(clips, Clip.StandUp),
    sitIdle: requireCount(clips, Clip.SitIdle),
    sitLookL: requireCount(clips, Clip.SitLookLeft),
    sitLookR: requireCount(clips, Clip.SitLookRight),
    sitFeet: requireCount(clips, Clip.SitFeet),
    sitPat: requireCount(clips, Clip.SitPat),
    sitWave: requireCount(clips, Clip.SitWave),
    grabR: requireCount(clips, Clip.GrabRight),
    grabL: requireCount(clips, Clip.GrabLeft),
    carryWalkR: requireCount(clips, Clip.CarryWalkRight),
    carryWalkL: requireCount(clips, Clip.CarryWalkLeft),
    carryTurnR: requireCount(clips, Clip.CarryTurnRight),
    carryTurnL: requireCount(clips, Clip.CarryTurnLeft),
    carryStopR: requireCount(clips, Clip.CarryStopRight),
    carryStopL: requireCount(clips, Clip.CarryStopLeft),
    carryIdle: requireCount(clips, Clip.CarryIdle),
    carryRelease: requireCount(clips, Clip.CarryRelease),
  };
  const walkAdvanceSteps = requireAdvance(top.get("walk_advance"), "walk_advance");
  const turnAdvanceSteps = requireAdvance(top.get("turn_advance"), "turn_advance", true);
  const stopAdvanceSteps = requireAdvance(top.get("stop_advance"), "stop_advance", true);
  const walk = frames.walkR;
  if (frames.walkL !== walk || frames.carryWalkR !== walk || frames.carryWalkL !== walk || walk % 2 !== 0 || walkAdvanceSteps.length !== walk) {
    throw new Error("FAIRY_BEAR_MANIFEST: walkR, walkL, carryWalkR, carryWalkL and walk_advance must hold the same even number of steps.");
  }
  if (frames.turnL !== frames.turnR || frames.carryTurnR !== frames.turnR || frames.carryTurnL !== frames.turnR || turnAdvanceSteps.length !== frames.turnR) {
    throw new Error("FAIRY_BEAR_MANIFEST: turnR, turnL, carryTurnR, carryTurnL and turn_advance must hold the same number of pictures.");
  }
  if (frames.stopL !== frames.stopR || frames.carryStopR !== frames.stopR || frames.carryStopL !== frames.stopR || stopAdvanceSteps.length !== frames.stopR) {
    throw new Error("FAIRY_BEAR_MANIFEST: stopR, stopL, carryStopR, carryStopL and stop_advance must hold the same number of pictures.");
  }
  if (frames.grabL !== frames.grabR) {
    throw new Error("FAIRY_BEAR_MANIFEST: grabR and grabL must hold the same number of pictures.");
  }
  const anchors = record(top.get("paw_anchors"), "paw_anchors", CARRY_CLIPS);
  const grip = record(top.get("grip_events"), "grip_events", GRIP_KEYS);
  return {
    fps: requireCount(top, "fps"),
    frameHeightsPerBear: requireNumber(top, "frame_heights_per_bear", 1, 4),
    frameAspect: requireNumber(top, "frame_aspect", 0.25, 4),
    groundInFrame: requireNumber(top, "ground_in_frame", 0.5, 1),
    walkAdvance: walkAdvanceSteps,
    turnAdvance: turnAdvanceSteps,
    stopAdvance: stopAdvanceSteps,
    frames,
    pawAnchors: {
      grabR: requireAnchorList(anchors, Clip.GrabRight, frames.grabR),
      grabL: requireAnchorList(anchors, Clip.GrabLeft, frames.grabL),
      carryWalkR: requireAnchorList(anchors, Clip.CarryWalkRight, frames.carryWalkR),
      carryWalkL: requireAnchorList(anchors, Clip.CarryWalkLeft, frames.carryWalkL),
      carryTurnR: requireAnchorList(anchors, Clip.CarryTurnRight, frames.carryTurnR),
      carryTurnL: requireAnchorList(anchors, Clip.CarryTurnLeft, frames.carryTurnL),
      carryStopR: requireAnchorList(anchors, Clip.CarryStopRight, frames.carryStopR),
      carryStopL: requireAnchorList(anchors, Clip.CarryStopLeft, frames.carryStopL),
      carryIdle: requireAnchorList(anchors, Clip.CarryIdle, frames.carryIdle),
      carryRelease: requireAnchorList(anchors, Clip.CarryRelease, frames.carryRelease),
    },
    gripEvents: {
      grabContactFrame: requireFrameIndex(grip, "grab_contact_frame", frames.grabR),
      releaseFrame: requireFrameIndex(grip, "release_frame", frames.carryRelease),
    },
  };
}

/**
 * How far he travels as one walk picture is shown.
 *
 * @param manifest - The manifest.
 * @param picture - The walk picture's place in its clip.
 * @returns The distance, in bear heights.
 * @throws Error `FAIRY_BEAR_STRIDE` when the walk holds no such picture.
 */
export function walkAdvance(manifest: Manifest, picture: number): number {
  const advance = manifest.walkAdvance[picture];
  if (advance === undefined) throw new Error(`FAIRY_BEAR_STRIDE: The walk holds no picture ${String(picture)}.`);
  return advance;
}

/**
 * Normalized projected right-paw anchor for one frame of a grab/carry clip, or null for non-carry clips.
 *
 * @throws Error `FAIRY_BEAR_PAW_ANCHOR` when a carry clip holds no such picture.
 */
export function pawAnchor(manifest: Manifest, clip: Clip, picture: number): PawAnchor | null {
  if (!isCarryClip(clip)) return null;
  const anchor = manifest.pawAnchors[clip][picture];
  if (anchor === undefined) throw new Error(`FAIRY_BEAR_PAW_ANCHOR: ${clip} holds no picture ${String(picture)}.`);
  return anchor;
}
