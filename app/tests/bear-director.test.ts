/** What the bear does: every action played whole, in order, with the studio's own distances. */
import { readFileSync } from "node:fs";
import { expect, it } from "vitest";
import { frameStepMs } from "../src/bear/entry.js";

import { Director, Facing, Posture } from "../src/bear/director.js";
import { GROUND as REAL_GROUND } from "../src/bear/layout.js";
import { Clip, decodeManifest } from "../src/bear/manifest.js";
import type { Ground, Shot } from "../src/bear/director.js";
import type { Manifest } from "../src/bear/manifest.js";

// The studio's manifest, typed in from its sprites.json.
const ADVANCE = [0.0573, 0.04094, 0.01462, 0.01462, 0.04094, 0.0573];
const MANIFEST: Manifest = {
  fps: 12,
  frameHeightsPerBear: 1.1417,
  frameAspect: 1.25,
  groundInFrame: 0.9389,
  walkAdvance: [...ADVANCE, ...ADVANCE],
  turnAdvance: [0],
  stopAdvance: [0],
  frames: {
    idle: 16, look: 20, wave: 24, turnR: 1, turnL: 1, stopR: 1, stopL: 1, walkR: 12, walkL: 12,
    sitDown: 10, standUp: 12, sitIdle: 12, sitLookL: 16, sitLookR: 16, sitFeet: 16, sitPat: 20, sitWave: 20,
    grabR: 8, grabL: 8, carryWalkR: 12, carryWalkL: 12, carryTurnR: 1, carryTurnL: 1,
    carryStopR: 1, carryStopL: 1, carryIdle: 12, carryRelease: 8,
  },
  pawAnchors: {
    grabR: Array.from({ length: 8 }, () => ({ u: 0.65, v: 0.45 })),
    grabL: Array.from({ length: 8 }, () => ({ u: 0.35, v: 0.45 })),
    carryWalkR: Array.from({ length: 12 }, () => ({ u: 0.7, v: 0.45 })),
    carryWalkL: Array.from({ length: 12 }, () => ({ u: 0.3, v: 0.45 })),
    carryTurnR: [{ u: 0.6, v: 0.45 }],
    carryTurnL: [{ u: 0.4, v: 0.45 }],
    carryStopR: [{ u: 0.4, v: 0.45 }],
    carryStopL: [{ u: 0.4, v: 0.45 }],
    carryIdle: Array.from({ length: 12 }, () => ({ u: 0.35, v: 0.45 })),
    carryRelease: Array.from({ length: 8 }, () => ({ u: 0.35, v: 0.5 })),
  },
  gripEvents: { grabContactFrame: 5, releaseFrame: 2 },
};
// A bear 100 pixels tall, so a distance in bear heights reads as a percentage.
const GROUND: Ground = { start: 500, left: 100, right: 900, bearHeight: 100 };
/** The ground one half cycle of the walk covers: the six distances above, added by hand, times 100. */
const HALF = 22.572;
/** Every picture of him has arrived. */
const ALL = (): boolean => true;

/** Step the director and return the pictures it showed, as "clip picture". */
function play(director: Director, ticks: number): string[] {
  const shown: string[] = [];
  for (let tick = 0; tick < ticks; tick += 1) { director.step(); shown.push(`${director.shot.clip} ${String(director.shot.picture)}`); }
  return shown;
}

function run(clip: Clip, pictures: readonly number[]): string[] {
  return pictures.map(picture => `${clip} ${String(picture)}`);
}

const upTo = (count: number): number[] => Array.from({ length: count }, (_, index) => index);

it("answers standing pokes with a wave, head turn, walk or sit and completes each action", () => {
  for (const [choice, expected] of [[0, Clip.Wave], [0.3, Clip.Look], [0.6, Clip.TurnLeft], [0.9, Clip.SitDown]] as const) {
    const director = new Director(MANIFEST, GROUND, ALL, () => choice);
    director.poke();
    director.step();
    expect(director.shot.clip).toBe(expected);
    if (expected === Clip.Wave || expected === Clip.Look) {
      director.walkTo(800);
      expect(play(director, MANIFEST.frames[expected] - 1)).toEqual(run(expected, upTo(MANIFEST.frames[expected]).slice(1)));
      expect(play(director, 1)).toEqual(["turnR 0"]);
    }
  }
  const right = new Director(MANIFEST, { ...GROUND, start: 200 }, ALL, () => .6);
  right.poke();
  expect(play(right, 2)).toEqual(["turnR 0", "walkR 1"]);
});

it("answers seated pokes with head, toes, standing or a complete stand before walking", () => {
  for (const [choice, expected] of [[0, Clip.SitLookLeft], [0.3, Clip.SitFeet], [0.6, Clip.StandUp], [0.9, Clip.StandUp]] as const) {
    let random = choice;
    const director = new Director(MANIFEST, GROUND, ALL, () => random);
    director.sit(); play(director, 12);
    director.poke();
    expect(play(director, MANIFEST.frames[expected])).toEqual(run(expected, upTo(MANIFEST.frames[expected])));
    expect(director.posture).toBe(choice < .5 ? Posture.Sitting : Posture.Standing);
    if (choice === .9) expect(play(director, 2)).toEqual(["turnL 0", "walkL 1"]);
    if (choice === 0) {
      // Choose a head response, then look right independently.
      let calls = 0;
      const right = new Director(MANIFEST, GROUND, ALL, () => calls++ === 0 ? 0 : .8);
      right.sit(); play(right, 12); right.poke();
      expect(play(right, 1)).toEqual(["sitLookR 0"]);
      random = .9;
      director.poke();
      expect(play(director, 12 + 2)).toEqual([...run(Clip.StandUp, upTo(12)), "turnL 0", "walkL 1"]);
    }
  }
});

