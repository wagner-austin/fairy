import { expect, it } from "vitest";
import { rainFrame } from "../src/storybook/rain.js";
import { Moment, Sequence } from "../src/storybook/sequence.js";

it("ties each splash to the same stopped drop, including cycle wrap", () => {
  for (let y = 40; y < 600; y += 37) for (const age of [0, 0.015, 0.1, 0.319, 0.32, 0.8]) {
    const point = { x: 100 + y * 0.1, y };
    const drop = { path: 100, phase: y + 50, speed: 1000 };
    const frame = rainFrame([drop], new Map([[100, point]]), age, 34);
    expect(frame.hits.length).toBe(age < 0.32 ? 1 : 0);
    for (const hit of frame.hits) { expect(hit.x).toBe(point.x); expect(hit.y).toBe(y); expect(hit.age).toBeCloseTo(age, 10); }
    expect(frame.streaks.length).toBe(age < 0.034 ? 1 : 0);
    for (const streak of frame.streaks) {
      expect(streak.end).toEqual(point);
      expect(streak.start.y).toBeCloseTo(y + age * 1000 - 34, 9);
      expect(streak.start.x).toBeCloseTo(100 + streak.start.y * 0.1, 9);
    }
    const loop = rainFrame([drop], new Map([[100, point]]), age + 1.45, 34);
    expect(loop.hits.length).toBe(frame.hits.length);
  }
  const free = rainFrame([{ path: 100, phase: 150, speed: 1000 }], new Map(), 0, 34);
  expect(free.hits).toEqual([]);
  expect(free.streaks).toEqual([{ start: { x: 106.6, y: 66 }, end: { x: 110, y: 100 } }]);
});

it("interpolates the final three head steps in both directions without changing clip timing", () => {
  for (let offset = 0; offset <= 120; offset += 15) {
    const forward = new Sequence(); forward.tap(); forward.step(600 + offset);
    const reverse = new Sequence(); reverse.tap(); reverse.step(1640 + 120 - offset);
    if (offset < 120) expect(forward.headTransition?.weight).toBeCloseTo((offset / 120) ** 2 * (3 - 2 * offset / 120), 10);
    if (offset > 0) expect(reverse.headTransition?.weight).toBeCloseTo(1 - (forward.headTransition?.weight ?? 1), 10);
  }
  const sequence = new Sequence();
  expect(sequence.headTransition).toBeNull(); sequence.tap(); expect(sequence.headTransition).toBeNull();
  sequence.step(720); expect(sequence.headTransition).toBeNull(); sequence.step(120); expect(sequence.moment).toBe(Moment.Hello);
  sequence.step(800 + 3 * 120); expect(sequence.headTransition).toBeNull();
});
