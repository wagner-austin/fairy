/** What the bear does: every action played whole, in order, with the studio's own distances. */
import { expect, it } from "vitest";

import { Director, Facing } from "../src/bear/director.js";
import { Clip } from "../src/bear/manifest.js";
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
  frames: { idle: 16, look: 16, wave: 24, turnR: 2, turnL: 2, walkR: 12, walkL: 12 },
};
// A bear 100 pixels tall, so a distance in bear heights reads as a percentage.
const GROUND: Ground = { start: 500, left: 100, right: 900, bearHeight: 100 };
/** The ground one half cycle of the walk covers: the six distances above, added by hand, times 100. */
const HALF = 22.572;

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

it("stands at his start facing the viewer, and breathes", () => {
  const director = new Director(MANIFEST, GROUND);
  expect([director.x, director.facing, director.shot]).toEqual([500, Facing.Front, { clip: Clip.Idle, picture: 0, travel: 0 }]);
  expect(play(director, 40)).toEqual([...run(Clip.Idle, upTo(16)), ...run(Clip.Idle, upTo(16)), ...run(Clip.Idle, upTo(8))]);
  expect([director.x, director.facing]).toEqual([500, Facing.Front]);
});

it("looks round once seven seconds have passed, then again nine to fifteen seconds later", () => {
  // He decides at the end of each 16 picture breath. Seven seconds is 84 ticks, so the
  // first look is the breath starting at tick 96, the seventh.
  for (const [random, second] of [[0, 13], [0.5, 15], [0.999, 18]]) {
    if (random === undefined || second === undefined) throw new Error("Malformed look case");
    // The wait counts from tick 96: 108, 144 and 180 ticks, so he may look from tick 204,
    // 240 and 276, and does at the next breath's end: ticks 208, 240 and 288.
    const director = new Director(MANIFEST, GROUND, () => random);
    const clips: string[] = [];
    for (let breath = 0; breath < 20; breath += 1) {
      const shown = play(director, 16);
      const clip = director.shot.clip;
      expect(shown).toEqual(run(clip, upTo(16)));
      clips.push(clip);
    }
    const looks = clips.flatMap((clip, breath) => clip === Clip.Look ? [breath] : []);
    expect(looks.slice(0, 2), `random ${String(random)}`).toEqual([6, second]);
  }
});

it("waves once when greeted, whole, and goes back to breathing where he stood", () => {
  const director = new Director(MANIFEST, GROUND);
  play(director, 5);
  director.greet();
  // The breath gives way at once: the very next picture is the wave's first.
  expect(play(director, 24)).toEqual(run(Clip.Wave, upTo(24)));
  expect(play(director, 20)).toEqual([...run(Clip.Idle, upTo(16)), ...run(Clip.Idle, upTo(4))]);
  expect([director.x, director.facing]).toEqual([500, Facing.Front]);
});

it("finishes a wave before answering another tap, and waves again only if greeted again", () => {
  const director = new Director(MANIFEST, GROUND);
  director.greet();
  play(director, 10);
  director.greet();
  expect(play(director, 14)).toEqual(run(Clip.Wave, upTo(24).slice(10)));
  expect(play(director, 24)).toEqual(run(Clip.Wave, upTo(24)));
  expect(play(director, 3)).toEqual(run(Clip.Idle, upTo(3)));
});

it("turns, walks in half cycles that end legs together, stops under the tap and turns back", () => {
  const director = new Director(MANIFEST, GROUND);
  director.walkTo(600);
  // 100 pixels away. Four half cycles carry him 90.288; the 9.712 left is under half of
  // a half cycle, so a fifth would overshoot and he stops.
  const shown = play(director, 2 + 24 + 3);
  expect(shown).toEqual([
    ...run(Clip.TurnRight, [0, 1]),
    ...run(Clip.WalkRight, [1, 2, 3, 4, 5, 6]), ...run(Clip.WalkRight, [7, 8, 9, 10, 11, 0]),
    ...run(Clip.WalkRight, [1, 2, 3, 4, 5, 6]), ...run(Clip.WalkRight, [7, 8, 9, 10, 11, 0]),
    ...run(Clip.TurnRight, [1, 0]), "idle 0",
  ]);
  expect(director.x).toBeCloseTo(500 + 4 * HALF, 9);
  expect(director.facing).toBe(Facing.Front);
  expect(play(director, 16)).toEqual(run(Clip.Idle, upTo(16)));
});

