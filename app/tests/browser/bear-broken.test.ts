/**
 * The bear's page when the server has lost one of his pictures, in real Chromium.
 *
 * Each case refuses a picture this document has not fetched before, so the
 * refusal is what the page's own request meets: the poster first, then a
 * picture of his breathing, which the first case never reached, and last one
 * of his look, which the second never reached.
 */
import { afterEach, expect, it } from "vitest";
import { commands } from "vitest/browser";

import { startBear } from "../../src/bear/entry.js";

interface Page { readonly poster: HTMLImageElement; readonly canvas: HTMLCanvasElement; readonly output: HTMLOutputElement; readonly meter: HTMLProgressElement }

/** The page's markup, the stage at half size over its poster. */
function page(posterUrl = "/bear/poster.webp"): Page {
  document.body.style.margin = "0";
  document.body.innerHTML = "<img style=\"position:absolute;width:800px;height:360px\"><canvas style=\"position:relative;display:block;width:800px;height:360px\"></canvas><output>Waking the bear…</output><progress></progress>";
  const poster = document.querySelector("img");
  const canvas = document.querySelector("canvas");
  const output = document.querySelector("output");
  const meter = document.querySelector("progress");
  if (poster === null || canvas === null || output === null || meter === null) throw new Error("Test page missing its poster, canvas, output or progress bar");
  poster.src = posterUrl;
  return { poster, canvas, output, meter };
}

afterEach(async () => { await commands.releaseRequests(); });

it("does not go on to his art without the poster, and names it", async () => {
  // Chromium can reuse decoded images across Vitest's isolated iframes. This
  // failure must make a fresh request, never inherit a successful poster.
  await commands.refuseRequests("**/bear/poster.webp?failure=poster");
  const { canvas, output, meter } = page("/bear/poster.webp?failure=poster");
  await expect(startBear(document)).rejects.toThrow("FAIRY_BEAR_ART: /bear/poster.webp could not be loaded. Reload the page to fetch it again.");
  // Not one picture of the clearing was counted, and the page says what it said when it opened.
  expect(canvas.dataset.clip).toBeUndefined();
  expect([output.textContent, meter.value, meter.max]).toEqual(["Waking the bear…", 0, 1]);
});

it("does not wake him without every picture of his breathing, and names the one it could not load", async () => {
  await commands.refuseRequests("**/bear/spr_idle_03.webp");
  const { canvas, output, meter } = page();
  await expect(startBear(document)).rejects.toThrow("FAIRY_BEAR_ART: /bear/spr_idle_03.webp could not be loaded. Reload the page to fetch it again.");
  // Nothing was drawn and no hint was given: the page still says it is waking him, with how far that got if any
  // picture arrived before the refusal did, and that is short of the twenty he needs.
  expect(canvas.dataset.clip).toBeUndefined();
  expect([canvas.width, canvas.height]).toEqual([300, 150]);
  expect(output.textContent).toMatch(/^Waking the bear(…|: \d+ of 258 pictures)$/);
  expect(meter.value).toBeLessThan(20);
});

it("wakes him and keeps him answering touches when a later picture is lost, and names that picture", async () => {
  await commands.refuseRequests("**/bear/spr_look_07.webp");
  const { poster, canvas, output, meter } = page();
  // The poster is on the page before the script starts, as it is on a quick connection.
  await poster.decode();
  const bear = await startBear(document);
  await expect(bear.loaded).rejects.toThrow("FAIRY_BEAR_ART: /bear/spr_look_07.webp could not be loaded. Reload the page to fetch it again.");
  // Everything before his look arrived, 258 - 20 = 238, and the bar stays to show some did not.
  expect(meter.value).toBeGreaterThanOrEqual(238);
  expect(meter.value).toBeLessThan(258);
  expect(meter.hidden).toBe(false);
  // The pictures that arrived after he woke left the hint alone.
  expect([output.textContent, output.hidden]).toEqual(["Tap the bear to say hello. Tap the ground and he walks there.", false]);
  // He is no less awake for it: a real touch on his belly and he waves.
  await commands.touchTap(310, 265);
  await expect.poll(() => canvas.dataset.clip, { timeout: 3000 }).toBe("wave");
  bear.dispose();
});
