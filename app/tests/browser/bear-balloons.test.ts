import { afterEach, expect, it } from "vitest";
import { commands } from "vitest/browser";
import { startBear } from "../../src/bear/entry.js";
import { openBear } from "../../src/bear/page.js";
import { loadBalloons } from "../../src/balloons/scene.js";
import { ClearingBalloons } from "../../src/balloons/clearing.js";

const frame = (): Promise<void> => new Promise(resolve => requestAnimationFrame(() => resolve()));
function markup(): HTMLCanvasElement {
  document.body.style.margin = "0";
  document.body.innerHTML = '<img src="/bear/poster.webp"><canvas style="width:800px;height:360px;position:absolute;left:0;top:0"></canvas><output></output><progress></progress><button data-action="sit" hidden>Sit</button><p role="alert" hidden></p>';
  const canvas = document.querySelector("canvas");
  if (!canvas) throw new Error("Missing canvas");
  return canvas;
}
afterEach(async () => { await commands.releaseRequests(); });

it("shares the clearing with interactive foil while bear controls still work", async () => {
  const canvas = markup();
  const bear = await startBear(document);
  const art = await loadBalloons("/balloons");
  bear.addBalloons(art);
  try {
    await bear.loaded;
    const context = canvas.getContext("2d");
    if (!context) throw new Error("Missing context");
    const banner = (): number[] => [...context.getImageData(520, 0, 600, 330).data];
    const before = banner();
    // H's upper left stroke, mapped from original photo coordinates into clearing.
    await commands.pointerSwipe((524 + 312 * .46) / 2, (-25 + 360 * .46) / 2,
      (524 + 440 * .46) / 2, (-25 + 400 * .46) / 2);
    await frame(); await frame();
    expect(canvas.dataset.x).toBe("620");
    expect(canvas.dataset.balloons).toBe("ready");
    expect(banner().filter((value, index) => value !== before[index]).length).toBeGreaterThan(100);
    canvas.dispatchEvent(new PointerEvent("pointermove", { pointerId: 99, clientX: 20, clientY: 20 }));
    window.dispatchEvent(new Event("blur"));
    document.dispatchEvent(new Event("visibilitychange"));
    await commands.touchTap(310, 265);
    await expect.poll(() => canvas.dataset.clip).toBe("wave");
    document.querySelector("button")?.click();
    await expect.poll(() => canvas.dataset.posture, { timeout: 6000 }).toBe("sitting");
  } finally { bear.dispose(); }
}, 30000);

it("loads the birthday decoration through the real page boundary", async () => {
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
  expect(layer.touch(1, { x: 10, y: 700 }, true)).toBe(false);
  expect(layer.touch(1, { x: 10, y: 700 }, false)).toBe(false);
  expect(layer.touch(1, { x: 524 + 312 * .46, y: -25 + 360 * .46 }, true)).toBe(true);
  layer.world.advance(.1);
  expect(layer.world.bodies.some(body => Math.hypot(body.vx, body.vy) > 1)).toBe(true);
  layer.release(1);
  expect(layer.touch(1, { x: 650, y: 150 }, false)).toBe(false);
  layer.releaseAll();
  for (let step = 0; step < 2400; step++) layer.world.advance(1 / 120);
  expect(layer.world.bodies.every(body => Math.hypot(body.x - body.letter.x, body.y - body.letter.y) < 1)).toBe(true);
});
