import { expect, it } from "vitest";
import { loadPaintings, Scene } from "../../src/storybook/scene.js";
import { Moment } from "../../src/storybook/sequence.js";
import { seekEnvironment } from "./storybook-media.js";

it("keeps the resting head, hair and body fixed while painted eyelids and eyes change", async () => {
  const paintings = await loadPaintings();
  const canvas = document.createElement("canvas");
  // Select one raster backend before drawing: repeated GPU readbacks otherwise
  // make Chromium switch to CPU rendering, changing color rounding by one byte.
  const c = canvas.getContext("2d", { willReadFrequently: true });
  const scene = new Scene(canvas, paintings);
  if (c === null) throw new Error("Expected a real canvas");
  scene.sequence.moment = Moment.Face; scene.draw(0);
  const master = c.getImageData(0, 0, 1080, 1350).data;
  // Screen-space bounds measured from the registered face: eyes and mouth only.
  // Everything outside these two small regions must remain pixel-identical.
  for (const [moment, elapsed] of [[Moment.Blink, 0], [Moment.Blink, 70], [Moment.Glance, 0], [Moment.Glance, 320], [Moment.Doze, 220], [Moment.Hello, 330]]) {
    if (typeof moment !== "string" || typeof elapsed !== "number") throw new Error("Invalid expression case");
    const expression = new Scene(canvas, paintings);
    expression.sequence.moment = moment; expression.sequence.step(elapsed); expression.draw(0);
    const pixels = c.getImageData(0, 0, 1080, 1350).data;
    let outside = 0; let inside = 0;
    for (let y = 0; y < 1350; y += 1) for (let x = 0; x < 1080; x += 1) {
      const p = (y * 1080 + x) * 4;
      if (pixels[p] === master[p] && pixels[p + 1] === master[p + 1] && pixels[p + 2] === master[p + 2]) continue;
      if ((x >= 650 && x <= 705 && y >= 638 && y <= 664) || (x >= 664 && x <= 698 && y >= 670 && y <= 694)) inside += 1;
      else outside += 1;
    }
    expect(outside, `${moment}: skull, hair, neck and body must stay registered`).toBe(0);
    expect(inside, `${moment}: the painted expression must actually change`).toBeGreaterThan(10);
  }
});

it("changes ambient pixels outside the fairy even when her timeline is held", async () => {
  const canvas = document.createElement("canvas");
  const c = canvas.getContext("2d", { willReadFrequently: true });
  const art = await loadPaintings();
  const scene = new Scene(canvas, art);
  if (c === null) throw new Error("Expected a real canvas");
  // These regions exclude her entire 450..850 by 580..980 drawing rectangle.
  const regions = [{ x: 60, y: 500, w: 300, h: 400 }, { x: 900, y: 400, w: 150, h: 800 }];
  for (const region of regions) {
    await seekEnvironment(art.environment, 0);
    scene.draw(0);
    const before = c.getImageData(region.x, region.y, region.w, region.h).data;
    await seekEnvironment(art.environment, 2); scene.draw(2);
    const after = c.getImageData(region.x, region.y, region.w, region.h).data;
    expect(after.some((value, index) => value !== before[index])).toBe(true);
  }
});

it("rejects expression sheets whose dimensions invalidate the painted landmarks", async () => {
  const paintings = await loadPaintings();
  for (const [width, height] of [[1, 1024], [1536, 1]]) {
    const expressions = new Image();
    expressions.src = `data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' width='${String(width)}' height='${String(height)}'/>`;
    await expressions.decode();
    expect(() => new Scene(document.createElement("canvas"), { ...paintings, expressions })).toThrow("FAIRY_STUDY_EXPRESSIONS");
  }
});
