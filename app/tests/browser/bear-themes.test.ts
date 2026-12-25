/** Browser tests for winter clearing + two-layer snow, synthetic theme extensibility, and winter balloon carry. */
import { afterEach, expect, it } from "vitest";
import { commands } from "vitest/browser";

import { loadBalloons } from "../../src/balloons/scene.js";
import { Director } from "../../src/bear/director.js";
import { BEAR_COMPANION_ID, DEFAULT_COMPANIONS } from "../../src/companions/bear.js";
import { startCompanion } from "../../src/companions/engine.js";
import { GROUND, Prop } from "../../src/bear/layout.js";
import { openBear } from "../../src/bear/page.js";
import { Scene, loadArt, picture } from "../../src/bear/scene.js";
import { DEFAULT_THEMES, WINTER_THEME } from "../../src/bear/themes.js";
import type { ThemeSpec } from "../../src/bear/themes.js";

interface Surface {
  readonly canvas: HTMLCanvasElement;
  readonly context: CanvasRenderingContext2D;
}

function surface(width = 1600, height = 720): Surface {
  const canvas = document.createElement("canvas");
  canvas.width = width;
  canvas.height = height;
  const context = canvas.getContext("2d", { willReadFrequently: true });
  if (context === null) throw new Error("Expected a real 2D canvas");
  return { canvas, context };
}

function markup(): HTMLCanvasElement {
  document.body.style.margin = "0";
  document.body.innerHTML =
    '<img src="/winter/winter-poster.webp"><canvas style="width:800px;height:360px;position:absolute;left:0;top:0"></canvas><progress></progress><p role="alert" hidden></p>';
  const canvas = document.querySelector("canvas");
  if (!(canvas instanceof HTMLCanvasElement)) throw new Error("Missing canvas");
  return canvas;
}

function differing(a: Uint8ClampedArray, b: Uint8ClampedArray): number {
  let count = 0;
  for (let i = 0; i < a.length; i += 4) {
    if (a[i] !== b[i] || a[i + 1] !== b[i + 1] || a[i + 2] !== b[i + 2]) count += 1;
  }
  return count;
}

afterEach(async () => { await commands.releaseRequests(); });

it("renders the winter clearing with animated snow, no summer cut-outs, and a matching winter poster", async () => {
  const { art, rest } = await loadArt(() => undefined, "/bear", "vwinter1", undefined, undefined, { theme: "winter" });
  await rest;
  expect(art.theme).toBe(WINTER_THEME);
  expect([art.plate.naturalWidth, art.plate.naturalHeight]).toEqual([3200, 1440]);
  expect(art.props.size).toBe(0);

  const director = new Director(art.manifest, GROUND, clip => art.frames.has(clip));
  const { canvas, context } = surface();
  const scene = new Scene(canvas, art, director);
  scene.draw(0);
  const atZero = new Uint8ClampedArray(context.getImageData(0, 0, 1600, 720).data);
  scene.draw(1.5);
  const atLater = new Uint8ClampedArray(context.getImageData(0, 0, 1600, 720).data);
  // Non-advancing timestamp keeps snow positions steady without error.
  scene.draw(1.0);
  const atBackstep = new Uint8ClampedArray(context.getImageData(0, 0, 1600, 720).data);
  expect(differing(atZero, atLater)).toBeGreaterThan(200);
  expect(differing(atLater, atBackstep)).toBe(0);

  // Verify winter-poster.webp matches Scene.draw(0) in winter theme.
  const poster = await picture("/winter/winter-poster.webp");
  expect([poster.naturalWidth, poster.naturalHeight]).toEqual([2400, 1080]);
  const shown = surface();
  shown.context.imageSmoothingQuality = "high";
  shown.context.drawImage(poster, 0, 0, 1600, 720);
  const printed = shown.context.getImageData(0, 0, 1600, 720).data;
  let sum = 0;
  let count = 0;
  for (let y = 0; y < 720; y += 2) {
    for (let x = 0; x < 1600; x += 2) {
      for (let ch = 0; ch < 3; ch += 1) {
        const p = (y * 1600 + x) * 4 + ch;
        sum += Math.abs((printed[p] ?? 0) - (atZero[p] ?? 0));
        count += 1;
      }
    }
  }
  expect(sum / count).toBeLessThan(6);
}, 30000);

