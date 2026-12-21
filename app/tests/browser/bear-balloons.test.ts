import { afterEach, expect, it } from "vitest";
import { commands } from "vitest/browser";
import { startBear } from "../../src/bear/entry.js";
import { openBear } from "../../src/bear/page.js";
import { Happening, decodeReport } from "../../src/bear/report.js";
import { loadBalloons } from "../../src/balloons/scene.js";
import { ClearingBalloons } from "../../src/balloons/clearing.js";

const frame = (): Promise<void> => new Promise(resolve => requestAnimationFrame(() => resolve()));
function markup(): HTMLCanvasElement {
  document.body.style.margin = "0";
  document.body.innerHTML = '<img src="/bear/poster.webp"><canvas style="width:800px;height:360px;position:absolute;left:0;top:0;touch-action:none"></canvas><progress></progress><p role="alert" hidden></p>';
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
    // M's left stroke in the left-aligned Christmas banner.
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

it("loads the Christmas banner decoration through the real page boundary with content-versioned sprites and no beacons when sinkless", async () => {
  await commands.collectRequests("**/api/client-log");
  const canvas = markup();
  openBear(document, window, { birthday: true, assetVersion: "v1" });
  await expect.poll(() => canvas.dataset.balloons, { timeout: 15000 }).toBe("ready");
  expect(document.querySelector("[role=alert]")?.hasAttribute("hidden")).toBe(true);
  window.dispatchEvent(new PageTransitionEvent("pagehide"));
  await new Promise(resolve => { setTimeout(resolve, 150); });
  expect(await commands.collectedRequests()).toEqual([]);
});

it("starts balloon loading after waking and reports a balloon sprite failure exactly once without an unhandled rejection", async () => {
  await commands.collectRequests("**/api/client-log");
  await commands.holdRequests("**/bear/clearing.webp?v=vfail");
  await commands.refuseRequests("**/balloons/sprites/01_M.png?v=vfail");
  document.body.style.margin = "0";
  document.body.innerHTML = "<img src=\"/bear/poster.webp?v=vfail\" style=\"position:absolute;width:800px;height:360px\"><canvas style=\"position:relative;display:block;width:800px;height:360px\"></canvas><progress></progress><p role=\"alert\" hidden></p><iframe style=\"border:0;width:320px;height:200px\"></iframe>";
  const win = document.querySelector("iframe")?.contentWindow;
  const alert = document.querySelector("[role=alert]");
  if (win === null || win === undefined || alert === null) throw new Error("Missing test frame or alert");
  openBear(document, win, { birthday: true, assetVersion: "vfail", reportSink: "/api/client-log" });
  await new Promise(resolve => { setTimeout(resolve, 250); });
  const whileHeld = (await commands.collectedRequests()).map(decodeReport);
  expect(whileHeld.some(report => report.happening === Happening.Failed)).toBe(false);
  await commands.passRequests("**/bear/clearing.webp?v=vfail");
  const collected: ReturnType<typeof decodeReport>[] = [...whileHeld];
  await expect.poll(async () => {
    for (const line of await commands.collectedRequests()) collected.push(decodeReport(line));
    return collected.some(report => report.happening === Happening.Failed);
  }, { timeout: 15000 }).toBe(true);
  await new Promise(resolve => { setTimeout(resolve, 250); });
  for (const line of await commands.collectedRequests()) collected.push(decodeReport(line));
  const visit = collected.filter(report => report.happening === Happening.Opened).at(-1)?.visit;
  const mine = collected.filter(report => report.visit === visit);
  const failures = mine.filter(report => report.happening === Happening.Failed);
  expect(failures).toHaveLength(1);
  expect(failures[0]?.message).toContain("BALLOON_SPRITE");
  expect(alert.hasAttribute("hidden")).toBe(false);
  win.dispatchEvent(new PageTransitionEvent("pagehide"));
});

it("keeps held touch momentum bounded and releases decoration contacts", async () => {
  const art = await loadBalloons("/balloons");
  const layer = new ClearingBalloons(art);
  expect(layer.touch(1, { x: 10, y: 700 }, true)).toBe("none");
  expect(layer.touch(1, { x: 10, y: 700 }, false)).toBe("none");
  expect(layer.touch(1, { x: 30, y: 700 }, false)).toBe("none");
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
    // Walk left across the clearing (stage x ~240 -> client x 120) so the carried heart sweeps through the banner letters.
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

it("automatically grabs the dangling heart string when walking straight under it", async () => {
  const canvas = markup();
  const bear = await startBear(document, () => 0.1);
  const art = await loadBalloons("/balloons");
  bear.addBalloons(art);
  try {
    await bear.loaded;
    // Tap the ground directly beneath the heart (rather than past it) so he decelerates into the string.
    await commands.touchTap(Number(canvas.dataset.heartX) * 0.5, 320);
    await expect.poll(() => canvas.dataset.carrying, { timeout: 15000 }).toBe("true");
    expect(canvas.dataset.heart).toBe("carried");
  } finally { bear.dispose(); }
}, 30000);

it("acquires the string during stopR when carry clips finish arriving mid-deceleration", async () => {
  await commands.holdRequests("**/bear/spr_carryIdle_00.webp?v=vstop");
  const canvas = markup();
  const bear = await startBear(document, () => 0.1, "vstop");
  const art = await loadBalloons("/balloons", "vstop");
  bear.addBalloons(art);
  try {
    // Walk straight under the heart while carry clips are still waiting on spr_carryIdle_00.webp.
    await commands.touchTap(Number(canvas.dataset.heartX) * 0.5, 320);
    await expect.poll(() => canvas.dataset.clip, { timeout: 15000 }).toBe("stopR");
    await commands.passRequests("**/bear/spr_carryIdle_00.webp?v=vstop");
    await expect.poll(() => canvas.dataset.carrying, { timeout: 15000 }).toBe("true");
    expect(canvas.dataset.heart).toBe("carried");
  } finally { bear.dispose(); }
}, 30000);

it("drags the balloon by its string with real mouse pointer events to attach, anchor, and re-drag from both states", async () => {
  const canvas = markup();
  const bear = await startBear(document, () => 0);
  const art = await loadBalloons("/balloons");
  bear.addBalloons(art);
  try {
    await bear.loaded;
    await frame();
    const toClient = (sx: number, sy: number): readonly [number, number] => [sx * 0.5, sy * 0.5];
    const stringNow = (): readonly [number, number] => toClient(Number(canvas.dataset.stringX), Number(canvas.dataset.stringY));

    // Grab only on the string: dragging the heart body itself never anchors or attaches.
    const [hx, hy] = toClient(Number(canvas.dataset.heartX), Number(canvas.dataset.heartY));
    await commands.pointerSwipe(hx, hy, 310, 250);
    await frame();
    expect(canvas.dataset.heart).toBe("free");
    expect(canvas.dataset.carrying).toBe("false");

    // 1) Mouse drag from string onto the bear attaches.
    const [s1x, s1y] = stringNow();
    await commands.pointerSwipe(s1x, s1y, 310, 253);
    await expect.poll(() => canvas.dataset.heart).toBe("carried");
    expect(canvas.dataset.carrying).toBe("true");
    expect(canvas.dataset.clip).toBe("carryIdle");
    await expect.poll(() => Math.abs(Number(canvas.dataset.stringX) - 525)).toBeLessThan(12);

    // 2) Mouse re-drag from attached (carried) state to open meadow anchors.
    const [s2x, s2y] = stringNow();
    await commands.pointerSwipe(s2x, s2y, 520, 250);
    await expect.poll(() => canvas.dataset.heart).toBe("anchored");
    expect(canvas.dataset.carrying).toBe("false");
    expect(Math.abs(Number(canvas.dataset.anchorX) - 1040)).toBeLessThan(8);
    expect(Math.abs(Number(canvas.dataset.anchorY) - 500)).toBeLessThan(8);
    await expect.poll(() => Math.hypot(Number(canvas.dataset.stringX) - 1040, Number(canvas.dataset.stringY) - 500)).toBeLessThan(12);

    // 3) Mouse re-drag from anchored state to a second anchor spot, then back onto the bear.
    const [s3x, s3y] = stringNow();
    await commands.pointerSwipe(s3x, s3y, 590, 240);
    await expect.poll(() => Math.abs(Number(canvas.dataset.anchorX) - 1180)).toBeLessThan(8);
    expect(canvas.dataset.heart).toBe("anchored");
    await expect.poll(() => Math.hypot(Number(canvas.dataset.stringX) - 1180, Number(canvas.dataset.stringY) - 480)).toBeLessThan(12);
    const [s4x, s4y] = stringNow();
    await commands.pointerSwipe(s4x, s4y, 310, 253);
    await expect.poll(() => canvas.dataset.heart).toBe("carried");
    expect(canvas.dataset.carrying).toBe("true");
  } finally { bear.dispose(); }
}, 45000);

it("drags the balloon by its string with real touch events for attach, anchor, cancel, seated attach, and poke", async () => {
  const canvas = markup();
  let choice = 0.9;
  const bear = await startBear(document, () => choice);
  const art = await loadBalloons("/balloons");
  bear.addBalloons(art);
  try {
    await bear.loaded;
    await frame();
    const toClient = (sx: number, sy: number): readonly [number, number] => [sx * 0.5, sy * 0.5];
    const stringNow = (): readonly [number, number] => toClient(Number(canvas.dataset.stringX), Number(canvas.dataset.stringY));

    // 1) Touch drag from free string to open meadow anchors.
    const [s1x, s1y] = stringNow();
    await commands.touchDrag(s1x, s1y, 500, 260);
    await expect.poll(() => canvas.dataset.heart).toBe("anchored");
    expect(canvas.dataset.carrying).toBe("false");
    expect(Math.abs(Number(canvas.dataset.anchorX) - 1000)).toBeLessThan(8);
    await expect.poll(() => Math.hypot(Number(canvas.dataset.stringX) - 1000, Number(canvas.dataset.stringY) - 520)).toBeLessThan(12);

    // 2) Sit bear down, then touch re-drag from anchored state onto the seated bear so he stands up carrying.
    await commands.touchTap(310, 265);
    await expect.poll(() => canvas.dataset.posture, { timeout: 6000 }).toBe("sitting");
    const [s2x, s2y] = stringNow();
    await commands.touchDrag(s2x, s2y, 310, 280);
    await expect.poll(() => canvas.dataset.heart).toBe("carried");
    expect(canvas.dataset.carrying).toBe("true");
    await expect.poll(() => canvas.dataset.posture, { timeout: 6000 }).toBe("standing");
    expect(canvas.dataset.carrying).toBe("true");
    await expect.poll(() => Math.abs(Number(canvas.dataset.stringX) - 525)).toBeLessThan(12);

    // 3) Native touchCancel (pointercancel + lostpointercapture) over bear anchors without attaching.
    const [s3x, s3y] = stringNow();
    await commands.touchDragCancel(s3x, s3y, 310, 253);
    await expect.poll(() => canvas.dataset.heart).toBe("anchored");
    expect(canvas.dataset.carrying).toBe("false");

    // 4) Touch re-drag from anchored state back onto the bear, then poke triggers quick plush dent.
    choice = 0;
    const [s4x, s4y] = stringNow();
    await commands.touchDrag(s4x, s4y, 310, 253);
    await expect.poll(() => canvas.dataset.heart).toBe("carried");
    expect(canvas.dataset.carrying).toBe("true");
    await expect.poll(() => Math.abs(Number(canvas.dataset.stringX) - 525)).toBeLessThan(12);
    let peakPoke = 0;
    let watching = true;
    const watchPoke = (): void => {
      peakPoke = Math.max(peakPoke, Number(canvas.dataset.poke ?? "0"));
      if (watching) requestAnimationFrame(watchPoke);
    };
    requestAnimationFrame(watchPoke);
    // Poke the bear's clear right-side torso/belly away from the left-side paw string.
    await commands.touchTap((Number(canvas.dataset.x) + 40) * 0.5, 280);
    await expect.poll(() => peakPoke).toBeGreaterThan(0);
    watching = false;
    await expect.poll(() => Number(canvas.dataset.poke ?? "1")).toBe(0);
  } finally { bear.dispose(); }
}, 45000);
