/** Direct bear tap interrupt and notice reactions across standing, walking, turning, seated, and carry states. */
import { expect, it } from "vitest";

import { Director, Facing, Posture } from "../src/bear/director.js";
import { Clip } from "../src/bear/manifest.js";
import type { Ground } from "../src/bear/director.js";
import type { Manifest } from "../src/bear/manifest.js";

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
const GROUND: Ground = { start: 500, left: 100, right: 900, bearHeight: 100 };
const HALF = 22.572;
const ALL = (): boolean => true;

function play(director: Director, ticks: number): string[] {
  const shown: string[] = [];
  for (let tick = 0; tick < ticks; tick += 1) {
    director.step();
    shown.push(`${director.shot.clip} ${String(director.shot.picture)}`);
  }
  return shown;
}

function run(clip: Clip, pictures: readonly number[]): string[] {
  return pictures.map(picture => `${clip} ${String(picture)}`);
}

const upTo = (count: number): number[] => Array.from({ length: count }, (_, index) => index);

it("interrupts standing actions, walks, turns, and standUp on direct tap without sliding or wandering away", () => {
  // Standing idle interrupts immediately into Wave, then alternates Look -> Wave on repeated taps.
  const standing = new Director(MANIFEST, GROUND, ALL, () => 0.9);
  play(standing, 4);
  standing.poke();
  expect(play(standing, MANIFEST.frames.wave)).toEqual(run(Clip.Wave, upTo(MANIFEST.frames.wave)));
  expect([standing.posture, standing.facing, standing.x]).toEqual([Posture.Standing, Facing.Front, 500]);
  standing.poke();
  expect(play(standing, MANIFEST.frames.look)).toEqual(run(Clip.Look, upTo(MANIFEST.frames.look)));
  // A ground walkTo during a notice reaction finishes the notice cleanly, then walks to the tapped place.
  standing.poke();
  standing.step();
  expect(standing.shot.clip).toBe(Clip.Wave);
  standing.walkTo(800);
  expect(play(standing, MANIFEST.frames.wave - 1)).toEqual(run(Clip.Wave, upTo(MANIFEST.frames.wave).slice(1)));
  expect(play(standing, 1)).toEqual(["turnR 0"]);

  // Direct tap mid-walk completes only the current no-slide half-step, turns front via stopR, and immediately waves.
  const midWalk = new Director(MANIFEST, GROUND, ALL, () => 0.9);
  midWalk.walkTo(900);
  play(midWalk, 1 + 2); // turnR 0, walkR 1, walkR 2
  midWalk.poke();
  expect(play(midWalk, 4 + 1 + MANIFEST.frames.wave)).toEqual([
    ...run(Clip.WalkRight, [3, 4, 5, 6]),
    ...run(Clip.StopRight, [0]),
    ...run(Clip.Wave, upTo(MANIFEST.frames.wave)),
  ]);
  const stoppedX = midWalk.x;
  expect(stoppedX).toBeCloseTo(500 + HALF, 9);
  expect([midWalk.facing, midWalk.posture]).toEqual([Facing.Front, Posture.Standing]);
  // He does not resume walking to 900 after noticing the user.
  expect(play(midWalk, 16)).toEqual(run(Clip.Idle, upTo(16)));
  expect(midWalk.x).toBe(stoppedX);

  // Direct tap mid-turn drops the queued unstarted walk step, finishes only the turn, stops to front, and waves.
  const curved: Manifest = {
    ...MANIFEST,
    turnAdvance: [0.05, 0.1],
    stopAdvance: [0.06, 0.04],
    frames: { ...MANIFEST.frames, turnR: 2, turnL: 2, stopR: 2, stopL: 2 },
  };
  const midTurn = new Director(curved, GROUND, ALL, () => 0.9);
  midTurn.walkTo(900);
  expect(play(midTurn, 1)).toEqual(["turnR 0"]);
  midTurn.poke();
  expect(play(midTurn, 1 + 2 + MANIFEST.frames.wave)).toEqual([
    "turnR 1",
    ...run(Clip.StopRight, [0, 1]),
    ...run(Clip.Wave, upTo(MANIFEST.frames.wave)),
  ]);
  expect(midTurn.x).toBeCloseTo(525, 9);
  expect(midTurn.facing).toBe(Facing.Front);

  // Direct tap during StandUp cancels the pending walk goal and notices immediately once standing.
  const rising = new Director(MANIFEST, GROUND, ALL, () => 0.9);
  rising.sit();
  play(rising, 12);
  rising.walkTo(850);
  expect(play(rising, 4)).toEqual(run(Clip.StandUp, [0, 1, 2, 3]));
  rising.poke();
  expect(play(rising, 8 + MANIFEST.frames.wave)).toEqual([
    ...run(Clip.StandUp, [4, 5, 6, 7, 8, 9, 10, 11]),
    ...run(Clip.Wave, upTo(MANIFEST.frames.wave)),
  ]);
  expect([rising.x, rising.posture, rising.facing]).toEqual([500, Posture.Standing, Facing.Front]);
});

it("interrupts seated rest or fidgets on direct tap to acknowledge from his seat while walkTo still stands and walks", () => {
  let roll = 0.2;
  const director = new Director(MANIFEST, GROUND, ALL, () => roll);
  director.sit();
  play(director, 10 + 3); // sitDown + sitIdle 0..2
  director.poke();
  expect(play(director, MANIFEST.frames.sitWave)).toEqual(run(Clip.SitWave, upTo(MANIFEST.frames.sitWave)));
  expect(director.posture).toBe(Posture.Sitting);
  // Second seated tap alternates to a directional seated look (left when random < 0.5, right when >= 0.5).
  roll = 0.2;
  director.poke();
  expect(play(director, MANIFEST.frames.sitLookL)).toEqual(run(Clip.SitLookLeft, upTo(MANIFEST.frames.sitLookL)));
  expect(director.posture).toBe(Posture.Sitting);
  director.poke();
  expect(play(director, MANIFEST.frames.sitWave)).toEqual(run(Clip.SitWave, upTo(MANIFEST.frames.sitWave)));
  roll = 0.8;
  director.poke();
  expect(play(director, MANIFEST.frames.sitLookR)).toEqual(run(Clip.SitLookRight, upTo(MANIFEST.frames.sitLookR)));
  expect(director.posture).toBe(Posture.Sitting);
  // Tapping the ground while seated still stands up and walks there unchanged.
  director.walkTo(200);
  expect(play(director, 12 + 2)).toEqual([...run(Clip.StandUp, upTo(12)), "turnL 0", "walkL 1"]);
});

it("waits calmly for a requested notice clip and then plays it without another tap", () => {
  for (const seated of [false, true]) {
    const waiting = seated ? Clip.SitWave : Clip.Wave;
    let ready = false;
    const director = new Director(MANIFEST, GROUND, clip => ready || clip !== waiting, () => 0.3);
    if (seated) { director.sit(); play(director, 12); }
    director.poke();
    expect(play(director, 3)).toEqual(run(seated ? Clip.SitIdle : Clip.Idle, [0, 1, 2]));
    expect(director.waits).toBe(true);
    ready = true;
    expect(play(director, MANIFEST.frames[waiting])).toEqual(run(waiting, upTo(MANIFEST.frames[waiting])));
    expect(director.waits).toBe(false);
  }
});
