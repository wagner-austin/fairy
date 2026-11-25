import { expect, it } from "vitest";
import { Moment, Sequence } from "../src/storybook/sequence.js";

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
