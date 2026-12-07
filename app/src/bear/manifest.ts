/**
 * The manifest the bear studio writes beside its rendered frames.
 *
 * The studio (`bear_build.py --studio scene --sprites`) renders each clip as
 * numbered pictures and one `sprites.json` saying how to play them. This is
 * its decoder: every key is required, every value is checked, and a key the
 * page does not know is refused, so the studio and the page cannot drift
 * apart silently.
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
}

/** How the bear's pictures are played and placed. */
export interface Manifest {
  /** Stop-motion pictures shown each second. */
  readonly fps: number;
  /** A picture's height, in bear heights. */
  readonly frameHeightsPerBear: number;
  /** A picture's width over its height. */
  readonly frameAspect: number;
  /** How far down a picture the ground under the bear lies: 0 its top, 1 its bottom. */
  readonly groundInFrame: number;
  /** How far he travels as each walk picture is shown, in bear heights. */
  readonly walkAdvance: readonly number[];
  /** How far he travels as each start-turn picture is shown, in bear heights. */
  readonly turnAdvance: readonly number[];
  /** How far he travels as each stop-turn picture is shown, in bear heights. */
  readonly stopAdvance: readonly number[];
  /** How many pictures each clip holds. */
  readonly frames: Readonly<Record<Clip, number>>;
}

const KEYS = ["fps", "frame_heights_per_bear", "frame_aspect", "ground_in_frame", "walk_advance", "turn_advance", "stop_advance", "clips"];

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

function requireAdvance(value: unknown, key: string, allowZero = false): readonly number[] {
  if (!Array.isArray(value)) throw new Error(`FAIRY_BEAR_MANIFEST: ${key} must be a list.`);
  return value.map((step: unknown, index) => {
    const ok = typeof step === "number" && (allowZero ? step >= 0 && step <= 1 : step > 0 && step <= 1);
    if (!ok) throw new Error(`FAIRY_BEAR_MANIFEST: ${key} ${String(index)} must be a number ${allowZero ? "from 0" : "above 0"} and at most 1.`);
    return step;
  });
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
  const manifest: Manifest = {
    fps: requireCount(top, "fps"),
    frameHeightsPerBear: requireNumber(top, "frame_heights_per_bear", 1, 4),
    frameAspect: requireNumber(top, "frame_aspect", 0.25, 4),
    groundInFrame: requireNumber(top, "ground_in_frame", 0.5, 1),
    walkAdvance: requireAdvance(top.get("walk_advance"), "walk_advance"),
    turnAdvance: requireAdvance(top.get("turn_advance"), "turn_advance", true),
    stopAdvance: requireAdvance(top.get("stop_advance"), "stop_advance", true),
    frames: {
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
    },
  };
  const walk = manifest.frames.walkR;
  if (manifest.frames.walkL !== walk || walk % 2 !== 0 || manifest.walkAdvance.length !== walk) throw new Error("FAIRY_BEAR_MANIFEST: walkR, walkL and walk_advance must hold the same even number of steps.");
  if (manifest.frames.turnL !== manifest.frames.turnR || manifest.turnAdvance.length !== manifest.frames.turnR) throw new Error("FAIRY_BEAR_MANIFEST: turnR, turnL and turn_advance must hold the same number of pictures.");
  if (manifest.frames.stopL !== manifest.frames.stopR || manifest.stopAdvance.length !== manifest.frames.stopR) throw new Error("FAIRY_BEAR_MANIFEST: stopR, stopL and stop_advance must hold the same number of pictures.");
  return manifest;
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
