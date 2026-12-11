import { afterEach, expect, it } from "vitest";
import { commands } from "vitest/browser";
import { startBear } from "../../src/bear/entry.js";
import { openBear } from "../../src/bear/page.js";
import { loadBalloons } from "../../src/balloons/scene.js";
import { ClearingBalloons } from "../../src/balloons/clearing.js";

const frame = (): Promise<void> => new Promise(resolve => requestAnimationFrame(() => resolve()));
function markup(): HTMLCanvasElement {
  document.body.style.margin = "0";
  document.body.innerHTML = '<img src="/bear/poster.webp"><canvas style="width:800px;height:360px;position:absolute;left:0;top:0"></canvas><progress></progress><p role="alert" hidden></p>';
  const canvas = document.querySelector("canvas");
  if (!canvas) throw new Error("Missing canvas");
  return canvas;
}
afterEach(async () => { await commands.releaseRequests(); });

it("shares the clearing with interactive foil while bear controls still work", async () => {
  const canvas = markup();
  let choice = 0;
  const bear = await startBear(document, () => choice);
  const art = await loadBalloons("/balloons");
  bear.addBalloons(art);
  try {
    await bear.loaded;
    const context = canvas.getContext("2d");
    if (!context) throw new Error("Missing context");
    const banner = (): number[] => [...context.getImageData(60, 25, 1420, 340).data];
    const before = banner();
    // H's left stroke in the left-aligned graduation banner.
    await commands.pointerSwipe(55, 50, 110, 70);
    await frame(); await frame();
    expect(canvas.dataset.x).toBe("620");
    expect(canvas.dataset.balloons).toBe("ready");
    expect(banner().filter((value, index) => value !== before[index]).length).toBeGreaterThan(100);
    canvas.dispatchEvent(new PointerEvent("pointermove", { pointerId: 99, clientX: 20, clientY: 20 }));
    window.dispatchEvent(new Event("blur"));
    document.dispatchEvent(new Event("visibilitychange"));
    await commands.touchTap(310, 265);
    await expect.poll(() => canvas.dataset.clip).toBe("wave");
    choice = 0.9;
    await commands.touchTap(310, 265);
    await expect.poll(() => canvas.dataset.posture, { timeout: 6000 }).toBe("sitting");
  } finally { bear.dispose(); }
}, 30000);

it("loads the graduation decoration through the real page boundary", async () => {
  await commands.collectRequests("**/api/client-log");
  const canvas = markup();
  openBear(document, window, true);
  await expect.poll(() => canvas.dataset.balloons, { timeout: 15000 }).toBe("ready");
  expect(document.querySelector("[role=alert]")?.hasAttribute("hidden")).toBe(true);
  window.dispatchEvent(new PageTransitionEvent("pagehide"));
});

it("keeps held touch momentum bounded and releases decoration contacts", async () => {
  const art = await loadBalloons("/balloons");
  const layer = new ClearingBalloons(art);
  expect(layer.touch(1, { x: 10, y: 700 }, true)).toBe("none");
  expect(layer.touch(1, { x: 10, y: 700 }, false)).toBe("none");
  expect(layer.touch(1, { x: 110, y: 100 }, true)).toBe("pushed");
  expect(layer.touch(1, { x: 120, y: 100 }, false)).toBe("pushed");
  layer.world.advance(.1);
  expect(layer.world.bodies.some(body => Math.hypot(body.vx, body.vy) > 1)).toBe(true);
  layer.release(1);
  expect(layer.touch(1, { x: 650, y: 150 }, false)).toBe("none");
  layer.releaseAll();
  for (let step = 0; step < 2400; step++) layer.world.advance(1 / 120);
  expect(layer.world.bodies.every(body => Math.hypot(body.x - body.letter.x, body.y - body.letter.y) < 20)).toBe(true);
});

it("picks up the dangling heart string, scatters letters while carrying, releases on heart tap, and restores tapped letters", async () => {
  const canvas = markup();
  const bear = await startBear(document, () => 0.1);
  const art = await loadBalloons("/balloons");
  bear.addBalloons(art);
  try {
    await bear.loaded;
    expect(canvas.dataset.heart).toBe("free");
    expect(canvas.dataset.carrying).toBe("false");
    // Tap far right on the ground (stage x ~1400 -> client x 700 on 800x360 canvas) so the bear walks across the dangling string.
    await commands.touchTap(700, 320);
    await expect.poll(() => canvas.dataset.carrying, { timeout: 15000 }).toBe("true");
    expect(canvas.dataset.heart).toBe("carried");
    // Walk left across the clearing (stage x ~240 -> client x 120) so the carried heart sweeps through the graduation letters.
    await commands.touchTap(120, 320);
    await expect.poll(() => Number(canvas.dataset.scattered ?? "0"), { timeout: 15000 }).toBeGreaterThan(0);
    // Wait until the bear stops on the left, then tap the live carried heart to release it.
    await expect.poll(() => canvas.dataset.facing, { timeout: 15000 }).toBe("front");
    await commands.touchTap(Number(canvas.dataset.heartX) * 0.5, Number(canvas.dataset.heartY) * 0.5);
    await expect.poll(() => canvas.dataset.carrying, { timeout: 8000 }).toBe("false");
    await expect.poll(() => canvas.dataset.heart, { timeout: 12000 }).toBe("free");
    // Tap one scattered letter to restore only that letter.
    const beforeScattered = Number(canvas.dataset.scattered ?? "0");
    expect(beforeScattered).toBeGreaterThan(0);
    await commands.touchTap(Number(canvas.dataset.looseX) * 0.5, Number(canvas.dataset.looseY) * 0.5);
    await expect.poll(() => Number(canvas.dataset.scattered ?? "0"), { timeout: 8000 }).toBe(beforeScattered - 1);
  } finally { bear.dispose(); }
}, 45000);
