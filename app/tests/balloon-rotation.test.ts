import { expect, it } from "vitest";
import { BalloonWorld } from "../src/balloons/physics.js";
import { bounds, maskSweeps, toLocal, toWorld } from "../src/balloons/rotation.js";
import { block, fixture } from "./balloons-fixture.js";

it("rotates a letter in opposite directions from opposite off-centre pokes and settles upright", () => {
  const turns: number[] = [];
  for (const y of [215, 285]) {
    const world = new BalloonWorld(fixture([block("01_H", 200)]));
    const body = world.bodies[0];
    if (!body) throw new Error("Missing letter");
    world.pointer(1, { x: 190, y }); world.release(1);
    world.advance(.1);
    turns.push(body.angle);
    expect(Math.abs(body.angle)).toBeGreaterThan(.005);
    for (let i = 0; i < 2400; i++) {
      world.advance(1 / 120);
      expect(Math.abs(body.angle)).toBeLessThanOrEqual(.12);
    }
    expect(Math.abs(body.angle)).toBeLessThan(.00001);
  }
  expect((turns[0] ?? 0) * (turns[1] ?? 0)).toBeLessThan(0);
});

it("uses the rotated silhouette for touches, empty holes, neighbours and stage edges", () => {
  const world = new BalloonWorld(fixture([block("01_H", 200), block("02_A", 300)]));
  const [a, b] = world.bodies;
  if (!a || !b) throw new Error("Missing letters");
  a.angle = .12; b.angle = -.1;
  const point = { x: 5, y: 12 };
  const restored = toLocal(a, toWorld(a, point));
  expect(restored.x).toBeCloseTo(point.x, 10);
  expect(restored.y).toBeCloseTo(point.y, 10);
  expect(world.hit(toWorld(a, point))).toBe(true);
  expect(world.hit({ x: 0, y: 0 })).toBe(false);
  world.advance(1 / 120);
  expect(maskSweeps(a, a.letter.colliders, b, b.letter.colliders).intersects).toBe(false);
  a.x = -10; a.y = -10;
  b.x = 1150; b.y = 1150;
  world.advance(1 / 120);
  expect(bounds(a).x).toBeGreaterThanOrEqual(-1e-10);
  expect(bounds(a).y).toBeGreaterThanOrEqual(-1e-10);
  expect(bounds(b).x + bounds(b).width).toBeLessThanOrEqual(1200 + 1e-10);
  expect(bounds(b).y + bounds(b).height).toBeLessThanOrEqual(1200 + 1e-10);
  const ring = new BalloonWorld(fixture([{ ...block("01_O", 200), width: 240, height: 240,
    colliders: [{ x: 0, y: 0, width: 30, height: 240 }, { x: 210, y: 0, width: 30, height: 240 }] }]));
  const o = ring.bodies[0];
  if (!o) throw new Error("Missing ring");
  o.angle = -.12;
  expect(ring.hit(toWorld(o, { x: 120, y: 120 }))).toBe(false);
  expect(ring.hit(toWorld(o, { x: 15, y: 120 }))).toBe(true);
});

it("rocks gently in the wind without losing the readable two-row arrangement", () => {
  const world = new BalloonWorld(fixture(), 1);
  let peak = 0;
  for (let i = 0; i < 2400; i++) {
    world.advance(1 / 120);
    for (const body of world.bodies) peak = Math.max(peak, Math.abs(body.angle));
  }
  expect(peak).toBeGreaterThan(.02);
  expect(peak).toBeLessThan(.06);
});