it("waits calmly for a requested head or toe clip and then plays it without another poke", () => {
  for (const seated of [false, true]) {
    const waiting = seated ? Clip.SitFeet : Clip.Look;
    let ready = false;
    const director = new Director(MANIFEST, GROUND, clip => ready || clip !== waiting, () => .3);
    if (seated) { director.sit(); play(director, 12); }
    director.poke();
    expect(play(director, 3)).toEqual(run(seated ? Clip.SitIdle : Clip.Idle, [0, 1, 2]));
    expect(director.waits).toBe(true);
    ready = true;
    expect(play(director, MANIFEST.frames[waiting])).toEqual(run(waiting, upTo(MANIFEST.frames[waiting])));
    expect(director.waits).toBe(false);
  }
});

it("uses real playback time for curiosity and alternates rest, greetings and short outings", () => {
  let state = 1337;
  const director = new Director(MANIFEST, GROUND, ALL, () => {
    state = (state * 1664525 + 1013904223) % 4294967296;
    return state / 4294967296;
  });
  const starts = new Map<Clip, number>();
  let seconds = 0, rest = 0;
  while (seconds < 160) {
    const duration = frameStepMs(MANIFEST.fps, director.shot.clip) / 1000;
    if (director.shot.clip === Clip.Idle || director.shot.clip === Clip.SitIdle) rest += duration;
    director.step(duration);
    seconds += duration;
    if (!starts.has(director.shot.clip)) starts.set(director.shot.clip, seconds);
  }
  expect(starts.get(Clip.Look)).toBeGreaterThanOrEqual(4);
  expect(starts.get(Clip.Look)).toBeLessThan(7);
  expect(starts.get(Clip.Wave)).toBeLessThan(60);
  expect(starts.get(Clip.SitDown)).toBeLessThan(24);
  expect(starts.get(Clip.StandUp)).toBeLessThan(50);
  expect(starts.get(Clip.WalkLeft)).toBeLessThan(55);
  expect(starts.has(Clip.SitFeet)).toBe(true);
  expect(rest / seconds).toBeGreaterThan(.5);
  expect(director.x).toBeGreaterThanOrEqual(GROUND.left);
  expect(director.x).toBeLessThanOrEqual(GROUND.right);
});

it("never replaces a requested sit with an outing while its pictures are still loading", () => {
  let arrived = false;
  const director = new Director(MANIFEST, GROUND, clip => arrived || clip !== Clip.SitDown, () => .5);
  director.sit();
  for (let i = 0; i < 240; i++) director.step(1 / 3);
  expect(director.waits).toBe(true);
  expect(director.x).toBe(GROUND.start);
  arrived = true;
  director.step(1 / 3);
  expect(director.shot.clip).toBe(Clip.SitDown);
});

it("keeps resting when the next outing lacks a walking clip and explores once it arrives", () => {
  let arrived = false;
  const director = new Director(MANIFEST, GROUND, clip => arrived || clip !== Clip.WalkLeft, () => .5);
  for (let i = 0; i < 240; i++) director.step(1 / 3);
  expect(director.x).toBe(GROUND.start);
  expect(director.waits).toBe(false);
  arrived = true;
  for (let i = 0; i < 100; i++) director.step(1 / 12);
  expect(director.x).toBeLessThan(GROUND.start);
});

it("stands at his start facing the viewer, and breathes", () => {
  const director = new Director(MANIFEST, GROUND, ALL);
  expect([director.x, director.facing, director.posture, director.shot]).toEqual([500, Facing.Front, Posture.Standing, { clip: Clip.Idle, picture: 0, travel: 0 }]);
  expect(play(director, 40)).toEqual([...run(Clip.Idle, upTo(16)), ...run(Clip.Idle, upTo(16)), ...run(Clip.Idle, upTo(8))]);
  expect([director.x, director.facing, director.posture]).toEqual([500, Facing.Front, Posture.Standing]);
});

it("looks round once four seconds have passed, then again five to nine seconds later", () => {
  // Without sitting clips he stays standing so the look cadence can be observed directly.
  const standingOnly = (clip: Clip): boolean => clip !== Clip.SitDown && clip !== Clip.SitIdle && clip !== Clip.Wave;
  // First look is due at tick 48 (4 s), which is exact end of the third 16-frame idle.
  // Wait is measured after the 20-picture look, then the current idle finishes.
  for (const [random, secondStart] of [[0, 132], [0.5, 164], [0.999, 180]]) {
    if (random === undefined || secondStart === undefined) throw new Error("Malformed look case");
    const director = new Director(MANIFEST, GROUND, standingOnly, () => random);
    const lookStarts: number[] = [];
    for (let tick = 0; tick < 220; tick += 1) {
      director.step();
      if (director.shot.clip === Clip.Look && director.shot.picture === 0) lookStarts.push(tick);
    }
    expect(lookStarts.slice(0, 2), `random ${String(random)}`).toEqual([48, secondStart]);
  }
});

it("sits down automatically after standing idle for sixteen seconds, rests still in sitIdle, and varies independent seated fidgets", () => {
  const director = new Director(MANIFEST, GROUND, ALL, () => 0);
  // Idle/look ticks run until tick >= 192 (16 s), then he sits down (10 frames) and rests calmly in sitIdle (12 frames).
  const shown = play(director, 270);
  const sitStart = shown.indexOf("sitDown 0");
  expect(sitStart).toBeGreaterThanOrEqual(192);
  expect(shown.slice(sitStart, sitStart + 22)).toEqual([...run(Clip.SitDown, upTo(10)), ...run(Clip.SitIdle, upTo(12))]);
  // After the quiet sitIdle rest, he plays an independent seated fidget (sitLookL with random=0) and never repeats it back-to-back.
  const fidgetStart = sitStart + 22;
  expect(shown.slice(fidgetStart, fidgetStart + 16)).toEqual(run(Clip.SitLookLeft, upTo(16)));
  expect([director.posture, director.facing, director.x]).toEqual([Posture.Sitting, Facing.Front, 500]);
});

