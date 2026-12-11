import { expect, it } from "vitest";
import { Plush, dent } from "../src/bear/plush.js";
import { clearingLayout } from "../src/balloons/layout.js";
import { block, fixture } from "./balloons-fixture.js";
import { BalloonWorld } from "../src/balloons/physics.js";

it("keeps untouched balloons gently drifting near home while the still preview stays still", () => {
  const moving = new BalloonWorld(fixture(), 1), still = new BalloonWorld(fixture());
  let largest = 0;
  for (let step = 0; step < 2400; step++) {
    moving.advance(1 / 120); still.advance(1 / 120);
    for (const body of moving.bodies) largest = Math.max(largest, Math.hypot(body.x - body.letter.x, body.y - body.letter.y));
  }
  expect(largest).toBeGreaterThan(3);
  expect(largest).toBeLessThan(15);
  expect(still.bodies.every(body => body.x === body.letter.x && body.y === body.letter.y)).toBe(true);
});

it("dents only the touched patch, ramps under pressure, and relaxes after release", () => {
  const plush = new Plush();
  expect(plush.sample(0)).toBeNull();
  plush.release(0);
  const point = { x: 40, y: 100 };
  plush.press(point, 1);
  expect(plush.sample(1)).toBeNull();
  expect(plush.sample(1.06)?.pressure).toBeCloseTo(.5);
  expect(plush.sample(4)?.pressure).toBe(1);
  plush.release(4);
  plush.release(4.1);
  expect(plush.sample(4.225)?.pressure).toBeCloseTo(.5);
  expect(plush.sample(4.5)).toBeNull();
  plush.press(point, 5);
  plush.release(5.01);
  expect(plush.sample(5.12)?.pressure).toBeCloseTo(1);
  const inward = { x: 12, y: 4 };
  expect(dent(point, point, 1, inward)).toEqual({ x: 52, y: 104 });
  expect(dent({ x: 112, y: 100 }, point, 1, inward)).toEqual({ x: 112, y: 100 });
  expect(dent({ x: -100, y: 10 }, point, 1, inward)).toEqual({ x: -100, y: 10 });
  expect(dent({ x: 20, y: 100 }, point, 1, inward).x).toBeGreaterThan(30);
  expect(dent({ x: 70, y: 100 }, point, 0, inward).x).toBe(70);
});

it("lays out two enlarged straight rows with equal left edges and a heart spanning them", () => {
  const source = fixture([...Array.from({ length: 13 }, (_, index) => block(String(index), 0)), block("14_HEART", 0)]);
  const result = clearingLayout(source);
  expect(result.letters.slice(0, 5).map(letter => letter.y)).toEqual(Array(5).fill(60));
  expect(result.letters.slice(5, 13).map(letter => letter.y)).toEqual(Array(8).fill(218));
  expect(result.letters[0]?.x).toBe(110);
  expect(result.letters[5]?.x).toBe(110);
  expect(result.letters[0]?.height).toBe(135);
  expect(result.letters[0]?.colliders[0]?.width).toBe(135);
  expect(result.letters[13]?.width).toBe(138);
  expect(result.letters[13]?.x).toBeGreaterThan(1200);
  expect(clearingLayout(fixture()).letters).toHaveLength(2);
  expect(source.letters[0]?.width).toBe(100);
});
