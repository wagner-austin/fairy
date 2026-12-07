/** The bear's page in real Chromium: real touches, the real pictures, the real clock, and a network that keeps some of them back. */
import { afterEach, expect, it } from "vitest";
import { commands } from "vitest/browser";

import { startBear } from "../../src/bear/entry.js";

const frame = (): Promise<void> => new Promise(resolve => { requestAnimationFrame(() => { resolve(); }); });

afterEach(async () => { await commands.releaseRequests(); });

it("refuses a page without a poster image, a canvas, an output and a progress bar", async () => {
  const doc = document.implementation.createHTMLDocument();
  for (const markup of ["", "<canvas></canvas><output></output><progress></progress>", "<img><canvas></canvas><output></output>", "<img><canvas></canvas><progress></progress>", "<img><output></output><progress></progress>", "<img><div></div><output></output><progress></progress>"]) {
    doc.body.innerHTML = markup;
    await expect(startBear(doc)).rejects.toThrow("FAIRY_BEAR_MARKUP");
  }
});

it("wakes him on the scenery and his breathing alone, keeps a touch until its pictures arrive, walks to a touch on the ground, and stops when disposed", async () => {
  // A slow network: neither the poster nor his wave arrives until it is let through, and the actions after the wave wait behind it.
  await commands.holdRequests("**/bear/poster.webp");
  await commands.holdRequests("**/bear/spr_wave_*");
  document.body.style.margin = "0";
  // The stage at half size, over its poster as on the page: a touch at 310, 265 is the stage's 620, 530.
  document.body.innerHTML = "<img src=\"/bear/poster.webp\" style=\"position:absolute;width:800px;height:360px\"><canvas style=\"position:relative;display:block;width:800px;height:360px\"></canvas><output>Waking the bear…</output><progress></progress>";
  const canvas = document.querySelector("canvas");
  const output = document.querySelector("output");
  const meter = document.querySelector("progress");
  if (canvas === null || output === null || meter === null) throw new Error("Test page missing its canvas, output or progress bar");
  const starting = startBear(document);
  // While the poster that shows him is still on its way, the page asks for nothing else: not the manifest, not one
  // picture, though the server would answer either at once. The whole line is the poster's.
  await new Promise(resolve => { setTimeout(resolve, 500); });
  expect(performance.getEntriesByType("resource").map(entry => new URL(entry.name).pathname).filter(path => path.startsWith("/bear/"))).toEqual([]);
  expect([meter.value, meter.max, output.textContent]).toEqual([0, 1, "Waking the bear…"]);
  await commands.passRequests("**/bear/poster.webp");
  const bear = await starting;
  expect([canvas.width, canvas.height]).toEqual([1600, 720]);
  expect({ ...canvas.dataset }).toEqual({ clip: "idle", picture: "0", facing: "front", x: "620" });
  expect([output.textContent, output.className, output.hidden]).toEqual(["Tap the bear to say hello. Tap the ground and he walks there.", "ready", false]);
  // The plate, three cut-outs and his sixteen breathing pictures are here, of 88 in all, and the bar says so.
  expect([meter.value, meter.max, meter.hidden]).toEqual([20, 88, false]);
  const context = canvas.getContext("2d");
  if (context === null) throw new Error("Expected the page's own canvas context");
  expect(context.getImageData(620, 530, 1, 1).data[3]).toBe(255);

  // He breathes by himself: twelve pictures a second, so within half a second he is past his first.
  await expect.poll(() => Number(canvas.dataset.picture), { timeout: 3000 }).toBeGreaterThan(2);
  expect(canvas.dataset.clip).toBe("idle");

  // A real touch on his belly, with his wave still on its way: the hint goes, the page says in words why he
  // does not wave, and he goes on breathing for as long as it takes.
  await commands.touchTap(310, 265);
  await expect.poll(() => [output.textContent, output.hidden, output.className], { timeout: 3000 }).toEqual(["His pictures for that are still arriving: 20 of 88.", false, ""]);
  await new Promise(resolve => { setTimeout(resolve, 1500); });
  expect([canvas.dataset.clip, canvas.dataset.x, meter.value]).toEqual(["idle", "620", 20]);

  // The wave arrives: he waves where he stands, with nothing more asked of the finger, and the words go.
  await commands.passRequests("**/bear/spr_wave_*");
  await expect.poll(() => [canvas.dataset.clip, output.hidden], { timeout: 5000 }).toEqual(["wave", true]);
  expect([canvas.dataset.facing, canvas.dataset.x]).toEqual(["front", "620"]);

  // A real touch on the ground to his right, the stage's 1100: he finishes the wave, turns and walks toward it.
  await commands.touchTap(550, 345);
  expect(canvas.dataset.clip).toBe("wave");
  await expect.poll(() => canvas.dataset.facing, { timeout: 6000 }).toBe("right");
  await expect.poll(() => canvas.dataset.clip, { timeout: 3000 }).toBe("walkR");
  await expect.poll(() => Number(canvas.dataset.x), { timeout: 3000 }).toBeGreaterThan(700);

  // Every picture arrives in the end, and the bar goes.
  await bear.loaded;
  expect([meter.value, meter.max, meter.hidden, output.hidden]).toEqual([88, 88, true, true]);

  // The page grows: the canvas takes the pixels its new size needs, here one and a half for each stage pixel.
  canvas.style.width = "2400px"; canvas.style.height = "1080px";
  window.dispatchEvent(new Event("resize"));
  expect([canvas.width, canvas.height]).toEqual([2400, 1080]);
  await frame();
  expect(context.getImageData(2399, 1079, 1, 1).data[3]).toBe(255);

  // Disposed mid-walk: he stops where he is, and neither a touch nor a resize reaches the page.
  bear.dispose();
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
}, 60000);