it("picks varied seated fidgets across all five behaviors without back-to-back repeats, and handles partial arrivals", () => {
  // With no seated fidget clips loaded yet, he stays calmly in sitIdle.
  const baseOnly = new Set<Clip>([Clip.Idle, Clip.SitDown, Clip.StandUp, Clip.SitIdle]);
  const calm = new Director(MANIFEST, GROUND, clip => baseOnly.has(clip), () => 0);
  calm.sit();
  expect(play(calm, 10 + 24)).toEqual([...run(Clip.SitDown, upTo(10)), ...run(Clip.SitIdle, upTo(12)), ...run(Clip.SitIdle, upTo(12))]);
  // With only one fidget clip loaded, he plays that single fidget after resting.
  const oneFidget = new Set<Clip>([...baseOnly, Clip.SitPat]);
  const patter = new Director(MANIFEST, GROUND, clip => oneFidget.has(clip), () => 0);
  patter.sit();
  expect(play(patter, 10 + 12 + 20)).toEqual([...run(Clip.SitDown, upTo(10)), ...run(Clip.SitIdle, upTo(12)), ...run(Clip.SitPat, upTo(20))]);
  // With all five fidgets loaded and a seeded generator, he plays every fidget type with zero back-to-back repeats.
  let state = 1337;
  const next = (): number => { state = (state * 1664525 + 1013904223) % 4294967296; return state / 4294967296; };
  const varied = new Director(MANIFEST, GROUND, ALL, next);
  varied.sit();
  const seen: Clip[] = [];
  const fidgetSet = new Set<Clip>([Clip.SitLookLeft, Clip.SitLookRight, Clip.SitFeet, Clip.SitPat, Clip.SitWave]);
  for (let tick = 0; tick < 1200; tick += 1) {
    varied.step();
    if (fidgetSet.has(varied.shot.clip) && varied.shot.picture === 0) seen.push(varied.shot.clip);
  }
  expect(new Set(seen)).toEqual(fidgetSet);
  for (let index = 1; index < seen.length; index += 1) expect(seen[index]).not.toBe(seen[index - 1]);
});

it("sits and stands on command using dedicated standUp, waves seated on single-tap, and stands cleanly before walking", () => {
  const director = new Director(MANIFEST, GROUND, ALL, () => 0);
  play(director, 5);
  // Standing -> sit() yields idle immediately and plays sitDown then sitIdle.
  director.sit();
  expect(play(director, 10 + 5)).toEqual([...run(Clip.SitDown, upTo(10)), ...run(Clip.SitIdle, upTo(5))]);
  expect(director.posture).toBe(Posture.Sitting);
  // Calling sit() again while already seated does not restart sitIdle.
  director.sit();
  expect(play(director, 3)).toEqual(run(Clip.SitIdle, [5, 6, 7]));
  // toggleSit() stands back up with dedicated standUp clip, then returns to standing idle.
  director.toggleSit();
  expect(play(director, 12 + 4)).toEqual([...run(Clip.StandUp, upTo(12)), ...run(Clip.Idle, upTo(4))]);
  expect(director.posture).toBe(Posture.Standing);
  // stand() while already standing does not stutter idle.
  director.stand();
  expect(play(director, 3)).toEqual(run(Clip.Idle, [4, 5, 6]));
  // toggleSit() while standing sits down again; greet() while seated waves right from his seat.
  director.toggleSit();
  play(director, 10 + 2);
  director.greet();
  expect(play(director, 20)).toEqual(run(Clip.SitWave, upTo(20)));
  expect(director.posture).toBe(Posture.Sitting);
  // Without sitWave arrived yet, greet() while seated stands up then waves standing.
  const noSitWave = new Director(MANIFEST, GROUND, clip => clip !== Clip.SitWave, () => 0);
  noSitWave.sit();
  play(noSitWave, 10 + 2);
  noSitWave.greet();
  expect(play(noSitWave, 12 + 24)).toEqual([...run(Clip.StandUp, upTo(12)), ...run(Clip.Wave, upTo(24))]);
  expect(noSitWave.posture).toBe(Posture.Standing);
  // While seated, walkTo() stands up, turns in 1 frame, and walks right.
  director.walkTo(600);
  expect(play(director, 12 + 1 + 6)).toEqual([
    ...run(Clip.StandUp, upTo(12)),
    ...run(Clip.TurnRight, [0]),
    ...run(Clip.WalkRight, [1, 2, 3, 4, 5, 6]),
  ]);
  expect([director.posture, director.facing]).toEqual([Posture.Standing, Facing.Right]);
});

it("keeps a sit request until sitDown, standUp and sitIdle arrive, and can cancel it with toggleSit", () => {
  const here = new Set<Clip>([Clip.Idle]);
  const director = new Director(MANIFEST, GROUND, clip => here.has(clip), () => 0);
  director.sit();
  expect(play(director, 4)).toEqual(run(Clip.Idle, upTo(4)));
  expect(director.waits).toBe(true);
  // Toggling while waiting cancels the pending sit request immediately.
  director.toggleSit();
  expect(director.waits).toBe(false);
  expect(play(director, 12)).toEqual(run(Clip.Idle, upTo(12)));
  // Requesting sit again waits until sitDown, standUp and sitIdle all arrive, then sits at once.
  director.sit();
  play(director, 3);
  expect(director.waits).toBe(true);
  here.add(Clip.SitDown);
  play(director, 3);
  expect(director.waits).toBe(true);
  here.add(Clip.StandUp);
  play(director, 3);
  expect(director.waits).toBe(true);
  here.add(Clip.SitIdle);
  expect(play(director, 10)).toEqual(run(Clip.SitDown, upTo(10)));
  expect([director.waits, director.posture]).toEqual([false, Posture.Sitting]);
});

