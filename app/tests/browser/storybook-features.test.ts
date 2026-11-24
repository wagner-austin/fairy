import { expect, it } from "vitest";
import { composeFeature, featurePatch } from "../../src/storybook/features.js";
import { loadPaintings } from "../../src/storybook/scene.js";

it("feathers real eyelid edges while preserving their center and source-specific cache", async () => {
  const art = await loadPaintings(); const other = await loadPaintings();
  const source = { x: 762, y: 98, rx: 12, ry: 9 };
  const patch = featurePatch(art.expressions, source);
  expect(featurePatch(art.expressions, source)).toBe(patch);
  const second = featurePatch(other.expressions, source);
  expect(second).not.toBe(patch); expect(second.toDataURL()).toBe(patch.toDataURL());
  const c = patch.getContext("2d");
  const reference = document.createElement("canvas"); reference.width = 24; reference.height = 18;
  const r = reference.getContext("2d", { willReadFrequently: true });
  if (c === null || r === null) throw new Error("Expected real canvas");
  r.drawImage(art.expressions, 750, 89, 24, 18, 0, 0, 24, 18);
  expect(c.getImageData(12, 9, 1, 1).data).toEqual(r.getImageData(12, 9, 1, 1).data);
  expect(c.getImageData(0, 0, 1, 1).data[3]).toBe(0);
  // Near the outer edge the mask must soften the fully painted source skin.
  const original = r.getImageData(22, 9, 1, 1).data[3];
  const feathered = c.getImageData(22, 9, 1, 1).data[3];
  if (original === undefined || feathered === undefined) throw new Error("Missing real alpha sample");
  expect(feathered).toBeGreaterThan(0); expect(feathered).toBeLessThan(original * 0.5);
  const incompatible = document.createElement("canvas");
  if (incompatible.getContext("webgl2") === null) throw new Error("Expected real WebGL context");
  expect(() => composeFeature(incompatible, art.expressions, source)).toThrow("FAIRY_STUDY_FEATURE_CANVAS");
});
