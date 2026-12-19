import { afterEach, expect, it } from "vitest";
import { commands } from "vitest/browser";
import { startBalloons } from "../../src/balloons/entry.js";
import { BALLOON_MANIFEST, BalloonScene, drawBalloons, loadBalloons } from "../../src/balloons/scene.js";
import type { BalloonArt } from "../../src/balloons/scene.js";
import { fixture } from "../balloons-fixture.js";

const frame = (): Promise<void> => new Promise(resolve => { requestAnimationFrame(() => { resolve(); }); });

async function art(): Promise<BalloonArt> {
  const image = new Image();
  image.src = "data:image/svg+xml," + encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" width="200" height="200"><rect width="200" height="200" fill="#b68a22"/></svg>');
  await image.decode();
  return { manifest: fixture(), images: new Map([["01_H", image], ["02_A", image]]) };
}

afterEach(async () => { await commands.releaseRequests(); });

it("renders fixed proportions and real touch moves letters, then disposes input", async () => {
  document.body.style.margin = "0";
  document.body.innerHTML = '<canvas style="touch-action:none;display:block"></canvas><output></output>';
  const running = await startBalloons(document, window, art);
  const { scene } = running;
  const { canvas } = scene;
  try {
    expect(canvas.width / canvas.height).toBe(1);
    const box = canvas.getBoundingClientRect();
    const ctx = canvas.getContext("2d");
    if (!ctx) throw new Error("Missing context");
    expect(ctx.getImageData(80, 80, 1, 1).data[3]).toBe(255);
    const initial = scene.world.bodies.map(body => body.x);
    canvas.dispatchEvent(new PointerEvent("pointermove", { pointerId: 99, clientX: 80, clientY: 80 }));
    canvas.dispatchEvent(new PointerEvent("pointerdown", { button: 2 }));
    expect(scene.world.bodies.map(body => body.x)).toEqual(initial);
    await commands.touchTap(box.left + 310 * box.width / 1200, box.top + 250 * box.height / 1200);
    await frame(); await frame();
    const [left, right] = scene.world.bodies;
    if (!left || !right) throw new Error("Missing bodies");
    expect(left.x).toBeLessThan(200);
    expect(right.x).toBeGreaterThan(320);
    expect(document.querySelector("output")?.hidden).toBe(true);
    window.dispatchEvent(new Event("resize"));
    window.dispatchEvent(new Event("blur"));
    document.dispatchEvent(new Event("visibilitychange"));
    canvas.dispatchEvent(new PointerEvent("pointercancel", { pointerId: 1 }));
    canvas.dispatchEvent(new PointerEvent("lostpointercapture", { pointerId: 1 }));
    running.dispose();
    const snapshot = scene.world.bodies.map(body => ({ x: body.x, y: body.y }));
    await commands.touchTap(80, 80); await frame();
    expect(scene.world.bodies.map(body => ({ x: body.x, y: body.y }))).toEqual(snapshot);
  } finally { running.dispose(); }
});

it("rejects missing page elements, unavailable contexts and incomplete art", async () => {
  for (const markup of ["", "<canvas></canvas>", "<output></output>"]) {
    const doc = document.implementation.createHTMLDocument(); doc.body.innerHTML = markup;
    await expect(startBalloons(doc, window, art)).rejects.toThrow("BALLOON_MARKUP");
  }
  const loaded = await art();
  const canvas = document.createElement("canvas"); canvas.getContext("webgl");
  expect(() => new BalloonScene(canvas, loaded)).toThrow("BALLOON_CANVAS");
  expect(() => new BalloonScene(document.createElement("canvas"), { ...loaded, images: new Map() })).toThrow("BALLOON_IMAGE");
  const images = new Map(loaded.images);
  const scene = new BalloonScene(document.createElement("canvas"), { ...loaded, images });
  images.clear();
  expect(() => scene.draw()).toThrow("BALLOON_IMAGE");
});

it("surfaces real missing-network sprite errors", async () => {
  await expect(loadBalloons("/missing-balloon-sprites")).rejects.toThrow("BALLOON_SPRITE");
});

it("recovers from transient failures on a balloon sprite via the shared image retry loader", async () => {
  const heartPattern = "**/balloons/sprites/15_HEART.png?v=retry-balloon";
  await commands.failRequestsCount(heartPattern, 2, 502);
  const loaded = await loadBalloons("/balloons", "retry-balloon");
  expect(loaded.images.size).toBe(loaded.manifest.letters.length);
  expect(await commands.requestAttempts(heartPattern)).toBe(3);
});

it("loads every canonical sprite and rejects mismatched PNG dimensions", async () => {
  const loaded = await loadBalloons("/balloons");
  expect(loaded.images.size).toBe(loaded.manifest.letters.length);
  document.body.innerHTML = '<canvas style="touch-action:none"></canvas><output></output>';
  const running = await startBalloons(document, window);
  try {
    const before = running.scene.world.bodies.map(body => ({ x: body.x, y: body.y }));
    const box = running.scene.canvas.getBoundingClientRect();
    await commands.pointerSwipe(box.left + box.width * 0.15, box.top + box.height * 0.49,
      box.left + box.width * 0.85, box.top + box.height * 0.49);
    expect(running.scene.world.bodies.some((body, index) => {
      const prior = before[index];
      return prior !== undefined && Math.hypot(body.x - prior.x, body.y - prior.y) > 5;
    })).toBe(true);
    window.dispatchEvent(new Event("pagehide"));
  } finally { running.dispose(); }
  for (const axis of ["width", "height"] satisfies readonly ("width" | "height")[]) {
    const mismatched = {
      ...BALLOON_MANIFEST,
      letters: BALLOON_MANIFEST.letters.map(letter => ({ ...letter, [axis]: letter[axis] + 1 })),
    };
    await expect(loadBalloons("/balloons", "", mismatched)).rejects.toThrow("BALLOON_SIZE");
  }
});

it("treats heart-layer draws as a no-op when string rendering is off or no heart balloon exists", async () => {
  const loaded = await art();
  const canvas = document.createElement("canvas");
  canvas.width = 40;
  canvas.height = 40;
  const ctx = canvas.getContext("2d");
  if (!ctx) throw new Error("Missing context");
  const scene = new BalloonScene(canvas, loaded);
  drawBalloons(ctx, loaded, scene.world, false, "heart");
  drawBalloons(ctx, loaded, scene.world, true, "heart");
  expect([...ctx.getImageData(0, 0, 40, 40).data].every(channel => channel === 0)).toBe(true);
});
