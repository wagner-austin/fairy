/** Declared Director cadence presets ("calm" default vs "lively") and focus-change reactions. */
import { readFileSync } from "node:fs";
import { expect, it } from "vitest";

import { Director, Facing } from "../src/bear/director.js";
import { frameStepMs } from "../src/companions/bear.js";
import { GROUND as REAL_GROUND } from "../src/bear/layout.js";
import { Clip, decodeManifest } from "../src/bear/manifest.js";
import type { Manifest } from "../src/bear/manifest.js";

const ALL = (): boolean => true;

function loadRealManifest(): Manifest {
  return decodeManifest(JSON.parse(readFileSync(new URL("../static/bear/sprites.json", import.meta.url), "utf8")));
}

function seededRandom(seed: number): () => number {
  let state = seed >>> 0;
  return (): number => {
    state = (state + 0x6D2B79F5) | 0;
    let mixed = Math.imul(state ^ (state >>> 15), 1 | state);
    mixed = (mixed + Math.imul(mixed ^ (mixed >>> 7), 61 | mixed)) ^ mixed;
    return ((mixed ^ (mixed >>> 14)) >>> 0) / 4294967296;
  };
}

const ACTION_START_CLIPS: ReadonlySet<Clip> = new Set([
  Clip.Look, Clip.Wave, Clip.SitDown, Clip.TurnRight, Clip.TurnLeft,
  Clip.SitLookLeft, Clip.SitLookRight, Clip.SitFeet, Clip.SitPat, Clip.SitWave,
]);

function simulateWindow(manifest: Manifest, director: Director, durationSeconds: number): {
  readonly timeline: readonly string[];
  readonly actionCount: number;
  readonly categories: ReadonlySet<string>;
} {
  const timeline: string[] = [];
  const categories = new Set<string>();
  let elapsed = 0;
  let actionCount = 0;
  let previousClip: Clip | null = null;
  while (elapsed < durationSeconds) {
    const stepSeconds = frameStepMs(manifest.fps, director.shot.clip) / 1000;
    director.step(stepSeconds);
    const clip = director.shot.clip;
    timeline.push(`${clip} ${String(director.shot.picture)}`);
    if (clip !== previousClip && ACTION_START_CLIPS.has(clip)) {
      actionCount += 1;
      if (clip === Clip.Look) categories.add("look");
      else if (clip === Clip.Wave) categories.add("wave");
      else if (clip === Clip.SitDown) categories.add("sit");
      else if (clip === Clip.TurnRight || clip === Clip.TurnLeft) categories.add("walk");
    }
    previousClip = clip;
    elapsed += stepSeconds;
  }
  return { timeline, actionCount, categories };
}

function stepUntil(manifest: Manifest, director: Director, target: (clip: Clip) => boolean): number {
  let elapsed = 0;
  for (let i = 0; i < 120; i += 1) {
    const dt = frameStepMs(manifest.fps, director.shot.clip) / 1000;
    director.step(dt);
    elapsed += dt;
    if (target(director.shot.clip)) return elapsed;
  }
  return elapsed;
}

it("preserves fairy calm cadence by default and doubles Director actions over 120 s in lively cadence", () => {
  const manifest = loadRealManifest();
  const implicitCalm = new Director(manifest, REAL_GROUND, ALL, seededRandom(7));
  const explicitCalm = new Director(manifest, REAL_GROUND, ALL, seededRandom(7), { cadence: "calm" });
  expect([implicitCalm.cadence, explicitCalm.cadence]).toEqual(["calm", "calm"]);
  // Focus change is a no-op in calm cadence.
  implicitCalm.notifyFocusChange(Facing.Right);
  expect(simulateWindow(manifest, implicitCalm, 120).timeline).toEqual(simulateWindow(manifest, explicitCalm, 120).timeline);

  for (const seed of [1, 7, 19, 42, 99]) {
    const calm = simulateWindow(manifest, new Director(manifest, REAL_GROUND, ALL, seededRandom(seed)), 120);
    const livelyDirector = new Director(manifest, REAL_GROUND, ALL, seededRandom(seed), { cadence: "lively" });
    expect(livelyDirector.cadence).toBe("lively");
    const lively = simulateWindow(manifest, livelyDirector, 120);
    expect(lively.actionCount, `seed ${String(seed)}: lively ${String(lively.actionCount)} vs calm ${String(calm.actionCount)}`).toBeGreaterThanOrEqual(calm.actionCount * 2);
    expect(lively.categories).toEqual(new Set(["look", "wave", "sit", "walk"]));
  }
});

