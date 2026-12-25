/** Real touches, real art, and postponed arrivals through the page's own lifecycle. */
import { afterEach, expect, it } from "vitest";
import { commands } from "vitest/browser";
import { BEAR_COMPANION_ID, DEFAULT_COMPANIONS } from "../../src/companions/bear.js";
import { startCompanion } from "../../src/companions/engine.js";

const frame = (): Promise<void> => new Promise(resolve => { requestAnimationFrame(() => { resolve(); }); });
afterEach(async () => { await commands.releaseRequests(); });

it("requires a poster, canvas and progress bar, without requiring text or buttons", async () => {
  const doc = document.implementation.createHTMLDocument();
  for (const markup of ["", "<canvas></canvas><progress></progress>", "<img><canvas></canvas>", "<img><progress></progress>"]) {
    doc.body.innerHTML = markup;
    await expect(startCompanion(doc, DEFAULT_COMPANIONS, BEAR_COMPANION_ID)).rejects.toThrow("FAIRY_BEAR_MARKUP");
  }
});

it("runs lively cadence, waits for early taps, interrupts walks on direct bear tap, walks on ground taps, and disposes", async () => {
  await commands.holdRequests("**/bear/poster.webp");
  await commands.holdRequests("**/bear/spr_wave_*");
  document.body.style.margin = "0";
  document.body.innerHTML = '<img src="/bear/poster.webp" style="position:absolute;width:800px;height:360px"><canvas style="position:relative;width:800px;height:360px"></canvas><progress></progress>';
  const canvas = document.querySelector("canvas");
  const meter = document.querySelector("progress");
  if (!canvas || !meter) throw new Error("Missing canvas or meter");
  const starting = startCompanion(document, DEFAULT_COMPANIONS, BEAR_COMPANION_ID, { random: () => 0 });
  // No poster gate: bear art begins fetching immediately while poster.webp is still held, and never fetches sprites.json.
  await expect.poll(() => performance.getEntriesByType("resource").map(entry => new URL(entry.name).pathname).includes("/bear/clearing.webp"), { timeout: 5000 }).toBe(true);
  expect(performance.getEntriesByType("resource").map(entry => new URL(entry.name).pathname)).not.toContain("/bear/sprites.json");
  await commands.passRequests("**/bear/poster.webp");
  const bear = await starting;
  try {
    expect([canvas.width, canvas.height, canvas.dataset.x, canvas.dataset.cadence]).toEqual([1600, 720, "620", "lively"]);
    expect(meter.max).toBe(366);
    expect(meter.value).toBeGreaterThanOrEqual(20);
    expect(meter.hidden).toBe(false);
    await expect.poll(() => Number(canvas.dataset.picture), { timeout: 3000 }).toBeGreaterThan(2);
    await commands.touchTap(310, 265);
    await new Promise(resolve => { setTimeout(resolve, 500); });
    expect([canvas.dataset.clip, canvas.dataset.x]).toEqual(["idle", "620"]);
    await commands.passRequests("**/bear/spr_wave_*");
    await expect.poll(() => canvas.dataset.clip).toBe("wave");
    await bear.loaded;
    expect([meter.value, meter.max, meter.hidden]).toEqual([366, 366, true]);

    // Second direct tap on the bear plays his alternating notice reaction (look).
    await commands.touchTap(310, 265);
    await expect.poll(() => canvas.dataset.clip, { timeout: 4000 }).toBe("look");

    // Tap on the far right ground starts a walk right; tapping directly on the walking bear interrupts him mid-walk to notice you.
    await commands.touchTap(700, 345);
    await expect.poll(() => canvas.dataset.facing, { timeout: 4000 }).toBe("right");
    await commands.touchTap(Number(canvas.dataset.x) * 0.5, 265);
    await expect.poll(() => canvas.dataset.facing, { timeout: 4000 }).toBe("front");
    await expect.poll(() => canvas.dataset.clip, { timeout: 4000 }).toBe("wave");
    const interruptedX = Number(canvas.dataset.x);
    expect(interruptedX).toBeLessThan(1250);

    // Tap on the far left ground still walks him left across the clearing.
    await commands.touchTap(150, 345);
    await expect.poll(() => canvas.dataset.facing, { timeout: 5000 }).toBe("left");

    canvas.style.width = "2400px"; canvas.style.height = "1080px";
    window.dispatchEvent(new Event("resize"));
    expect([canvas.width, canvas.height]).toEqual([2400, 1080]);
    await frame();
    expect(canvas.getContext("2d")?.getImageData(2399, 1079, 1, 1).data[3]).toBe(255);
    bear.dispose();
    const stopped = { ...canvas.dataset };
    canvas.style.width = "800px"; canvas.style.height = "360px";
    window.dispatchEvent(new Event("resize"));
    await commands.touchTap(100, 345);
    await frame(); await frame();
    expect({ ...canvas.dataset }).toEqual(stopped);
    expect([canvas.width, canvas.height]).toEqual([2400, 1080]);
  } finally { bear.dispose(); }
}, 60000);
