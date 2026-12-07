/**
 * The bear's page when the server has lost one of his pictures, in real Chromium.
 *
 * Each case refuses a picture this document has not fetched before, so the
 * refusal is what the page's own request meets: the breathing first, and in
 * the second case the look, which the first never reached.
 */
import { afterEach, expect, it } from "vitest";
import { commands } from "vitest/browser";

import { startBear } from "../../src/bear/entry.js";

interface Page { readonly canvas: HTMLCanvasElement; readonly output: HTMLOutputElement; readonly meter: HTMLProgressElement }

/** The page's markup, the stage at half size. */
function page(): Page {
  document.body.style.margin = "0";
  document.body.innerHTML = "<canvas style=\"display:block;width:800px;height:360px\"></canvas><output>Waking the bear…</output><progress></progress>";
  const canvas = document.querySelector("canvas");
  const output = document.querySelector("output");
  const meter = document.querySelector("progress");
  if (canvas === null || output === null || meter === null) throw new Error("Test page missing its canvas, output or progress bar");
  return { canvas, output, meter };
}

afterEach(async () => { await commands.releaseRequests(); });

it("does not wake him without every picture of his breathing, and names the one it could not load", async () => {
  await commands.refuseRequests("**/bear/spr_idle_03.webp");
  const { canvas, output, meter } = page();
  await expect(startBear(document)).rejects.toThrow("FAIRY_BEAR_ART: /bear/spr_idle_03.webp could not be loaded. Reload the page to fetch it again.");
  // Nothing was drawn and no hint was given: the page still says it is waking him, with how far that got if any
  // picture arrived before the refusal did, and that is short of the twenty he needs.
  expect(canvas.dataset.clip).toBeUndefined();
  expect([canvas.width, canvas.height]).toEqual([300, 150]);
  expect(output.textContent).toMatch(/^Waking the bear(…|: \d+ of 88 pictures)$/);
  expect(meter.value).toBeLessThan(20);
});

it("wakes him and keeps him answering touches when a later picture is lost, and names that picture", async () => {
  await commands.refuseRequests("**/bear/spr_look_07.webp");
  const { canvas, output, meter } = page();
  const bear = await startBear(document);
  await expect(bear.loaded).rejects.toThrow("FAIRY_BEAR_ART: /bear/spr_look_07.webp could not be loaded. Reload the page to fetch it again.");
  // Everything before his look arrived, 4 + 16 + 24 + 2 + 12 + 2 + 12 = 72, and the bar stays to show some did not.
  expect(meter.value).toBeGreaterThanOrEqual(72);
  expect(meter.value).toBeLessThan(88);
  expect(meter.hidden).toBe(false);
  // The pictures that arrived after he woke left the hint alone.
  expect([output.textContent, output.hidden]).toEqual(["Tap the bear to say hello. Tap the ground and he walks there.", false]);
  // He is no less awake for it: a real touch on his belly and he waves.
  await commands.touchTap(310, 265);
  await expect.poll(() => canvas.dataset.clip, { timeout: 3000 }).toBe("wave");
  bear.dispose();
});
