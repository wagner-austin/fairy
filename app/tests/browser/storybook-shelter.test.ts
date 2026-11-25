import { expect, it } from "vitest";
import { drawFigure } from "../../src/storybook/figure.js";
import { loadPaintings, Scene } from "../../src/storybook/scene.js";
import { seekEnvironment } from "./storybook-media.js";

it("keeps painted fairy pixels sheltered while rain moves around her held pose", async () => {
  const art = await loadPaintings();
  const canvas = document.createElement("canvas");
  const c = canvas.getContext("2d", { willReadFrequently: true });
  const figure = document.createElement("canvas"); figure.width = 1080; figure.height = 1350;
  const f = figure.getContext("2d", { willReadFrequently: true });
  if (c === null || f === null) throw new Error("Expected real canvases");
  const scene = new Scene(canvas, art);
  // The transparent figure alone supplies the mask, independently of scene
  // layering. Leave pose, breathing and expression clocks fixed at zero.
  drawFigure(f, art.fairy, art.expressions, scene.sequence.pose.frame, 0);
  const mask = f.getImageData(450, 580, 400, 400).data;
  await seekEnvironment(art.environment, 0); scene.draw(0);
  const before = c.getImageData(450, 580, 400, 400).data;
  await seekEnvironment(art.environment, 2); scene.draw(0);
  const after = c.getImageData(450, 580, 400, 400).data;
  let opaque = 0; let wetFigure = 0; let movingSurroundings = 0;
  for (let i = 0; i < mask.length; i += 4) {
    const opacity = mask[i + 3];
    if (opacity === undefined) throw new Error("Missing source opacity");
    for (let channel = 0; channel < 3; channel += 1) {
      const first = before[i + channel]; const second = after[i + channel];
      if (first === undefined || second === undefined) throw new Error("Missing scene channel");
      // The source painting's interior alpha is 253, not 255.
      // Source-over permits at most 255-alpha background
      // variation, plus one quantization level; an overlay exceeds that bound.
      if (opacity >= 250 && Math.abs(first - second) > 256 - opacity) wetFigure += 1;
      if (opacity === 0 && Math.abs(first - second) > 10) movingSurroundings += 1;
    }
    if (opacity >= 250) opaque += 1;
  }
  expect(opaque, "A substantial nearly opaque part of the source painting must be measured").toBeGreaterThan(1000);
  expect(movingSurroundings, "The nearby environment must change between film frames").toBeGreaterThan(100);
  expect(wetFigure, "Rain must never redraw over the sheltered fairy").toBe(0);
  art.environment.dispose();
});
