import { expect, it } from "vitest";
import { readFileSync } from "node:fs";
import { balloonManifest } from "../src/balloons/manifest.js";
import { BalloonWorld, rectangleContact } from "../src/balloons/physics.js";
import { fitStage } from "../src/stage.js";
import { block, fixture, heartBlock } from "./balloons-fixture.js";

it("accepts only bounded, unique, local sprite and collider declarations", () => {
  expect(balloonManifest.parse(fixture())).toEqual(fixture());
  const h = block("01_H", 200);
  const heart = heartBlock("16_HEART", 200, 100);
  expect(balloonManifest.parse(fixture([heart])).letters[0]).toEqual(heart);
  for (const value of [
    { ...fixture(), extra: true }, { ...fixture(), version: 2 },
    fixture([h, h]), fixture([{ ...h, image: "../secret.png" }]),
    fixture([{ ...h, x: 1190 }]), fixture([{ ...h, y: 1190 }]),
    fixture([{ ...h, width: 0 }]), fixture([{ ...h, x: Infinity }]),
    fixture([{ ...h, colliders: [] }]),
    fixture([{ ...h, colliders: [{ x: 10, y: 0, width: 100, height: 100 }] }]),
    fixture([{ ...h, colliders: [{ x: 0, y: 10, width: 100, height: 100 }] }]),
    { ...fixture(), letters: [{ ...h, row: null }] },
    { ...fixture(), letters: [{ ...h, row: -1 }] },
    { ...fixture(), letters: [{ ...heart, row: 0 }] },
    { ...fixture(), letters: [{ ...h, role: "unknown" }] },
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
  expect([left.x, right.x]).toEqual([200, 320]);
  world.advance(0.1);
  expect(left.x).toBeLessThan(200);
  expect(right.x).toBeGreaterThan(320);
  expect(200 - left.x).toBeLessThan(4);
  expect(right.x - 320).toBeLessThan(4);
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
  const vertical = new BalloonWorld(fixture([block("01_H", 200), block("02_A", 200, 305)]));
  const [top, bottom] = vertical.bodies;
  if (!top || !bottom) throw new Error("Missing vertical bodies");
  top.vy = 180;
  for (let i = 0; i < 10; i++) vertical.advance(1 / 120);
  expect(bottom.vy).toBeGreaterThan(50);
  expect(bottom.y).toBeGreaterThan(305);
  expect(top.y + 100).toBeLessThanOrEqual(bottom.y + 0.01);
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
  expect(body.x).toBe(400);
  expect(Math.hypot(body.vx, body.vy)).toBeGreaterThan(10);
  single.releaseAll();
  for (let i = 0; i < 60; i++) single.advance(1 / 120);
  expect(Math.hypot(body.x - 400, body.y - 200)).toBeGreaterThan(5);
  expect(Math.hypot(body.x - 400, body.y - 200)).toBeLessThan(60);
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
    expect([body.x, body.y]).toEqual([200, 200]);
    world.advance(0.1);
    expect(Math.hypot(body.x - 200, body.y - 200)).toBeGreaterThan(0);
    expect(Math.hypot(body.x - 200, body.y - 200)).toBeLessThan(6);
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

it("pushes the silhouette identically regardless of internal mask-strip boundaries", () => {
  const letter = block("01_H", 200);
  const solid = new BalloonWorld(fixture([letter]));
  const strips = new BalloonWorld(fixture([{ ...letter,
    colliders: Array.from({ length: 5 }, (_, row) => ({ x: 0, y: row * 20, width: 100, height: 20 })),
  }]));
  for (const world of [solid, strips]) {
    world.pointer(1, { x: 225, y: 250 });
    expect(world.bodies[0]?.vx).toBeGreaterThan(0);
    expect(world.bodies[0]?.vy).toBe(0);
    world.releaseAll();
    for (let i = 0; i < 120; i++) world.advance(1 / 120);
  }
  expect(strips.bodies.map(({ x, y, vx, vy }) => ({ x, y, vx, vy })))
    .toEqual(solid.bodies.map(({ x, y, vx, vy }) => ({ x, y, vx, vy })));
});

it("returns every authored letter after full-row and vertical swipes without strip interlocking", () => {
  const manifest = balloonManifest.parse(JSON.parse(readFileSync(new URL("../../assets/balloons/sprites.json", import.meta.url), "utf8")));
  const row0 = manifest.letters.filter(item => item.role === "letter" && item.row === 0);
  const row1 = manifest.letters.filter(item => item.role === "letter" && item.row === 1);
  const row0Y = (row0[0]?.y ?? 0) + (row0[0]?.height ?? 0) / 2;
  const row1Y = (row1[0]?.y ?? 0) + (row1[0]?.height ?? 0) / 2;
  const midX = manifest.stageWidth / 2;
  for (const [from, to] of [
    [{ x: 60, y: row0Y }, { x: manifest.stageWidth - 60, y: row0Y }],
    [{ x: manifest.stageWidth - 60, y: row1Y }, { x: 60, y: row1Y }],
    [{ x: midX, y: 100 }, { x: midX, y: manifest.stageHeight - 100 }],
  ]) {
    if (!from || !to) throw new Error("Missing sweep endpoints");
    const world = new BalloonWorld(manifest);
    world.advance(0.1);
    expect(world.bodies.map(b => [b.x, b.y])).toEqual(manifest.letters.map(l => [l.x, l.y]));
    world.pointer(1, from); world.pointer(1, to); world.release(1);
    expect(world.bodies.map(b => [b.x, b.y])).toEqual(manifest.letters.map(l => [l.x, l.y]));
    for (let i = 0; i < 60; i++) world.advance(1 / 120);
    expect(world.bodies.some(b => Math.hypot(b.x - b.letter.x, b.y - b.letter.y) > 5)).toBe(true);
    expect(world.bodies.every(b => Math.hypot(b.x - b.letter.x, b.y - b.letter.y) < 80)).toBe(true);
    for (let i = 0; i < 2400; i++) world.advance(1 / 120);
    for (const body of world.bodies) {
      expect(Math.hypot(body.x - body.letter.x, body.y - body.letter.y), body.letter.id).toBeLessThan(1);
      expect(Math.hypot(body.vx, body.vy), body.letter.id).toBeLessThan(1);
    }
  }
}, 15000);

it("keeps P/P and D/U pushes continuous, bounded and free to settle", () => {
  const manifest = balloonManifest.parse(JSON.parse(readFileSync(new URL("../../assets/balloons/sprites.json", import.meta.url), "utf8")));
  const byId = new Map(manifest.letters.map(item => [item.id, item]));
  const midpoint = (leftId: string, rightId: string): { x: number; y: number } => {
    const left = byId.get(leftId), right = byId.get(rightId);
    if (!left || !right) throw new Error(`Missing pair ${leftId}/${rightId}`);
    return { x: (left.x + left.width + right.x) / 2, y: (left.y + left.height / 2 + right.y + right.height / 2) / 2 };
  };
  for (const point of [midpoint("03_P", "04_P"), midpoint("09_D", "10_U")]) {
    const world = new BalloonWorld(manifest);
    let peak = 0;
    for (let stroke = 0; stroke < 4; stroke++) {
      for (let step = 0; step < 120; step++) {
        const before = world.bodies.map(b => ({ x: b.x, y: b.y }));
        world.pointer(1, { x: point.x + Math.sin(step / 120 * Math.PI * 2) * 50, y: point.y });
        expect(world.bodies.map(b => ({ x: b.x, y: b.y }))).toEqual(before);
        world.advance(1 / 120);
        for (const [index, body] of world.bodies.entries()) {
          const prior = before[index];
          if (!prior) throw new Error("Missing prior position");
          expect(Math.hypot(body.x - prior.x, body.y - prior.y)).toBeLessThan(3);
          const distance = Math.hypot(body.x - body.letter.x, body.y - body.letter.y);
          expect(distance).toBeLessThan(100);
          peak = Math.max(peak, distance);
        }
      }
      world.release(1);
    }
    expect(peak).toBeGreaterThan(10);
    for (let i = 0; i < 2400; i++) world.advance(1 / 120);
    for (const body of world.bodies) {
      expect(Math.hypot(body.x - body.letter.x, body.y - body.letter.y), body.letter.id).toBeLessThan(1);
      expect(Math.hypot(body.vx, body.vy), body.letter.id).toBeLessThan(1);
    }
  }
}, 15000);
