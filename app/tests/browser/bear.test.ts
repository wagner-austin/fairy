/** The bear's page in real Chromium: real touches, the real pictures, the real clock. */
import { expect, it } from "vitest";
import { commands } from "vitest/browser";

import { startBear } from "../../src/bear/entry.js";

const frame = (): Promise<void> => new Promise(resolve => { requestAnimationFrame(() => { resolve(); }); });

it("refuses a page without a canvas and an output", async () => {
  const doc = document.implementation.createHTMLDocument();
  for (const markup of ["", "<canvas></canvas>", "<output></output>", "<div></div><output></output>"]) {
    doc.body.innerHTML = markup;
    await expect(startBear(doc)).rejects.toThrow("FAIRY_BEAR_MARKUP");
  }
});

it("wakes him standing, waves at a touch on him, walks to a touch on the ground, and stops when disposed", async () => {
  document.body.style.margin = "0";
  // The stage at half size: a touch at 310, 265 is the stage's 620, 530.
  document.body.innerHTML = "<canvas style=\"display:block;width:800px;height:360px\"></canvas><output>Waking the bear…</output>";
  const canvas = document.querySelector("canvas");
  const output = document.querySelector("output");
  if (canvas === null || output === null) throw new Error("Test page missing its canvas or output");
  const dispose = await startBear(document);
  expect([canvas.width, canvas.height]).toEqual([1600, 720]);
  expect({ ...canvas.dataset }).toEqual({ clip: "idle", picture: "0", facing: "front", x: "620" });
  expect([output.textContent, output.className, output.hidden]).toEqual(["Tap the bear to say hello. Tap the ground and he walks there.", "ready", false]);
  const context = canvas.getContext("2d");
  if (context === null) throw new Error("Expected the page's own canvas context");
  expect(context.getImageData(620, 530, 1, 1).data[3]).toBe(255);

  // He breathes by himself: twelve pictures a second, so within half a second he is past his first.
  await expect.poll(() => Number(canvas.dataset.picture), { timeout: 3000 }).toBeGreaterThan(2);
  expect(canvas.dataset.clip).toBe("idle");

  // A real touch on his belly: he waves where he stands, and the hint goes.
  await commands.touchTap(310, 265);
  await expect.poll(() => canvas.dataset.clip, { timeout: 3000 }).toBe("wave");
  expect([canvas.dataset.facing, canvas.dataset.x, output.hidden]).toEqual(["front", "620", true]);

  // A real touch on the ground to his right, the stage's 1100: he finishes the wave, turns and walks toward it.
  await commands.touchTap(550, 345);
  expect(canvas.dataset.clip).toBe("wave");
  await expect.poll(() => canvas.dataset.facing, { timeout: 6000 }).toBe("right");
  await expect.poll(() => canvas.dataset.clip, { timeout: 3000 }).toBe("walkR");
  await expect.poll(() => Number(canvas.dataset.x), { timeout: 3000 }).toBeGreaterThan(700);

  // The page grows: the canvas takes the pixels its new size needs, here one and a half for each stage pixel.
  canvas.style.width = "2400px"; canvas.style.height = "1080px";
  window.dispatchEvent(new Event("resize"));
  expect([canvas.width, canvas.height]).toEqual([2400, 1080]);
  await frame();
  expect(context.getImageData(2399, 1079, 1, 1).data[3]).toBe(255);

  // Disposed mid-walk: he stops where he is, and neither a touch nor a resize reaches the page.
  dispose();
  const stopped = { ...canvas.dataset };
  await new Promise(resolve => { setTimeout(resolve, 400); });
  canvas.style.width = "800px"; canvas.style.height = "360px";
  window.dispatchEvent(new Event("resize"));
  // A touch would hide the hint again, were the page still listening.
  output.hidden = false;
  await commands.touchTap(100, 345);
  await frame(); await frame();
  expect({ ...canvas.dataset }).toEqual(stopped);
  expect([canvas.width, canvas.height]).toEqual([2400, 1080]);
  expect(output.hidden).toBe(false);
}, 40000);
