import { expect, it } from "vitest";
import { Sequence } from "../src/storybook/sequence.js";

it("acknowledges a tap briefly and looks away instead of chaining another stare", () => {
  const sequence = new Sequence(() => 0);
  sequence.tap(); sequence.step(840);
  expect(sequence.moment).toBe("hello");
  sequence.step(2000);
  expect(sequence.moment).toBe("away");
  expect(sequence.pose.frame).toBe(0);
});

it("visits the rain and rests her eyes autonomously without a long open-eyed stare", () => {
  let seed = 12345;
  const sequence = new Sequence(() => { seed = (seed * 1664525 + 1013904223) >>> 0; return seed / 4294967296; });
  const visited = new Set<string>(); let stare = 0; let longest = 0;
  for (let time = 0; time < 180000; time += 50) {
    sequence.step(50); visited.add(sequence.moment);
    const frame = sequence.pose.frame;
    stare = frame >= 6 && frame !== 7 && frame !== 8 ? stare + 50 : 0;
    longest = Math.max(longest, stare);
  }
  expect(visited.has("watch")).toBe(true);
  expect(visited.has("doze")).toBe(true);
  // Authored phone-review limit: sustained open-eyed viewer attention <2 s.
  expect(longest).toBeLessThan(2000);
});

it("continues toward the viewer from every rain-watch phase without snapping the head", () => {
  const watching = new Sequence(() => 0); watching.step(3600);
  const headings: number[] = [];
  for (const duration of [120, 160, 1700, 160, 120]) {
    headings.push(watching.pose.frame); watching.step(duration);
  }
  expect(headings).toEqual([0, 1, 2, 1, 0]); expect(watching.moment).toBe("away");
  for (const offset of [0, 120, 280, 1000, 1980, 2140]) {
    const sequence = new Sequence(() => 0); sequence.step(3600 + offset);
    expect(sequence.moment).toBe("watch");
    const heading = sequence.pose.frame; sequence.tap(); sequence.tap();
    expect(sequence.moment).toBe("turn"); expect(sequence.pose.frame).toBe(heading);
    for (let time = 0; time < 1000 && String(sequence.moment) !== "hello"; time += 10) sequence.step(10);
    expect(sequence.moment).toBe("hello"); sequence.step(1640);
    expect(sequence.moment).toBe("away");
  }
});

it("opens the eyes from their current sleepy pose before acknowledging a tap", () => {
  const resting = new Sequence(() => 0.95); resting.step(4660);
  expect(resting.pose.frame).toBe(7); resting.step(1799);
  expect(resting.pose.frame).toBe(7); resting.step(1);
  expect(resting.pose.frame).toBe(8); resting.step(100);
  expect(resting.pose.frame).toBe(6); resting.step(180);
  expect(resting.moment).toBe("return");
  for (const offset of [0, 120, 220, 1000, 2020, 2120]) {
    const sequence = new Sequence(() => 0.95); sequence.step(4440 + offset);
    expect(sequence.moment).toBe("doze");
    const eyes = sequence.pose.frame; sequence.tap(); sequence.tap();
    expect(sequence.moment).toBe("wake"); expect(sequence.pose.frame).toBe(eyes);
    for (let time = 0; time < 300 && String(sequence.moment) !== "hello"; time += 10) sequence.step(10);
    expect(sequence.moment).toBe("hello"); sequence.step(1640);
    expect(sequence.moment).toBe("away"); sequence.tap();
    expect(sequence.moment).toBe("turn");
  }
});
