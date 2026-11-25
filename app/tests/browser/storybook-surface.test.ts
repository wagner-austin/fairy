import { expect, it } from "vitest";
import { composeHeadTransition, headLayers, transitionHead } from "../../src/storybook/turns.js";
import { loadPaintings } from "../../src/storybook/scene.js";

it("uses one raster path for held and moving heads and preserves their opacity", async () => {
  const art = await loadPaintings(); const atlas = headLayers(art.fairy, art.expressions);
  const canvas = document.createElement("canvas");
  composeHeadTransition(canvas, atlas, 5, 6, 1);
  const reference = document.createElement("canvas"); reference.width = 512; reference.height = 200;
  const referenceContext = reference.getContext("2d", { willReadFrequently: true });
  if (referenceContext === null) throw new Error("Expected real canvas");
  referenceContext.drawImage(art.expressions, 0, 0, 512, 200, 0, 0, 512, 200);
  expect(canvas.toDataURL()).toBe(reference.toDataURL());
  expect(transitionHead(art.fairy, art.expressions, 6, 6, 0).toDataURL()).toBe(canvas.toDataURL());
  expect(transitionHead(art.fairy, art.expressions, 5, 6, 0.4)).toBe(transitionHead(art.fairy, art.expressions, 5, 6, 0.6));
  const held = canvas.toDataURL();
  composeHeadTransition(canvas, atlas, 5, 6, 0.5); expect(canvas.toDataURL()).not.toBe(held);
  const c = canvas.getContext("2d");
  if (c === null) throw new Error("Expected real canvas");
  // Dense interior hair is opaque in both real endpoints; blending must not
  // introduce the transparency loss of source-over weighted contributions.
  expect(c.getImageData(350, 100, 1, 1).data[3]).toBeGreaterThanOrEqual(252);
  const incompatible = document.createElement("canvas"); incompatible.getContext("webgl2");
  expect(() => composeHeadTransition(incompatible, atlas, 5, 6, 0.5)).toThrow("FAIRY_STUDY_TRANSITION_CANVAS");
});
