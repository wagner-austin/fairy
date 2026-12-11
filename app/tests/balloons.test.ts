import { expect, it } from "vitest";
import { balloonManifest } from "../src/balloons/manifest.js";
import { BalloonWorld, rectangleContact } from "../src/balloons/physics.js";
import { fitStage } from "../src/stage.js";
import { block, fixture } from "./balloons-fixture.js";

it("accepts only bounded, unique, local sprite and collider declarations", () => {
  expect(balloonManifest.parse(fixture())).toEqual(fixture());
  const h = block("01_H", 200);
  for (const value of [
    { ...fixture(), extra: true }, { ...fixture(), version: 2 },
    fixture([h, h]), fixture([{ ...h, image: "../secret.png" }]),
    fixture([{ ...h, x: 1190 }]), fixture([{ ...h, y: 1190 }]),
    fixture([{ ...h, width: 0 }]), fixture([{ ...h, x: Infinity }]),
    fixture([{ ...h, colliders: [] }]),
    fixture([{ ...h, colliders: [{ x: 10, y: 0, width: 100, height: 100 }] }]),
    fixture([{ ...h, colliders: [{ x: 0, y: 10, width: 100, height: 100 }] }]),
  ]) expect(balloonManifest.safeParse(value).success).toBe(false);
});

it("reuses uniform stage fitting for a square photo on portrait and landscape phones", () => {
  expect(fitStage(824, 384, 1200, 1200)).toEqual({ scale: 0.32, width: 384, height: 384, offsetX: 220, offsetY: 0 });
  expect(fitStage(384, 824, 1200, 1200).height).toBe(384);
  expect(() => fitStage(100, 100, 0, 1200)).toThrow("FAIRY_VIEWPORT_EMPTY");
  expect(() => fitStage(100, 100, 1200, 0)).toThrow("FAIRY_VIEWPORT_EMPTY");
});

it("separates a pair around a finger and returns within a pixel without stretching", () => {
  const world = new BalloonWorld(fixture());
  world.pointer(7, { x: 310, y: 250 });
  const [left, right] = world.bodies;
  if (!left || !right) throw new Error("Missing fixture bodies");
  expect(left.x).toBeLessThan(200);
  expect(right.x).toBeGreaterThan(320);
  world.advance(0.1);
  world.release(7);
  for (let i = 0; i < 1200; i++) world.advance(1 / 120);
  expect(Math.abs(left.x - 200)).toBeLessThan(1);
  expect(Math.abs(right.x - 320)).toBeLessThan(1);
  expect([left.letter.width, left.letter.height]).toEqual([100, 100]);
  expect(Math.abs(left.vx)).toBeLessThan(1);
});

it("passes contact momentum and handles separating bodies without adding energy", () => {
  const world = new BalloonWorld(fixture([block("01_H", 200), block("02_A", 305)]));
  const [a, b] = world.bodies;
  if (!a || !b) throw new Error("Missing fixture bodies");
  a.vx = 180;
  for (let i = 0; i < 10; i++) world.advance(1 / 120);
  expect(b.vx).toBeGreaterThan(50);
  expect(b.x).toBeGreaterThan(305);
  expect(a.x + 100).toBeLessThanOrEqual(b.x + 0.01);
  a.x = 250; b.x = 340; a.vx = -50; b.vx = 50;
  world.advance(1 / 120);
  expect(a.vx).toBeLessThan(0);
  expect(b.vx).toBeGreaterThan(0);
});

it("keeps holes empty, sweeps fast fingers, and releases all touches on suspension", () => {
  const ring = { ...block("01_O", 200), width: 240, height: 240,
    colliders: [{ x: 0, y: 0, width: 30, height: 240 }, { x: 210, y: 0, width: 30, height: 240 }] };
  const world = new BalloonWorld(fixture([ring, block("02_I", 270, 270)]));
  world.advance(0.1);
  expect(world.bodies.map(b => b.x)).toEqual([200, 270]);
  const single = new BalloonWorld(fixture([block("01_H", 400)]));
  single.pointer(1, { x: 200, y: 250 });
  single.pointer(1, { x: 700, y: 250 });
  const body = single.bodies[0];
  if (!body) throw new Error("Missing body");
  expect(body.x).toBeGreaterThan(500);
  single.releaseAll();
  for (let i = 0; i < 1500; i++) single.advance(1 / 120);
  expect(body.x).toBeCloseTo(400, 0);
});

it("resolves a centre tap in every direction and respects stage walls", () => {
  for (const point of [{ x: 210, y: 250 }, { x: 290, y: 250 }, { x: 250, y: 210 },
    { x: 250, y: 290 }, { x: 250, y: 250 }, { x: 190, y: 190 }]) {
    const world = new BalloonWorld(fixture([block("01_H", 200)]));
    world.pointer(1, point);
    const body = world.bodies[0];
    if (!body) throw new Error("Missing body");
    expect(Math.hypot(body.x - 200, body.y - 200)).toBeGreaterThan(0);
    body.x = -500; body.y = 2000;
    world.releaseAll();
    world.advance(10);
    expect(body.x).toBeGreaterThanOrEqual(0);
    expect(body.y).toBeLessThanOrEqual(1100);
  }
});

it("produces the same motion at 30 and 120 Hz and discards long sleep gaps", () => {
  const run = (hz: number): BalloonWorld => {
    const world = new BalloonWorld(fixture());
    world.pointer(1, { x: 310, y: 250 }); world.release(1);
    for (let i = 0; i < hz * 2; i++) world.advance(1 / hz);
    return world;
  };
  expect(run(30).bodies).toEqual(run(120).bodies);
  const a = run(120); const b = run(120);
  a.advance(60); b.advance(0.1); b.advance(-1);
  expect(a.bodies).toEqual(b.bodies);
});

it("computes signed separation for overlapping axes and equal centres", () => {
  const a = { x: 0, y: 0, width: 100, height: 100 };
  expect(rectangleContact(a, { ...a, x: 90 })).toEqual({ x: 1, y: 0, depth: 10 });
  expect(rectangleContact(a, { ...a, x: -90 })).toEqual({ x: -1, y: 0, depth: 10 });
  expect(rectangleContact(a, { ...a, y: -90 })).toEqual({ x: 0, y: -1, depth: 10 });
  expect(rectangleContact(a, a)).toEqual({ x: 0, y: 1, depth: 100 });
  expect(rectangleContact(a, { ...a, width: 20, x: 40, height: 200 })).toEqual({ x: 1, y: 0, depth: 60 });
  expect(rectangleContact(a, { ...a, y: 100 })).toBeNull();
});