it("moves him by each picture's own distance, so his planted foot stays put", () => {
  const director = new Director(MANIFEST, GROUND);
  director.walkTo(900);
  play(director, 2);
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
  const director = new Director(MANIFEST, GROUND);
  director.walkTo(450);
  // 50 pixels: two half cycles carry him 45.144, and 4.856 is left.
  expect(play(director, 2 + 12 + 3)).toEqual([
    ...run(Clip.TurnLeft, [0, 1]),
    ...run(Clip.WalkLeft, [1, 2, 3, 4, 5, 6]), ...run(Clip.WalkLeft, [7, 8, 9, 10, 11, 0]),
    ...run(Clip.TurnLeft, [1, 0]), "idle 0",
  ]);
  expect(director.x).toBeCloseTo(500 - 2 * HALF, 9);
});

it("stays where he is for a tap under his own feet, and inside his strip for a tap beyond it", () => {
  const near = new Director(MANIFEST, GROUND);
  play(near, 5);
  near.walkTo(500 + HALF / 2 - 0.01);
  // The breath gives way and starts again; he does not turn.
  expect(play(near, 16)).toEqual(run(Clip.Idle, upTo(16)));
  expect(near.x).toBe(500);
  const step = new Director(MANIFEST, GROUND);
  step.walkTo(500 + HALF / 2 + 0.01);
  expect(play(step, 3)).toEqual([...run(Clip.TurnRight, [0, 1]), "walkR 1"]);
  for (const [tap, edge] of [[1e9, 900], [-1e9, 100]]) {
    if (tap === undefined || edge === undefined) throw new Error("Malformed edge case");
    const director = new Director(MANIFEST, GROUND);
    director.walkTo(tap);
    play(director, 400);
    expect(director.facing).toBe(Facing.Front);
    expect(Math.abs(director.x - edge)).toBeLessThan(HALF / 2);
  }
});

it("finishes his step before changing his mind, and goes by way of facing the viewer", () => {
  const director = new Director(MANIFEST, GROUND);
  director.walkTo(900);
  play(director, 2 + 3);
  director.walkTo(100);
  expect(play(director, 3 + 3 + 2 + 3)).toEqual([
    ...run(Clip.WalkRight, [4, 5, 6]),
    ...run(Clip.TurnRight, [1, 0]), "idle 0",
    ...run(Clip.TurnLeft, [0, 1]),
    ...run(Clip.WalkLeft, [1, 2, 3]),
  ]);
  expect(director.facing).toBe(Facing.Left);
});

it("stops walking to wave when greeted on the way, and does not set off again", () => {
  const director = new Director(MANIFEST, GROUND);
  director.walkTo(900);
  play(director, 2 + 8);
  director.greet();
  expect(play(director, 4 + 3 + 24)).toEqual([
    ...run(Clip.WalkRight, [9, 10, 11, 0]),
    ...run(Clip.TurnRight, [1, 0]), "idle 0",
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
    const director = new Director(MANIFEST, GROUND, next);
    let previous: Shot = director.shot;
    let facing = director.facing;
    for (let tick = 0; tick < 600; tick += 1) {
      const chance = next();
      if (chance < 0.02) director.greet();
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
      // He waves and breathes only facing the viewer, and never swaps sides without facing the viewer between.
      if (shot.clip === Clip.Wave || shot.clip === Clip.Look) expect(director.facing).toBe(Facing.Front);
      if (director.facing !== facing) expect([director.facing, facing]).toContain(Facing.Front);
      // A wave, once begun, plays to its end.
      if (previous.clip === Clip.Wave && previous.picture < 23) expect([shot.clip, shot.picture]).toEqual([Clip.Wave, previous.picture + 1]);
      previous = shot;
      facing = director.facing;
    }
  }
});

it("refuses a place that is not a number, a random source out of range and a manifest with nothing to show", () => {
  const director = new Director(MANIFEST, GROUND);
  for (const x of [Number.NaN, Number.POSITIVE_INFINITY, Number.NEGATIVE_INFINITY]) expect(() => { director.walkTo(x); }).toThrow("FAIRY_BEAR_TARGET");
  for (const random of [-0.1, 1, Number.NaN, Number.POSITIVE_INFINITY]) {
    const looking = new Director(MANIFEST, GROUND, () => random);
    play(looking, 96);
    expect(() => { looking.step(); }, String(random)).toThrow("FAIRY_BEAR_RANDOM");
  }
  const still = new Director({ ...MANIFEST, frames: { ...MANIFEST.frames, idle: 0 } }, GROUND);
  expect(() => { still.step(); }).toThrow("FAIRY_BEAR_PLAN");
  // Twelve walk pictures with six distances: the manifest decoder refuses this, and so does he.
  expect(() => new Director({ ...MANIFEST, walkAdvance: ADVANCE.slice(0, 5) }, GROUND)).toThrow("FAIRY_BEAR_STRIDE: The walk holds no picture 5.");
});