it("waves once when greeted, whole, and goes back to breathing where he stood", () => {
  const director = new Director(MANIFEST, GROUND, ALL);
  play(director, 5);
  director.greet();
  // The idle gives way at once: the very next picture is the wave's first.
  expect(play(director, 24)).toEqual(run(Clip.Wave, upTo(24)));
  expect(play(director, 20)).toEqual([...run(Clip.Idle, upTo(16)), ...run(Clip.Idle, upTo(4))]);
  expect([director.x, director.facing]).toEqual([500, Facing.Front]);
});

it("finishes a wave before answering another tap, and waves again only if greeted again", () => {
  const director = new Director(MANIFEST, GROUND, ALL);
  director.greet();
  play(director, 10);
  director.greet();
  expect(play(director, 14)).toEqual(run(Clip.Wave, upTo(24).slice(10)));
  expect(play(director, 24)).toEqual(run(Clip.Wave, upTo(24)));
  expect(play(director, 3)).toEqual(run(Clip.Idle, upTo(3)));
});

it("turns in one frame, walks in half cycles that end legs together, stops under the tap and turns back", () => {
  const director = new Director(MANIFEST, GROUND, ALL);
  director.walkTo(600);
  // 100 pixels away. Four half cycles carry him 90.288; the 9.712 left is under half of
  // a half cycle, so a fifth would overshoot and he stops.
  const shown = play(director, 1 + 24 + 1);
  expect(shown).toEqual([
    ...run(Clip.TurnRight, [0]),
    ...run(Clip.WalkRight, [1, 2, 3, 4, 5, 6]), ...run(Clip.WalkRight, [7, 8, 9, 10, 11, 0]),
    ...run(Clip.WalkRight, [1, 2, 3, 4, 5, 6]), ...run(Clip.WalkRight, [7, 8, 9, 10, 11, 0]),
    ...run(Clip.StopRight, [0]),
  ]);
  expect(director.x).toBeCloseTo(500 + 4 * HALF, 9);
  expect(director.facing).toBe(Facing.Front);
  expect(play(director, 16)).toEqual(run(Clip.Idle, upTo(16)));
});

it("moves him by each picture's own distance, so his planted foot stays put", () => {
  const director = new Director(MANIFEST, GROUND, ALL);
  director.walkTo(900);
  play(director, 1);
  expect(director.facing).toBe(Facing.Right);
  const moved: number[] = [];
  for (let tick = 0; tick < 12; tick += 1) {
    const before = director.x;
    director.step();
    expect(director.shot.travel).toBeCloseTo(director.x - before, 9);
    moved.push(Number((director.x - before).toFixed(9)));
  }
  expect(moved).toEqual([...ADVANCE, ...ADVANCE].map(distance => Number((100 * distance).toFixed(9))));
});

it("walks left the same way, mirrored", () => {
  const director = new Director(MANIFEST, GROUND, ALL);
  director.walkTo(450);
  // 50 pixels: two half cycles carry him 45.144, and 4.856 is left.
  expect(play(director, 1 + 12 + 1)).toEqual([
    ...run(Clip.TurnLeft, [0]),
    ...run(Clip.WalkLeft, [1, 2, 3, 4, 5, 6]), ...run(Clip.WalkLeft, [7, 8, 9, 10, 11, 0]),
    ...run(Clip.StopLeft, [0]),
  ]);
  expect(director.x).toBeCloseTo(500 - 2 * HALF, 9);
});

it("stays where he is for a tap under his own feet, and inside his strip for a tap beyond it", () => {
  const near = new Director(MANIFEST, GROUND, ALL);
  play(near, 5);
  near.walkTo(500 + HALF / 2 - 0.01);
  // The idle gives way and starts again; he does not turn.
  expect(play(near, 16)).toEqual(run(Clip.Idle, upTo(16)));
  expect(near.x).toBe(500);
  const step = new Director(MANIFEST, GROUND, ALL);
  step.walkTo(500 + HALF / 2 + 0.01);
  expect(play(step, 2)).toEqual([...run(Clip.TurnRight, [0]), "walkR 1"]);
  for (const [tap, edge] of [[1e9, 900], [-1e9, 100]]) {
    if (tap === undefined || edge === undefined) throw new Error("Malformed edge case");
    const director = new Director(MANIFEST, GROUND, ALL);
    director.walkTo(tap);
    play(director, 400);
    expect(director.facing).toBe(Facing.Front);
    expect(Math.abs(director.x - edge)).toBeLessThan(HALF / 2);
  }
});

it("finishes his step before reversing, sweeping cleanly through front with no extra idle pause", () => {
  const director = new Director(MANIFEST, GROUND, ALL);
  director.walkTo(900);
  play(director, 1 + 3);
  director.walkTo(100);
  expect(play(director, 3 + 1 + 1 + 3)).toEqual([
    ...run(Clip.WalkRight, [4, 5, 6]),
    ...run(Clip.StopRight, [0]),
    ...run(Clip.TurnLeft, [0]),
    ...run(Clip.WalkLeft, [1, 2, 3]),
  ]);
  expect(director.facing).toBe(Facing.Left);
});

