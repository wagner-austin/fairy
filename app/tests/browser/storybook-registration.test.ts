import { expect, it } from "vitest";
import { drawFigure } from "../../src/storybook/figure.js";
import { loadPaintings } from "../../src/storybook/scene.js";
import { Sequence } from "../../src/storybook/sequence.js";

interface Extent { readonly left: number; readonly top: number; readonly right: number; readonly bottom: number }
const edges: readonly (keyof Extent)[] = ["left", "top", "right", "bottom"];
function extent(c: CanvasRenderingContext2D): Extent {
  const { width, height } = c.canvas;
  const pixels = c.getImageData(0, 0, width, height).data;
  let left = width; let top = height; let right = -1; let bottom = -1;
  for (let y = 0; y < height; y += 1) for (let x = 0; x < width; x += 1) {
    const alpha = pixels[(y * width + x) * 4 + 3];
    if (alpha !== undefined && alpha >= 128) {
      left = Math.min(left, x); right = Math.max(right, x);
      top = Math.min(top, y); bottom = Math.max(bottom, y);
    }
  }
  expect(right).toBeGreaterThan(left); expect(bottom).toBeGreaterThan(top);
  return { left, top, right, bottom };
}

it("keeps visible size and seat contact through every turn and expression at different scales", async () => {
  const art = await loadPaintings();
  for (const scale of [0.5, 1, 1.5]) for (const seconds of [0, 1.2, 3.6]) {
    const canvas = document.createElement("canvas");
    canvas.width = 450 * scale; canvas.height = 450 * scale;
    const c = canvas.getContext("2d", { willReadFrequently: true });
    if (c === null) throw new Error("Expected real canvas");
    c.setTransform(scale, 0, 0, scale, -450 * scale, -570 * scale);
    drawFigure(c, art.fairy, art.expressions, 6, seconds);
    const master = extent(c);
    for (let frame = 0; frame < 12; frame += 1) {
      c.clearRect(450, 570, 450, 450);
      drawFigure(c, art.fairy, art.expressions, frame, seconds);
      const actual = extent(c);
      // Two output pixels allow raster-edge rounding after image resampling.
      // The old transition moved edges by 16–24 pixels at scene scale 1.
      for (const edge of edges) {
        expect(Math.abs(actual[edge] - master[edge]), `frame ${String(frame)}, ${edge}, scale ${String(scale)}`).toBeLessThanOrEqual(2);
      }
    }
  }
});

it("still paints each distinct turn pose and retraces it on the return bridge", async () => {
  const art = await loadPaintings();
  const canvas = document.createElement("canvas"); canvas.width = 1080; canvas.height = 1350;
  const c = canvas.getContext("2d", { willReadFrequently: true });
  if (c === null) throw new Error("Expected real canvas");
  const sequence = new Sequence(() => 0); sequence.step(3600);
  const forward: string[] = [];
  for (let i = 0; i < 7; i += 1) {
    c.clearRect(0, 0, 1080, 1350); drawFigure(c, art.fairy, art.expressions, sequence.pose.frame, 0);
    forward.push(canvas.toDataURL()); sequence.step(120);
  }
  expect(new Set(forward).size).toBe(7);
  sequence.step(3950);
  for (let i = 0; i < 7; i += 1) {
    c.clearRect(0, 0, 1080, 1350); drawFigure(c, art.fairy, art.expressions, sequence.pose.frame, 0);
    expect(canvas.toDataURL()).toBe(forward[6 - i]); sequence.step(120);
  }
});

it("rejects a turn frame without measured artwork registration", async () => {
  const art = await loadPaintings();
  const c = document.createElement("canvas").getContext("2d");
  if (c === null) throw new Error("Expected real canvas");
  for (const frame of [-1, 0.5]) expect(() => drawFigure(c, art.fairy, art.expressions, frame, 0)).toThrow("FAIRY_STUDY_TURN");
});
