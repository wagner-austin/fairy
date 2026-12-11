import { expect, it } from "vitest";
import { readFileSync } from "node:fs";
import { Plush, dent } from "../src/bear/plush.js";
import { clearingLayout } from "../src/balloons/layout.js";
import { balloonManifest } from "../src/balloons/manifest.js";
import { block, fixture, heartBlock } from "./balloons-fixture.js";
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
  expect(plush.sample(1.03)?.pressure).toBeCloseTo(.5);
  expect(plush.sample(4)?.pressure).toBe(1);
  plush.release(4);
  plush.release(4.05);
  expect(plush.sample(4.11)?.pressure).toBeCloseTo(.5);
  expect(plush.sample(4.25)).toBeNull();
  plush.press(point, 5);
  plush.release(5.01);
  expect(plush.sample(5.06)?.pressure).toBeCloseTo(1);
  const inward = { x: 12, y: 4 };
  expect(dent(point, point, 1, inward)).toEqual({ x: 52, y: 104 });
  expect(dent({ x: 112, y: 100 }, point, 1, inward)).toEqual({ x: 112, y: 100 });
  expect(dent({ x: -100, y: 10 }, point, 1, inward)).toEqual({ x: -100, y: 10 });
  expect(dent({ x: 20, y: 100 }, point, 1, inward).x).toBeGreaterThan(30);
  expect(dent({ x: 70, y: 100 }, point, 0, inward).x).toBe(70);
});

it("lays out declared rows left-aligned with a slightly smaller, raised heart to their right", () => {
  const row0 = Array.from({ length: 5 }, (_, index) => block(`0${String(index + 1)}_H`, 0, 200, 0));
  const row1 = Array.from({ length: 10 }, (_, index) => block(`${String(index + 6).padStart(2, "0")}_G`, 0, 200, 1));
  const source = fixture([...row0, ...row1, heartBlock("16_HEART", 0, 100)]);
  const result = clearingLayout(source);
  const placedRow0 = result.letters.filter(letter => letter.role === "letter" && letter.row === 0);
  const placedRow1 = result.letters.filter(letter => letter.role === "letter" && letter.row === 1);
  const placedHeart = result.letters.find(letter => letter.role === "heart");
  expect(placedRow0.map(letter => letter.y)).toEqual(Array(5).fill(56));
  expect(placedRow1.map(letter => letter.y)).toEqual(Array(10).fill(204));
  expect(placedRow0[0]?.x).toBe(72);
  expect(placedRow1[0]?.x).toBe(72);
  expect(placedRow0[0]?.height).toBe(128);
  expect(placedRow0[0]?.colliders[0]?.width).toBe(128);
  expect(placedHeart?.width).toBe(124);
  expect(placedHeart?.y).toBe(33);
  expect(placedHeart?.x).toBeGreaterThan(Math.max(...placedRow1.map(letter => letter.x + letter.width)));
  expect(clearingLayout(fixture()).letters).toHaveLength(2);
  expect(source.letters[0]?.width).toBe(100);
});

it("fits the shipped HAPPY GRADUATION banner and heart cleanly inside the 1600x720 clearing", () => {
  const shipped = balloonManifest.parse(JSON.parse(readFileSync(new URL("../../assets/balloons/sprites.json", import.meta.url), "utf8")));
  const placed = clearingLayout(shipped);
  const row0 = placed.letters.filter(item => item.role === "letter" && item.row === 0);
  const row1 = placed.letters.filter(item => item.role === "letter" && item.row === 1);
  const hearts = placed.letters.filter(item => item.role === "heart");
  expect(row0.map(item => item.id.split("_")[1]).join("")).toBe("HAPPY");
  expect(row1.map(item => item.id.split("_")[1]).join("")).toBe("GRADUATION");
  expect(hearts).toHaveLength(1);
  for (const item of placed.letters) {
    expect(item.x).toBeGreaterThanOrEqual(0);
    expect(item.y).toBeGreaterThanOrEqual(0);
    expect(item.x + item.width).toBeLessThanOrEqual(placed.stageWidth);
    expect(item.y + item.height).toBeLessThanOrEqual(placed.stageHeight);
  }
  for (const [index, a] of placed.letters.entries()) {
    for (const b of placed.letters.slice(index + 1)) {
      const overlapX = a.x < b.x + b.width && b.x < a.x + a.width;
      const overlapY = a.y < b.y + b.height && b.y < a.y + a.height;
      expect(overlapX && overlapY, `${a.id} vs ${b.id}`).toBe(false);
    }
  }
});