it("advances smoothly during curved walking turns and skips an extra walk step on short taps", () => {
  const curved: Manifest = {
    ...MANIFEST,
    turnAdvance: [0.05, 0.1],
    stopAdvance: [0.06, 0.04],
    frames: { ...MANIFEST.frames, turnR: 2, turnL: 2, stopR: 2, stopL: 2 },
  };
  // Target 25 px right: turnR covers 15 px, leaving 10 px (< stopDist 10 + reach 11.286), so stopR curves directly onto 525.
  const short = new Director(curved, GROUND, ALL);
  short.walkTo(525);
  expect(play(short, 4)).toEqual([...run(Clip.TurnRight, [0, 1]), ...run(Clip.StopRight, [0, 1])]);
  expect(short.x).toBeCloseTo(525, 9);
  expect(short.facing).toBe(Facing.Front);
  // Walking left and reversing on a tap behind him finishes his step, stops left, and turns right.
  const reverse = new Director(curved, GROUND, ALL);
  reverse.walkTo(400);
  play(reverse, 2 + 3);
  reverse.walkTo(520);
  expect(play(reverse, 3 + 2 + 2)).toEqual([
    ...run(Clip.WalkLeft, [4, 5, 6]),
    ...run(Clip.StopLeft, [0, 1]),
    ...run(Clip.TurnRight, [0, 1]),
  ]);
  expect(reverse.facing).toBe(Facing.Right);
});

it("finishes his step before sitting when asked to sit mid-walk", () => {
  const director = new Director(MANIFEST, GROUND, ALL);
  director.walkTo(900);
  play(director, 1 + 2);
  director.sit();
  expect(play(director, 4 + 1 + 10)).toEqual([
    ...run(Clip.WalkRight, [3, 4, 5, 6]),
    ...run(Clip.StopRight, [0]),
    ...run(Clip.SitDown, upTo(10)),
  ]);
  expect([director.facing, director.posture]).toEqual([Facing.Front, Posture.Sitting]);
});

it("stops walking to wave when greeted on the way, and does not set off again", () => {
  const director = new Director(MANIFEST, GROUND, ALL);
  director.walkTo(900);
  play(director, 1 + 8);
  director.greet();
  expect(play(director, 4 + 1 + 24)).toEqual([
    ...run(Clip.WalkRight, [9, 10, 11, 0]),
    ...run(Clip.StopRight, [0]),
    ...run(Clip.Wave, upTo(24)),
  ]);
  const stopped = director.x;
  expect(stopped).toBeCloseTo(500 + 2 * HALF, 9);
  expect(play(director, 32)).toEqual([...run(Clip.Idle, upTo(16)), ...run(Clip.Idle, upTo(16))]);
  expect(director.x).toBe(stopped);
});

it("keeps to his pictures, his strip and his order whatever is tapped", () => {
  // A small generator, so the taps differ from seed to seed and repeat exactly.
  for (let seed = 1; seed <= 40; seed += 1) {
    let state = seed * 2654435761 % 4294967296;
    const next = (): number => { state = (state * 1664525 + 1013904223) % 4294967296; return state / 4294967296; };
    const director = new Director(MANIFEST, GROUND, ALL, next);
    let previous: Shot = director.shot;
    let facing = director.facing;
    for (let tick = 0; tick < 600; tick += 1) {
      const chance = next();
      if (chance < 0.015) director.greet();
      else if (chance < 0.03) director.toggleSit();
      else if (chance < 0.06) director.walkTo(-200 + 1400 * next());
      const before = director.x;
      director.step();
      const shot = director.shot;
      expect(shot.picture).toBeGreaterThanOrEqual(0);
      expect(shot.picture).toBeLessThan(MANIFEST.frames[shot.clip]);
      expect(director.x).toBeGreaterThan(GROUND.left - HALF);
      expect(director.x).toBeLessThan(GROUND.right + HALF);
      const walking = shot.clip === Clip.WalkRight || shot.clip === Clip.WalkLeft;
      // He moves only on a walk picture, and only the way he faces.
      if (!walking) expect(director.x).toBe(before);
      if (shot.clip === Clip.WalkRight) expect([director.facing, director.x > before]).toEqual([Facing.Right, true]);
      if (shot.clip === Clip.WalkLeft) expect([director.facing, director.x < before]).toEqual([Facing.Left, true]);
      // A walk picture follows the one before it in its cycle, or starts the cycle after a turn.
      if (walking && previous.clip === shot.clip) expect(shot.picture).toBe((previous.picture + 1) % 12);
      if (walking && previous.clip !== shot.clip) expect([previous.clip, shot.picture]).toEqual([shot.clip === Clip.WalkRight ? Clip.TurnRight : Clip.TurnLeft, 1]);
      // He waves, looks, and sits only facing the viewer, and never swaps sides without facing the viewer between.
      if ([Clip.Wave, Clip.Look, Clip.SitDown, Clip.StandUp, Clip.SitIdle, Clip.SitLookLeft, Clip.SitLookRight, Clip.SitFeet, Clip.SitPat, Clip.SitWave].includes(shot.clip)) expect(director.facing).toBe(Facing.Front);
      if (director.facing !== facing) expect([director.facing, facing]).toContain(Facing.Front);
      // A wave, once begun, plays to its end.
      if (previous.clip === Clip.Wave && previous.picture < 23) expect([shot.clip, shot.picture]).toEqual([Clip.Wave, previous.picture + 1]);
      previous = shot;
      facing = director.facing;
    }
  }
});

it("keeps a tap on him until his wave has arrived, breathing meanwhile, and then waves at once and once", () => {
  const here = new Set<Clip>([Clip.Idle]);
  const director = new Director(MANIFEST, GROUND, clip => here.has(clip));
  play(director, 5);
  director.greet();
  expect(director.waits).toBe(false);
  // The idle gives way, and for want of the wave another starts, and another: the tap is kept.
  expect(play(director, 20)).toEqual([...run(Clip.Idle, upTo(16)), ...run(Clip.Idle, upTo(4))]);
  expect(director.waits).toBe(true);
  here.add(Clip.Wave);
  // The wave is here: the very next picture is its first, and the idle is not played out.
  expect(play(director, 24)).toEqual(run(Clip.Wave, upTo(24)));
  expect(director.waits).toBe(false);
  expect(play(director, 20)).toEqual([...run(Clip.Idle, upTo(16)), ...run(Clip.Idle, upTo(4))]);
});

