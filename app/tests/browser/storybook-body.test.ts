import { expect, it } from "vitest";
import { drawFigure } from "../../src/storybook/figure.js";
import { loadPaintings } from "../../src/storybook/scene.js";
import { Sequence } from "../../src/storybook/sequence.js";
import { composeTurns, headLayers } from "../../src/storybook/turns.js";

it("holds the seated body through every pose, including an interrupted turn", async () => {
  const art = await loadPaintings();
  for (const scale of [0.5, 1, 2]) for (const seconds of [0, 1.2, 3.6]) {
    const canvas = document.createElement("canvas");
    canvas.width = 450 * scale; canvas.height = 450 * scale;
    const c = canvas.getContext("2d", { willReadFrequently: true });
    if (c === null) throw new Error("Expected real canvas");
    c.setTransform(scale, 0, 0, scale, -450 * scale, -570 * scale);
    drawFigure(c, art.fairy, art.expressions, 6, seconds);
    // Below scene y=740: hands, knees, skirt, ankles and feet, independently
    // inspected on the artwork. Equal outer bounds cannot establish this.
    const body = c.getImageData(0, 170 * scale, 450 * scale, 280 * scale).data;
    const sequence = new Sequence(() => 0); sequence.tap();
    for (let frame = 0; frame < 12; frame += 1) {
      c.clearRect(450, 570, 450, 450);
      drawFigure(c, art.fairy, art.expressions, frame, seconds);
      const actual = c.getImageData(0, 170 * scale, 450 * scale, 280 * scale).data;
      expect(actual.every((value, i) => value === body[i]), `body changed: frame ${String(frame)}, scale ${String(scale)}, time ${String(seconds)}`).toBe(true);
    }
    for (const elapsed of [0, 119, 1, 480, 119, 1, 120, 160, 460, 240, 420, 900]) {
      sequence.step(elapsed);
      c.clearRect(450, 570, 450, 450);
      drawFigure(c, art.fairy, art.expressions, sequence.pose.frame, seconds);
      const actual = c.getImageData(0, 170 * scale, 450 * scale, 280 * scale).data;
      expect(actual.every((value, i) => value === body[i]), "tap turn and greeting must share the held body").toBe(true);
    }
  }
});

it("settles the last head drawings toward the exact idle artwork", async () => {
  const art = await loadPaintings();
  const canvas = document.createElement("canvas"); canvas.width = 240; canvas.height = 170;
  const c = canvas.getContext("2d", { willReadFrequently: true });
  if (c === null) throw new Error("Expected real canvas");
  c.translate(-600, -570);
  const pixels = (frame: number): Uint8ClampedArray => {
    c.clearRect(600, 570, 240, 170); drawFigure(c, art.fairy, art.expressions, frame, 0);
    return c.getImageData(0, 0, 240, 170).data;
  };
  const held = pixels(6);
  const difference = (frame: number): number => pixels(frame).reduce((sum, value, index) => {
    const before = held[index];
    if (before === undefined) throw new Error("Mismatched head raster dimensions");
    return sum + Math.abs(value - before);
  }, 0);
  // Authored settling constraint: each remaining step approaches the held
  // drawing, and the final residual is less than half the unblended residual.
  expect(difference(5)).toBeGreaterThan(0);
  expect(difference(5)).toBeLessThan(difference(4));
  expect(difference(4)).toBeLessThan(difference(3));
  expect(difference(5)).toBeLessThan(difference(3) * 0.5);
});

it("caches layers by both source images and rejects an incompatible real canvas", async () => {
  const art = await loadPaintings(); const other = await loadPaintings();
  const first = headLayers(art.fairy, art.expressions);
  expect(headLayers(art.fairy, art.expressions)).toBe(first);
  const second = headLayers(art.fairy, other.expressions);
  expect(second).not.toBe(first);
  expect(second.toDataURL()).toBe(first.toDataURL());
  const reference = document.createElement("canvas"); reference.width = 512; reference.height = 200;
  const c = reference.getContext("2d", { willReadFrequently: true });
  const heads = first.getContext("2d");
  if (c === null || heads === null) throw new Error("Expected real canvas");
  c.drawImage(art.expressions, 0, 0, 512, 512, 0, 0, 512, 512);
  const join = c.getImageData(0, 199, 512, 1).data;
  const sourceOpacity = c.getImageData(350, 165, 1, 1).data[3];
  for (let frame = 0; frame < 6; frame += 1) {
    expect(heads.getImageData(frame * 512, 199, 512, 1).data).toEqual(join);
    // Preserve the source hair opacity through the overlap.
    expect(heads.getImageData(frame * 512 + 350, 165, 1, 1).data[3]).toBe(sourceOpacity);
  }
  const canvas = document.createElement("canvas");
  const gl = canvas.getContext("webgl2");
  if (gl === null) throw new Error("Expected real WebGL context");
  expect(() => composeTurns(canvas, art.fairy, art.expressions)).toThrow("FAIRY_STUDY_HEAD_CANVAS");
});
