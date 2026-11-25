import { expect, it } from "vitest";
import { loadPaintings, Scene } from "../../src/storybook/scene.js";
import { seekEnvironment } from "./storybook-media.js";

it("shows moving rain above the mushroom, independent of the forest lighting", async () => {
  const paintings = await loadPaintings();
  // Individual streaks must change pixels in both directions, unlike the
  // nearly uniform warm illumination change over this short interval.
  const canvas = document.createElement("canvas");
  const c = canvas.getContext("2d", { willReadFrequently: true });
  if (c === null) throw new Error("Expected real canvas");
  const scene = new Scene(canvas, paintings);
  scene.draw(0); const before = c.getImageData(0, 0, 1080, 160).data;
  await seekEnvironment(paintings.environment, 0.05);
  scene.draw(0.05); const after = c.getImageData(0, 0, 1080, 160).data;
  let increases = 0; let decreases = 0;
  for (let i = 0; i < before.length; i += 4) {
    const a = before[i]; const b = after[i];
    if (a === undefined || b === undefined) throw new Error("Missing pixel");
    if (b - a > 10) increases += 1;
    if (a - b > 10) decreases += 1;
  }
  // Authored visibility threshold: at least 100 sky pixels change by >10/255
  // in each direction, excluding a uniform illumination change.
  expect(increases).toBeGreaterThan(100); expect(decreases).toBeGreaterThan(100);
});