it("keeps a tap on the ground until the turn, walk and stop that way have arrived", () => {
  for (const missing of [Clip.TurnRight, Clip.WalkRight, Clip.StopRight]) {
    const here = new Set<Clip>(Object.values(Clip).filter(clip => clip !== missing));
    const director = new Director(MANIFEST, GROUND, clip => here.has(clip));
    director.walkTo(600);
    expect(play(director, 18), missing).toEqual([...run(Clip.Idle, upTo(16)), ...run(Clip.Idle, upTo(2))]);
    expect([director.waits, director.x, director.facing], missing).toEqual([true, 500, Facing.Front]);
    here.add(missing);
    expect(play(director, 1 + 6), missing).toEqual([...run(Clip.TurnRight, [0]), ...run(Clip.WalkRight, [1, 2, 3, 4, 5, 6])]);
    expect([director.waits, director.facing], missing).toEqual([false, Facing.Right]);
    expect(director.x).toBeCloseTo(500 + HALF, 9);
  }
});

it("answers a newer tap he has the pictures for in place of a kept one", () => {
  const here = new Set<Clip>([Clip.Idle, Clip.Wave, Clip.TurnLeft, Clip.WalkLeft, Clip.StopLeft]);
  const walker = new Director(MANIFEST, GROUND, clip => here.has(clip));
  walker.walkTo(600);
  play(walker, 3);
  expect(walker.waits).toBe(true);
  // The left walk is here: a tap that way replaces the kept one, and he goes.
  walker.walkTo(450);
  expect(play(walker, 2)).toEqual([...run(Clip.TurnLeft, [0]), "walkL 1"]);
  expect(walker.waits).toBe(false);
  const greeter = new Director(MANIFEST, GROUND, clip => here.has(clip));
  greeter.walkTo(600);
  play(greeter, 3);
  // A tap on him drops the walk he was kept from, and the wave is here.
  greeter.greet();
  expect(play(greeter, 24)).toEqual(run(Clip.Wave, upTo(24)));
  expect(play(greeter, 16)).toEqual(run(Clip.Idle, upTo(16)));
  expect([greeter.waits, greeter.x]).toEqual([false, 500]);
});

it("does not look round until his look has arrived, and then does at his next idle's end", () => {
  const here = new Set<Clip>(Object.values(Clip).filter(clip => clip !== Clip.Look && clip !== Clip.SitDown && clip !== Clip.SitIdle));
  const director = new Director(MANIFEST, GROUND, clip => here.has(clip), () => 0);
  // The look falls due at tick 48. Without its pictures he goes on idling, and keeps no tap.
  expect(play(director, 72)).toEqual(Array.from({ length: 72 }, (_, tick) => `idle ${String(tick % 16)}`));
  expect(director.waits).toBe(false);
  here.add(Clip.Look);
  // He is eight pictures into an idle, which he finishes; then he looks (20 pictures).
  expect(play(director, 8 + 20)).toEqual([...run(Clip.Idle, upTo(16).slice(8)), ...run(Clip.Look, upTo(20))]);
  // The look ends at tick 100; five seconds of rest end at 160. After
  // four idle cycles he gives a small greeting instead of another head turn.
  expect(play(director, 4 * 16 + 24).slice(-25)).toEqual(["idle 15", ...run(Clip.Wave, upTo(24))]);
});

it("never shows a picture that has not arrived, whatever is tapped and whenever his clips arrive", () => {
  for (let seed = 1; seed <= 40; seed += 1) {
    let state = seed * 2246822519 % 4294967296;
    const next = (): number => { state = (state * 1664525 + 1013904223) % 4294967296; return state / 4294967296; };
    const coming = Object.values(Clip).filter(clip => clip !== Clip.Idle);
    const here = new Set<Clip>([Clip.Idle]);
    const director = new Director(MANIFEST, GROUND, clip => here.has(clip), next);
    let played = 0;
    for (let tick = 0; tick < 1800; tick += 1) {
      const chance = next();
      if (chance < 0.015) director.greet();
      else if (chance < 0.03) director.toggleSit();
      else if (chance < 0.06) director.walkTo(-200 + 1400 * next());
      // A clip arrives about once in thirty-three ticks, in an order the seed chooses.
      if (next() < 0.03) for (const clip of coming.splice(Math.floor(next() * coming.length), 1)) here.add(clip);
      const before = director.x;
      director.step();
      expect(here.has(director.shot.clip), `seed ${String(seed)} tick ${String(tick)} ${director.shot.clip}`).toBe(true);
      expect(director.shot.picture).toBeLessThan(MANIFEST.frames[director.shot.clip]);
      // He keeps a tap only while some clip is still on its way, and stands where he is facing the viewer while he does.
      if (director.waits) {
        expect([coming.length > 0, director.x === before, director.facing]).toEqual([true, true, Facing.Front]);
        expect([Clip.Idle, Clip.Look]).toContain(director.shot.clip);
      }
      if (director.shot.clip !== Clip.Idle) played += 1;
    }
    // The run is long enough that every clip arrived, and he did more than breathe.
    expect(coming, `seed ${String(seed)}`).toEqual([]);
    expect(played).toBeGreaterThan(50);
  }
});

it("refuses a place that is not a number, a random source out of range and a manifest with nothing to show", () => {
  const director = new Director(MANIFEST, GROUND, ALL);
  for (const x of [Number.NaN, Number.POSITIVE_INFINITY, Number.NEGATIVE_INFINITY]) expect(() => { director.walkTo(x); }).toThrow("FAIRY_BEAR_TARGET");
  for (const random of [-0.1, 1, Number.NaN, Number.POSITIVE_INFINITY]) {
    const looking = new Director(MANIFEST, GROUND, ALL, () => random);
    play(looking, 48);
    expect(() => { looking.step(); }, String(random)).toThrow("FAIRY_BEAR_RANDOM");
  }
  const still = new Director({ ...MANIFEST, frames: { ...MANIFEST.frames, idle: 0 } }, GROUND, ALL);
  expect(() => { still.step(); }).toThrow("FAIRY_BEAR_PLAN");
  // Twelve walk pictures with six distances: the manifest decoder refuses this, and so does he.
  expect(() => new Director({ ...MANIFEST, walkAdvance: ADVANCE.slice(0, 5) }, GROUND, ALL)).toThrow("FAIRY_BEAR_STRIDE: The walk holds no picture 5.");
});