it("renders a synthetic theme added to the registry with no other edit, and refuses missing cut-out props", async () => {
  const synthetic: ThemeSpec = {
    id: "synthetic-aurora",
    plate: "winter-clearing",
    plateFolder: "/winter",
    cutouts: { behind: [], front: [] },
    createWeather: () => ({
      drawBack(c: CanvasRenderingContext2D): void {
        c.fillStyle = "rgb(255, 0, 255)";
        c.fillRect(20, 20, 12, 12);
      },
      drawMid(c: CanvasRenderingContext2D): void {
        c.fillStyle = "rgb(255, 255, 0)";
        c.fillRect(60, 20, 12, 12);
      },
      drawFront(c: CanvasRenderingContext2D): void {
        c.fillStyle = "rgb(0, 255, 255)";
        c.fillRect(100, 20, 12, 12);
      },
    }),
  };
  const themes = DEFAULT_THEMES.withTheme(synthetic);
  const { art, rest } = await loadArt(() => undefined, "/bear", "vwinter2", undefined, undefined, {
    theme: "synthetic-aurora",
    themes,
  });
  await rest;
  const director = new Director(art.manifest, GROUND, clip => art.frames.has(clip));
  const { canvas, context } = surface();
  new Scene(canvas, art, director).draw(0);
  expect([...context.getImageData(26, 26, 1, 1).data]).toEqual([255, 0, 255, 255]);
  expect([...context.getImageData(66, 26, 1, 1).data]).toEqual([255, 255, 0, 255]);
  expect([...context.getImageData(106, 26, 1, 1).data]).toEqual([0, 255, 255, 255]);

  // Missing cut-out prop fails closed with FAIRY_BEAR_PROP.
  const brokenTheme: ThemeSpec = {
    ...synthetic,
    id: "missing-prop",
    cutouts: {
      behind: [{ prop: Prop.Ferns, height: 100, pivotX: 0.5, pivotY: 1, x: 200, y: 600, sway: 0, period: 1, mirrored: false }],
      front: [],
    },
  };
  const brokenScene = new Scene(canvas, { ...art, theme: brokenTheme, props: new Map() }, director);
  expect(() => { brokenScene.draw(0); }).toThrow('FAIRY_BEAR_PROP: The art holds no cut-out "ferns".');
}, 30000);

it("opens winter theme with balloons through openBear, supports grab/carry/scatter/restore, and refuses unknown themes", async () => {
  const canvas = markup();
  const bear = await startCompanion(document, DEFAULT_COMPANIONS, BEAR_COMPANION_ID, { random: () => 0.1, assetVersion: "vwinter3", theme: "winter" });
  const balloons = await loadBalloons("/balloons", "vwinter3");
  bear.addBalloons(balloons);
  try {
    await bear.loaded;
    expect(canvas.dataset.theme).toBe("winter");
    expect(canvas.dataset.balloons).toBe("ready");
    expect(canvas.dataset.heart).toBe("free");
    await commands.touchTap(700, 320);
    await expect.poll(() => canvas.dataset.carrying, { timeout: 15000 }).toBe("true");
    expect(canvas.dataset.heart).toBe("carried");
    await commands.touchTap(120, 320);
    await expect.poll(() => Number(canvas.dataset.scattered ?? "0"), { timeout: 15000 }).toBeGreaterThan(0);
    await expect.poll(() => canvas.dataset.clip, { timeout: 15000 }).toBe("carryIdle");
    let lastHeartX = Number.NaN;
    await expect.poll(() => {
      const next = Number(canvas.dataset.heartX);
      const delta = Number.isNaN(lastHeartX) ? Infinity : Math.abs(next - lastHeartX);
      lastHeartX = next;
      return delta;
    }, { timeout: 6000, interval: 150 }).toBeLessThan(4);
    await commands.touchTap(Number(canvas.dataset.heartX) * 0.5, Number(canvas.dataset.heartY) * 0.5);
    await expect.poll(() => canvas.dataset.carrying, { timeout: 8000 }).toBe("false");
    await expect.poll(() => canvas.dataset.heart, { timeout: 30000 }).toBe("free");
    const before = Number(canvas.dataset.scattered ?? "0");
    await commands.touchTap(Number(canvas.dataset.looseX) * 0.5, Number(canvas.dataset.looseY) * 0.5);
    await expect.poll(() => Number(canvas.dataset.scattered ?? "0"), { timeout: 8000 }).toBe(before - 1);
  } finally {
    bear.dispose();
  }

  // Unknown theme via openBear surfaces FAIRY_BEAR_THEME in the page alert instead of falling back.
  const badCanvas = markup();
  const alert = document.querySelector("[role=alert]");
  if (alert === null) throw new Error("Missing alert");
  openBear(document, window, { theme: "nonexistent" });
  await expect.poll(() => alert.hasAttribute("hidden"), { timeout: 5000 }).toBe(false);
  expect(alert.textContent).toContain('FAIRY_BEAR_THEME: Unknown theme "nonexistent".');
  expect(badCanvas.dataset.theme).toBeUndefined();
}, 60000);
