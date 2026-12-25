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

import { BEAR_COMPANION_ID, DEFAULT_COMPANIONS } from "../../src/companions/bear.js";
import { startCompanion } from "../../src/companions/engine.js";
import { IMAGE_RETRY_DELAYS_MS } from "../../src/image-load.js";

interface Page { readonly poster: HTMLImageElement; readonly canvas: HTMLCanvasElement; readonly meter: HTMLProgressElement }

/** The page's markup, the stage at half size over its poster. */
function page(posterUrl = "/bear/poster.webp"): Page {
  document.body.style.margin = "0";
  document.body.innerHTML = "<img style=\"position:absolute;width:800px;height:360px\"><canvas style=\"position:relative;display:block;width:800px;height:360px\"></canvas><progress></progress>";
  const poster = document.querySelector("img");
  const canvas = document.querySelector("canvas");
  const meter = document.querySelector("progress");
  if (poster === null || canvas === null || meter === null) throw new Error("Test page missing its poster, canvas or progress bar");
  poster.src = posterUrl;
  return { poster, canvas, meter };
}

afterEach(async () => { await commands.releaseRequests(); });

it("does not go on to his art without the poster, and names it", async () => {
  // Chromium can reuse decoded images across Vitest's isolated iframes. This
  // failure must make a fresh request, never inherit a successful poster.
  await commands.refuseRequests("**/bear/poster.webp?failure=poster");
  const { canvas } = page("/bear/poster.webp?failure=poster");
  await expect(startCompanion(document, DEFAULT_COMPANIONS, BEAR_COMPANION_ID)).rejects.toThrow("FAIRY_BEAR_ART: /bear/poster.webp could not be loaded. Reload the page to fetch it again.");
  expect(canvas.dataset.clip).toBeUndefined();
});

it("does not wake him without every picture of his breathing, and names the one it could not load", async () => {
  await commands.refuseRequests("**/bear/spr_idle_03.webp");
  const { canvas, meter } = page();
  const caught = await startCompanion(document, DEFAULT_COMPANIONS, BEAR_COMPANION_ID).catch((error: unknown) => error);
  expect(caught).toBeInstanceOf(Error);
  if (!(caught instanceof Error)) throw new Error("expected Error rejection");
  expect(caught.message).toBe("FAIRY_BEAR_ART: /bear/spr_idle_03.webp could not be loaded. Reload the page to fetch it again.");
  expect(caught.cause).toBeInstanceOf(Error);
  // Nothing was drawn and no hint was given: the page still says it is waking him, with how far that got if any
  // picture arrived before the refusal did, and that is short of the twenty he needs.
  expect(canvas.dataset.clip).toBeUndefined();
  expect([canvas.width, canvas.height]).toEqual([300, 150]);
  expect(meter.value).toBeLessThan(366);
  expect(await commands.requestAttempts("**/bear/spr_idle_03.webp")).toBe(IMAGE_RETRY_DELAYS_MS.length + 1);
});

it("wakes him and keeps him answering touches when a later picture is lost, and names that picture", async () => {
  await commands.refuseRequests("**/bear/spr_look_07.webp");
  const { poster, canvas, meter } = page();
  // The poster is on the page before the script starts, as it is on a quick connection.
  await poster.decode();
  const bear = await startCompanion(document, DEFAULT_COMPANIONS, BEAR_COMPANION_ID, { random: () => 0 });
  await expect(bear.loaded).rejects.toThrow("FAIRY_BEAR_ART: /bear/spr_look_07.webp could not be loaded. Reload the page to fetch it again.");
  expect(await commands.requestAttempts("**/bear/spr_look_07.webp")).toBe(IMAGE_RETRY_DELAYS_MS.length + 1);
  // The bar stays visible because the failed picture kept it short of 366.
  expect(meter.value).toBeGreaterThanOrEqual(20);
  expect(meter.value).toBeLessThan(366);
  expect(meter.hidden).toBe(false);
  // He is no less awake for it: a real touch on his belly and he waves.
  await commands.touchTap(310, 265);
  await expect.poll(() => canvas.dataset.clip, { timeout: 3000 }).toBe("wave");
  bear.dispose();
});

it("recovers from transient failures on a wake sprite and a later sprite and finishes loading the page", async () => {
  const wakePattern = "**/bear/spr_idle_03.webp?v=retry-transient";
  const laterPattern = "**/bear/spr_carryIdle_02.webp?v=retry-transient";
  await commands.failRequestsCount(wakePattern, 1, 502);
  await commands.failRequestsCount(laterPattern, 2, 502);
  const { poster, canvas, meter } = page("/bear/poster.webp?v=retry-transient");
  await poster.decode();
  const bear = await startCompanion(document, DEFAULT_COMPANIONS, BEAR_COMPANION_ID, { random: () => 0, assetVersion: "retry-transient" });
  try {
    await bear.loaded;
    expect(canvas.dataset.clip).toBe("idle");
    expect(meter.hidden).toBe(true);
    expect(await commands.requestAttempts(wakePattern)).toBe(2);
    expect(await commands.requestAttempts(laterPattern)).toBe(3);
  } finally {
    bear.dispose();
  }
});