it("grabs the balloon while walking, carries through turns and idle without sitting, and releases cleanly", () => {
  // Refuses grab when facing front, seated, or missing carry clips.
  const missing = new Director(MANIFEST, GROUND, clip => clip !== Clip.CarryIdle);
  expect(missing.canCarry).toBe(false);
  missing.walkTo(800);
  play(missing, 2);
  expect(missing.grabBalloon()).toBe(false);

  const director = new Director(MANIFEST, GROUND, ALL, () => 0.9);
  expect(director.canCarry).toBe(true);
  expect(director.grabBalloon()).toBe(false); // facing front
  director.releaseBalloon(); // no-op when not carrying or grabbing

  // Walk right, pause to grab, attach at frame 5, then resume route in carryWalkR -> carryStopR -> carryIdle.
  director.walkTo(700);
  play(director, 2); // turnR 0, walkR 1
  expect(director.grabBalloon()).toBe(true);
  expect(director.grabBalloon()).toBe(false); // already grabbing
  expect(director.grabbing).toBe(true);
  expect(director.carrying).toBe(false);
  play(director, 5); // grabR 0..4
  expect(director.carrying).toBe(false);
  director.step(); // grabR 5 (contact frame)
  expect([director.shot.clip, director.shot.picture, director.carrying]).toEqual([Clip.GrabRight, 5, true]);
  expect(director.grabBalloon()).toBe(false); // already carrying
  play(director, 2); // grabR 6..7
  expect([director.grabbing, director.carrying]).toEqual([false, true]);
  const resume = play(director, 60);
  expect(resume.some(entry => entry.startsWith("carryWalkR "))).toBe(true);
  expect(resume.some(entry => entry.startsWith("carryStopR "))).toBe(true);
  expect(resume.some(entry => entry.startsWith("carryIdle "))).toBe(true);

  // Autonomous sit time passes while carrying without sitting; poking walks playfully instead of sitting.
  for (let i = 0; i < 200; i++) {
    director.step(1 / 3);
    expect(director.posture).toBe(Posture.Standing);
    expect(director.carrying).toBe(true);
  }
  const beforePoke = director.x;
  director.poke();
  const afterPoke = play(director, 24);
  expect(afterPoke.some(entry => entry.startsWith("carryTurnL ") || entry.startsWith("carryWalkL "))).toBe(true);
  expect(director.x).toBeLessThan(beforePoke);
  expect(director.posture).toBe(Posture.Standing);
  // Poking while carrying on the left half walks back right.
  director.walkTo(200);
  play(director, 60);
  const leftX = director.x;
  director.poke();
  play(director, 24);
  expect(director.x).toBeGreaterThan(leftX);

  // Stop at front, then release plays carryRelease cleanly.
  play(director, 40);
  expect(director.facing).toBe(Facing.Front);
  director.releaseBalloon();
  expect(director.carrying).toBe(false);
  expect(play(director, 8)).toEqual(run(Clip.CarryRelease, upTo(8)));

  // Releasing mid-grab cancels before contact without attaching.
  director.walkTo(200);
  play(director, 2);
  expect(director.grabBalloon()).toBe(true);
  play(director, 3); // grabL 0..2
  director.releaseBalloon();
  play(director, 5); // grabL 3..7
  expect([director.grabbing, director.carrying]).toEqual([false, false]);

  // Releasing while walking drops carry immediately; explicit sit/greet also release safely first.
  director.walkTo(800);
  play(director, 2);
  expect(director.grabBalloon()).toBe(true);
  play(director, 8);
  expect(director.carrying).toBe(true);
  director.releaseBalloon();
  expect(director.carrying).toBe(false);
  director.walkTo(200);
  play(director, 12);
  expect(director.grabBalloon()).toBe(true);
  play(director, 8);
  expect(director.carrying).toBe(true);
  director.sit();
  expect(director.carrying).toBe(false);
  play(director, 20);
  expect(director.posture).toBe(Posture.Sitting);
  expect(director.grabBalloon()).toBe(false); // seated
  director.walkTo(800);
  play(director, 14);
  expect(director.grabBalloon()).toBe(true);
  play(director, 8);
  director.greet();
  expect(director.carrying).toBe(false);
  play(director, 30);

  // Grabs during a turn before stop begins.
  director.walkTo(director.x + 25);
  director.step(); // turnR (facing Right)
  expect([director.shot.clip, director.facing]).toEqual([Clip.TurnRight, Facing.Right]);
  expect(director.grabBalloon()).toBe(true);
  play(director, 8);
  expect(director.carrying).toBe(true);
});

