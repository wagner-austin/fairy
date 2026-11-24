import { expect, it } from "vitest";
import { drawFigure } from "../../src/storybook/figure.js";
import { loadPaintings } from "../../src/storybook/scene.js";
import { Sequence } from "../../src/storybook/sequence.js";

it("keeps the actual resting mouth during every facing greeting and idle pose", async () => {
  const art = await loadPaintings();
  const canvas = document.createElement("canvas"); canvas.width = 1080; canvas.height = 1350;
  const c = canvas.getContext("2d", { willReadFrequently: true });
  if (c === null) throw new Error("Expected real canvas");
  drawFigure(c, art.fairy, art.expressions, 6, 0);
  // Existing measured resting-mouth region, including its surrounding skin.
  const mouth = c.getImageData(664, 670, 35, 25).data;
  for (const random of [0, 0.7, 0.95]) {
    const sequence = new Sequence(() => random); sequence.tap();
    let facing = 0;
    for (let ms = 0; ms < 30000; ms += 50) {
      sequence.step(50);
      if (sequence.pose.frame < 6) continue;
      facing += 1;
      c.clearRect(0, 0, 1080, 1350);
      drawFigure(c, art.fairy, art.expressions, sequence.pose.frame, 0);
      expect(c.getImageData(664, 670, 35, 25).data, `${sequence.moment} mouth at ${String(ms)} ms`).toEqual(mouth);
    }
    expect(facing).toBeGreaterThan(5);
  }
});
