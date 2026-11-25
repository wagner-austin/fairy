import { expect, it } from "vitest";
import { loadPaintings, Scene } from "../../src/storybook/scene.js";

it("has no final head or hair jump at the actual forward and reverse handoff", async () => {
  const art = await loadPaintings();
  const canvas = document.createElement("canvas");
  const c = canvas.getContext("2d", { willReadFrequently: true });
  if (c === null) throw new Error("Expected real canvas");
  const pixels = (ms: number): Uint8ClampedArray => {
    const scene = new Scene(canvas, art); scene.sequence.tap(); scene.sequence.step(ms); scene.draw(0);
    return c.getImageData(610, 590, 190, 130).data;
  };
  // 720 ms is the last turn-to-master boundary. 1760 ms leaves the held
  // portrait on return. Across 0.001 ms, only byte rounding may change.
  for (const boundary of [720, 1760]) {
    const before = pixels(boundary - 0.001); const after = pixels(boundary);
    const maximum = after.reduce((max, value, i) => Math.max(max, Math.abs(value - (before[i] ?? 0))), 0);
    expect(maximum, `head discontinuity at ${String(boundary)} ms`).toBeLessThanOrEqual(2);
  }
});