it("grabs during real-manifest stopR/stopL without replaying consumed stop travel", () => {
  const realManifest = decodeManifest(JSON.parse(readFileSync(new URL("../static/bear/sprites.json", import.meta.url), "utf8")));
  for (const [target, stopClip, carryStopClip] of [
    [900, Clip.StopRight, Clip.CarryStopRight],
    [400, Clip.StopLeft, Clip.CarryStopLeft],
  ] as const) {
    const baseline = new Director(realManifest, REAL_GROUND, ALL, () => 0.9);
    baseline.walkTo(target);
    play(baseline, 140);
    const expectedX = baseline.x;

    // Grab mid-stop (picture 10 of 12): finishes only remaining frame 11 so final x matches baseline exactly.
    const partial = new Director(realManifest, REAL_GROUND, ALL, () => 0.9);
    partial.walkTo(target);
    while (!(partial.shot.clip === stopClip && partial.shot.picture === 10)) partial.step();
    expect(partial.grabBalloon()).toBe(true);
    const afterPartial = play(partial, 25);
    expect(afterPartial.filter(entry => entry.startsWith(`${carryStopClip} `))).toEqual([`${carryStopClip} 11`]);
    expect(partial.carrying).toBe(true);
    expect(partial.facing).toBe(Facing.Front);
    expect(partial.x).toBeCloseTo(expectedX, 6);

    // Grab on final stop picture (picture 11 of 12): zero remaining stop frames, enters carryIdle directly at exact x.
    const finalFrame = new Director(realManifest, REAL_GROUND, ALL, () => 0.9);
    finalFrame.walkTo(target);
    while (!(finalFrame.shot.clip === stopClip && finalFrame.shot.picture === 11)) finalFrame.step();
    expect(finalFrame.grabBalloon()).toBe(true);
    const afterFinal = play(finalFrame, 12);
    expect(afterFinal.some(entry => entry.startsWith(`${carryStopClip} `))).toBe(false);
    expect(afterFinal.some(entry => entry.startsWith("carryIdle "))).toBe(true);
    expect(finalFrame.x).toBeCloseTo(expectedX, 6);

    // Cancelling mid-grab (releaseBalloon) still consumes only remaining bare stop frame so x matches baseline exactly.
    const cancelled = new Director(realManifest, REAL_GROUND, ALL, () => 0.9);
    cancelled.walkTo(target);
    while (!(cancelled.shot.clip === stopClip && cancelled.shot.picture === 10)) cancelled.step();
    expect(cancelled.grabBalloon()).toBe(true);
    cancelled.step();
    cancelled.releaseBalloon();
    const afterCancel = play(cancelled, 25);
    expect(afterCancel.filter(entry => entry.startsWith(`${stopClip} `))).toEqual([`${stopClip} 11`]);
    expect(cancelled.carrying).toBe(false);
    expect(cancelled.x).toBeCloseTo(expectedX, 6);
  }
});

it("attaches a dragged balloon across standing, walking, stopping, grabbing, seated, and standUp states", () => {
  const missing = new Director(MANIFEST, GROUND, clip => clip !== Clip.CarryIdle);
  expect(missing.attachBalloon()).toBe(false);

  // Standing front idle switches immediately to carryIdle and is idempotent.
  const standing = new Director(MANIFEST, GROUND, ALL, () => 0.9);
  expect(standing.attachBalloon()).toBe(true);
  expect([standing.carrying, standing.shot.clip, standing.shot.picture]).toEqual([true, Clip.CarryIdle, 0]);
  expect(standing.attachBalloon()).toBe(true);

  // Walking bare clips swap frame-aligned to carry clips with identical travel.
  const walking = new Director(MANIFEST, GROUND, ALL, () => 0.9);
  walking.walkTo(650);
  play(walking, 2); // turnR 0, walkR 1
  expect(walking.shot.clip).toBe(Clip.WalkRight);
  expect(walking.attachBalloon()).toBe(true);
  expect([walking.carrying, walking.shot.clip, walking.facing]).toEqual([true, Clip.CarryWalkRight, Facing.Right]);
  const walked = play(walking, 60);
  expect(walked.some(entry => entry.startsWith("carryStopR "))).toBe(true);
  expect(walked.some(entry => entry.startsWith("carryIdle "))).toBe(true);

  // Mid-stop facing front swaps remaining stop frames cleanly.
  const stopping = new Director(MANIFEST, GROUND, ALL, () => 0.9);
  stopping.walkTo(650);
  while (stopping.shot.clip !== Clip.StopRight) stopping.step();
  expect(stopping.facing).toBe(Facing.Front);
  expect(stopping.attachBalloon()).toBe(true);
  expect(stopping.shot.clip).toBe(Clip.CarryStopRight);

  // Mid-grab keeps GrabRight facing right and marks carrying immediately.
  const grabbing = new Director(MANIFEST, GROUND, ALL, () => 0.9);
  grabbing.walkTo(800);
  play(grabbing, 2);
  expect(grabbing.grabBalloon()).toBe(true);
  grabbing.step();
  expect(grabbing.attachBalloon()).toBe(true);
  expect([grabbing.carrying, grabbing.grabbing, grabbing.shot.clip]).toEqual([true, false, Clip.GrabRight]);

  // Seated bear stands up into carryIdle while staying carrying=true throughout.
  const seated = new Director(MANIFEST, GROUND, ALL, () => 0.9);
  seated.sit();
  play(seated, 12);
  expect(seated.posture).toBe(Posture.Sitting);
  expect(seated.attachBalloon()).toBe(true);
  expect(seated.carrying).toBe(true);
  const stood = play(seated, 20);
  expect(stood.some(entry => entry.startsWith("standUp "))).toBe(true);
  expect(stood.some(entry => entry.startsWith("carryIdle "))).toBe(true);
  expect(seated.posture).toBe(Posture.Standing);
  expect(seated.carrying).toBe(true);

  // Mid-standUp keeps finishing StandUp without popping, then enters carryIdle.
  const rising = new Director(MANIFEST, GROUND, ALL, () => 0.9);
  rising.sit();
  play(rising, 12);
  rising.stand();
  rising.step();
  expect(rising.shot.clip).toBe(Clip.StandUp);
  expect(rising.attachBalloon()).toBe(true);
  expect(rising.shot.clip).toBe(Clip.StandUp);
  const afterRise = play(rising, 20);
  expect(afterRise.some(entry => entry.startsWith("carryIdle "))).toBe(true);
});
