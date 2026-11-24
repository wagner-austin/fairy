import { expect, it } from "vitest";
import { drawFigure } from "../../src/storybook/figure.js";
import { loadPaintings } from "../../src/storybook/scene.js";

it("keeps side glances much quieter than a full blink across display scales", async () => {
  const art = await loadPaintings();
  for (const scale of [0.5, 1, 2]) {
    const canvas = document.createElement("canvas");
    canvas.width = 120 * scale; canvas.height = 60 * scale;
    const c = canvas.getContext("2d", { willReadFrequently: true });
    if (c === null) throw new Error("Expected a real canvas");
    c.setTransform(scale, 0, 0, scale, -620 * scale, -620 * scale);
    const pixels = (frame: number): Uint8ClampedArray => {
      c.clearRect(620, 620, 120, 60);
      drawFigure(c, art.fairy, art.expressions, frame, 0);
      return c.getImageData(0, 0, canvas.width, canvas.height).data;
    };
    const master = pixels(6);
    const difference = (frame: number): number => {
      const actual = pixels(frame);
      return actual.reduce((sum, value, index) => {
        const before = master[index];
        if (before === undefined) throw new Error("Mismatched eye raster dimensions");
        return sum + Math.abs(value - before);
      }, 0);
    };
    const blink = difference(7);
    expect(blink).toBeGreaterThan(1000 * scale * scale);
    for (const frame of [9, 11]) {
      // An artistic bound: a glance changes at most one fifth of the eye-region
      // contrast of closing the eyelids, rather than swapping to a different eye.
      expect(difference(frame), `frame ${String(frame)}, scale ${String(scale)}`).toBeLessThan(blink * 0.2);
      expect(difference(frame)).toBeGreaterThan(0);
    }
    expect(pixels(9)).not.toEqual(pixels(11));
  }
});

it("leaves untouched facial features pixel-identical instead of repainting them", async () => {
  const art = await loadPaintings();
  const canvas = document.createElement("canvas"); canvas.width = 1080; canvas.height = 1350;
  const c = canvas.getContext("2d", { willReadFrequently: true });
  if (c === null) throw new Error("Expected a real canvas");
  drawFigure(c, art.fairy, art.expressions, 6, 0);
  const eyes = c.getImageData(650, 638, 56, 27).data;
  const mouth = c.getImageData(664, 670, 35, 25).data;
  for (const frame of [7, 8, 9, 10, 11]) {
    c.clearRect(0, 0, 1080, 1350); drawFigure(c, art.fairy, art.expressions, frame, 0);
    if (frame === 10) expect(c.getImageData(650, 638, 56, 27).data).toEqual(eyes);
    else expect(c.getImageData(664, 670, 35, 25).data).toEqual(mouth);
  }
});

it("disables native tap tint on the delivered controls without hiding keyboard focus", async () => {
  const response = await fetch("/storybook.html");
  expect(response.ok).toBe(true);
  const markup = new DOMParser().parseFromString(await response.text(), "text/html");
  const frame = document.createElement("iframe"); document.body.append(frame);
  const doc = frame.contentDocument;
  if (doc === null) throw new Error("Expected a real iframe document");
  doc.documentElement.replaceWith(doc.importNode(markup.documentElement, true));
  try {
    for (const selector of ["canvas", "button"]) {
      const control = doc.querySelector(selector);
      if (control === null || doc.defaultView === null) throw new Error("Expected delivered controls");
      const style = doc.defaultView.getComputedStyle(control);
      expect(style.getPropertyValue("-webkit-tap-highlight-color")).toBe("rgba(0, 0, 0, 0)");
      expect(style.userSelect).toBe("none");
    }
    const button = doc.querySelector("button");
    if (button === null || doc.defaultView === null) throw new Error("Expected greeting button");
    button.focus();
    const focus = doc.defaultView.getComputedStyle(button);
    expect(focus.outlineStyle).not.toBe("none");
    expect(Number.parseFloat(focus.outlineWidth)).toBeGreaterThanOrEqual(2);
  } finally { frame.remove(); }
});