it("reacts to app focus changes within 2 s in lively cadence across postures without cutting non-yielding clips", () => {
  const manifest = loadRealManifest();

  // Standing idle reacts immediately and alternates Look -> Wave -> Look.
  const standing = new Director(manifest, REAL_GROUND, ALL, () => 0.2, { cadence: "lively" });
  standing.step(frameStepMs(manifest.fps, Clip.Idle) / 1000);
  standing.notifyFocusChange(Facing.Right);
  expect(stepUntil(manifest, standing, clip => clip === Clip.Look)).toBeLessThan(2);
  standing.notifyFocusChange(Facing.Left);
  expect(stepUntil(manifest, standing, clip => clip === Clip.Wave)).toBeLessThan(2);
  standing.step(frameStepMs(manifest.fps, Clip.Wave) / 1000);
  expect(standing.shot.clip).toBe(Clip.Wave);
  standing.notifyFocusChange(Facing.Right);
  expect(stepUntil(manifest, standing, clip => clip === Clip.Look)).toBeLessThan(2);

  // Mid-walk finishes turn/half-stride + stop cleanly, then reacts within 2 s.
  const walking = new Director(manifest, REAL_GROUND, ALL, () => 0.5, { cadence: "lively" });
  walking.walkTo(1200);
  walking.step(frameStepMs(manifest.fps, Clip.TurnRight) / 1000);
  expect(walking.shot.clip).toBe(Clip.TurnRight);
  walking.notifyFocusChange(Facing.Right);
  expect(stepUntil(manifest, walking, clip => clip === Clip.Look)).toBeLessThan(2);
  expect(walking.facing).toBe(Facing.Front);

  // Seated reacts directionally (left/right), switches to SitWave on repeated same-side focus, and samples random when omitted.
  let roll = 0.2;
  const seated = new Director(manifest, REAL_GROUND, ALL, () => roll, { cadence: "lively" });
  seated.sit();
  stepUntil(manifest, seated, clip => clip === Clip.SitIdle);
  seated.notifyFocusChange(Facing.Left);
  expect(stepUntil(manifest, seated, clip => clip === Clip.SitLookLeft)).toBeLessThan(2);
  seated.notifyFocusChange(Facing.Left);
  expect(stepUntil(manifest, seated, clip => clip === Clip.SitWave)).toBeLessThan(2);
  seated.notifyFocusChange(Facing.Right);
  expect(stepUntil(manifest, seated, clip => clip === Clip.SitLookRight)).toBeLessThan(2);
  stepUntil(manifest, seated, clip => clip === Clip.SitIdle);
  roll = 0.2;
  seated.notifyFocusChange();
  expect(stepUntil(manifest, seated, clip => clip === Clip.SitLookLeft)).toBeLessThan(2);
  stepUntil(manifest, seated, clip => clip === Clip.SitIdle);
  roll = 0.8;
  seated.notifyFocusChange();
  expect(stepUntil(manifest, seated, clip => clip === Clip.SitLookRight)).toBeLessThan(2);

  // Grabbing or carrying a balloon ignores focus changes cleanly without dropping carry.
  const carrying = new Director(manifest, REAL_GROUND, ALL, () => 0.5, { cadence: "lively" });
  carrying.walkTo(1200);
  for (let i = 0; i < 13; i += 1) carrying.step();
  expect(carrying.grabBalloon()).toBe(true);
  carrying.notifyFocusChange(Facing.Left);
  expect(carrying.grabbing).toBe(true);
  for (let i = 0; i < 8; i += 1) carrying.step();
  expect(carrying.carrying).toBe(true);
  carrying.notifyFocusChange(Facing.Right);
  expect(carrying.carrying).toBe(true);
});
