/** The bear's real pictures and the clearing drawn from them, in real Chromium. */
import { expect, it } from "vitest";

import { Director } from "../../src/bear/director.js";
import { BEHIND, FRONT, GROUND, Prop } from "../../src/bear/layout.js";
import { Clip } from "../../src/bear/manifest.js";
import { Scene, loadArt, picture } from "../../src/bear/scene.js";
import { drawCutout } from "../../src/bear/scenery.js";

interface Surface { readonly canvas: HTMLCanvasElement; readonly context: CanvasRenderingContext2D }

/** A canvas read back many times: one raster path for every read, as the storybook's tests choose. */
function surface(width = 1600, height = 720): Surface {
  const canvas = document.createElement("canvas");
  canvas.width = width; canvas.height = height;
  const context = canvas.getContext("2d", { willReadFrequently: true });
  if (context === null) throw new Error("Expected a real canvas");
  return { canvas, context };
}

/** The clearing with him standing at x, drawn at the given scene time. */
async function clearing(x: number, seconds: number): Promise<Uint8ClampedArray> {
  const { canvas, context } = surface();
  const art = await loadArt();
  new Scene(canvas, art, new Director(art.manifest, { ...GROUND, start: x })).draw(seconds);
  return context.getImageData(0, 0, 1600, 720).data;
}

function differing(a: Uint8ClampedArray, b: Uint8ClampedArray, inside: (x: number, y: number) => boolean): number {
  let count = 0;
  for (let y = 0; y < 720; y += 1) for (let x = 0; x < 1600; x += 1) {
    const p = (y * 1600 + x) * 4;
    if (inside(x, y) && (a[p] !== b[p] || a[p + 1] !== b[p + 1] || a[p + 2] !== b[p + 2])) count += 1;
  }
  return count;
}

it("loads every picture the manifest names, each the studio's shape", async () => {
  const art = await loadArt();
  for (const clip of Object.values(Clip)) {
    expect(art.frames[clip].length, clip).toBe(art.manifest.frames[clip]);
    // Rendered 640 tall and a quarter wider than tall.
    for (const frame of art.frames[clip]) expect([frame.naturalWidth, frame.naturalHeight], clip).toEqual([800, 640]);
  }
  // The plate is the stage's 20:9 at twice its size; the cut-outs are the storybook's own.
  expect([art.plate.naturalWidth, art.plate.naturalHeight]).toEqual([3200, 1440]);
  expect([art.props.mushroom.naturalWidth, art.props.mushroom.naturalHeight]).toEqual([777, 982]);
  expect([art.props.rock.naturalWidth, art.props.rock.naturalHeight]).toEqual([1124, 660]);
  expect([art.props.grasses.naturalWidth, art.props.grasses.naturalHeight]).toEqual([919, 1152]);
});

it("ends every picture of him in clear edges, with his feet on the manifest's ground line", async () => {
  const art = await loadArt();
  const { context } = surface(800, 640);
  let examined = 0;
  for (const clip of Object.values(Clip)) for (const [index, frame] of art.frames[clip].entries()) {
    context.clearRect(0, 0, 800, 640);
    context.drawImage(frame, 0, 0);
    const alpha = (x: number, y: number): number => context.getImageData(x, y, 1, 1).data[3] ?? -1;
    const edges = [...context.getImageData(0, 0, 800, 1).data, ...context.getImageData(0, 639, 800, 1).data, ...context.getImageData(0, 0, 1, 640).data, ...context.getImageData(799, 0, 1, 640).data];
    // His shadow fades out inside the picture: no edge pixel carries any of it, so no line shows where a picture ends.
    expect(edges.filter((_, channel) => channel % 4 === 3).every(value => value === 0), `${clip} ${String(index)} edges`).toBe(true);
    // He is in it: his middle is solid fur.
    expect(alpha(400, 320), `${clip} ${String(index)} middle`).toBe(255);
    // Under his middle, the lowest solid pixel is his foot: on the ground line or the little below it his toes reach.
    const column = context.getImageData(0, 0, 800, 640).data;
    let lowest = 0;
    for (let y = 0; y < 640; y += 1) for (let x = 200; x < 600; x += 1) if (column[(y * 800 + x) * 4 + 3] === 255) lowest = y;
    expect(lowest / 640, `${clip} ${String(index)} feet`).toBeGreaterThan(art.manifest.groundInFrame - 0.01);
    expect(lowest / 640, `${clip} ${String(index)} feet`).toBeLessThan(art.manifest.groundInFrame + 0.045);
    examined += 1;
  }
  // 16 breathing, 16 looking, 24 waving, 2 and 2 turning, 12 and 12 walking.
  expect(examined).toBe(84);
}, 60000);

it("draws him over the painted clearing, and changes nothing but him when his picture changes", async () => {
  const art = await loadArt();
  const { canvas, context } = surface();
  const director = new Director(art.manifest, GROUND);
  const scene = new Scene(canvas, art, director);
  expect([canvas.width, canvas.height]).toEqual([1600, 720]);
  scene.draw(0);
  const standing = context.getImageData(0, 0, 1600, 720).data;
  // The whole stage is painted, and his belly is warm brown fur: redder than green, greener than blue.
  expect(standing.filter((_, channel) => channel % 4 === 3).every(value => value === 255)).toBe(true);
  const [red, green, blue] = context.getImageData(620, 530, 1, 1).data;
  if (red === undefined || green === undefined || blue === undefined) throw new Error("Expected a pixel");
  expect(red).toBeGreaterThan(green);
  expect(green).toBeGreaterThan(blue);
  expect(red - blue).toBeGreaterThan(40);
  director.greet();
  for (let tick = 0; tick < 12; tick += 1) director.step();
  expect(director.shot).toEqual({ clip: Clip.Wave, picture: 11, travel: 0 });
  scene.draw(0);
  const waving = context.getImageData(0, 0, 1600, 720).data;
  // His picture is 365 tall and 457 wide, standing on 672 at 620: it lies inside 390..850 by 328..696.
  const picture = (x: number, y: number): boolean => x >= 390 && x <= 850 && y >= 328 && y <= 696;
  expect(differing(standing, waving, picture)).toBeGreaterThan(2000);
  expect(differing(standing, waving, (x, y) => !picture(x, y))).toBe(0);
});

it("moves the scenery with time while he holds his pose", async () => {
  const still = await clearing(620, 0);
  const later = await clearing(620, 1.5);
  // The left grasses lean, and the dust drifts in the sun shafts over his head, where no cut-out reaches.
  expect(differing(still, later, (x, y) => x < 280 && y > 400)).toBeGreaterThan(500);
  expect(differing(still, later, (x, y) => x > 600 && x < 900 && y > 80 && y < 300)).toBeGreaterThan(20);
  // The same time draws the same picture.
  expect(differing(still, await clearing(620, 0), () => true)).toBe(0);
});

it("stands him in front of the rock and behind the grasses", async () => {
  const art = await loadArt();
  const away = await clearing(620, 0);
  // At the rock: the rock and mushroom, drawn alone, are solid where his belly will be, and with him there it is his fur.
  const stone = surface();
  stone.context.imageSmoothingQuality = "high";
  for (const cutout of BEHIND) drawCutout(stone.context, art.props[cutout.prop], cutout, 0);
  expect(stone.context.getImageData(1150, 560, 1, 1).data[3]).toBe(255);
  const rock = await clearing(1150, 0);
  const belly = (1150 + 560 * 1600) * 4;
  expect([away[belly], away[belly + 1], away[belly + 2]]).toEqual([...stone.context.getImageData(1150, 560, 1, 1).data.slice(0, 3)]);
  expect([rock[belly], rock[belly + 1], rock[belly + 2]]).not.toEqual([away[belly], away[belly + 1], away[belly + 2]]);
  expect((rock[belly] ?? 0) - (rock[belly + 2] ?? 0)).toBeGreaterThan(40);
  // At the left end of his walk: the grasses, drawn alone, say where their blades are solid.
  const mask = surface();
  mask.context.imageSmoothingQuality = "high";
  for (const cutout of FRONT) drawCutout(mask.context, art.props[cutout.prop], cutout, 0);
  const blades = mask.context.getImageData(0, 0, 1600, 720).data;
  const solid = (x: number, y: number): boolean => blades[(y * 1600 + x) * 4 + 3] === 255;
  const clear = (x: number, y: number): boolean => blades[(y * 1600 + x) * 4 + 3] === 0;
  const body = (x: number, y: number): boolean => Math.abs(x - GROUND.left) < 90 && y > 380 && y < 672;
  const behind = await clearing(GROUND.left, 0);
  // Blades cross his body, and not one solid blade pixel changes for his standing behind it.
  let crossing = 0;
  for (let y = 380; y < 672; y += 1) for (let x = GROUND.left - 90; x < GROUND.left + 90; x += 1) if (solid(x, y)) crossing += 1;
  expect(crossing).toBeGreaterThan(300);
  expect(differing(away, behind, solid)).toBe(0);
  // He is there all the same: between the blades his body shows.
  expect(differing(away, behind, (x, y) => body(x, y) && clear(x, y))).toBeGreaterThan(2000);
});

it("draws a mirrored cut-out as the same painting flipped about the point it is held by", async () => {
  const art = await loadArt();
  /** How far the painting's weight lies right of the stage's 800, and how much of it there is. */
  const weight = (mirrored: boolean): { readonly lean: number; readonly mass: number } => {
    const { context } = surface();
    drawCutout(context, art.props.grasses, { prop: Prop.Grasses, height: 360, pivotX: 0.5, pivotY: 1, x: 800, y: 700, sway: 0, period: 1, mirrored }, 0);
    const alpha = context.getImageData(0, 0, 1600, 720).data;
    let mass = 0; let moment = 0;
    for (let y = 0; y < 720; y += 1) for (let x = 0; x < 1600; x += 1) {
      const a = alpha[(y * 1600 + x) * 4 + 3] ?? 0;
      mass += a; moment += a * (x + 0.5 - 800);
    }
    return { lean: moment / mass, mass };
  };
  const plain = weight(false);
  const flipped = weight(true);
  // The grasses are not symmetrical, so a flip is visible: their weight changes sides and nothing else changes.
  expect(Math.abs(plain.lean)).toBeGreaterThan(3);
  expect(flipped.lean).toBeCloseTo(-plain.lean, 0);
  expect(flipped.mass / plain.mass).toBeCloseTo(1, 3);
});

it("fills a canvas of any scale with the same clearing", async () => {
  const art = await loadArt();
  const { canvas, context } = surface();
  const scene = new Scene(canvas, art, new Director(art.manifest, GROUND));
  for (const [scale, width, height] of [[2, 3200, 1440], [1.5, 2400, 1080], [1.93125, 3090, 1391], [1, 1600, 720]]) {
    if (scale === undefined || width === undefined || height === undefined) throw new Error("Malformed scale case");
    scene.resize(scale);
    expect([canvas.width, canvas.height]).toEqual([width, height]);
    scene.draw(0);
    // Painted to its far corner, and his belly where the stage's 620, 530 falls.
    expect(context.getImageData(width - 1, height - 1, 1, 1).data[3]).toBe(255);
    const [red, , blue] = context.getImageData(Math.round(620 * scale), Math.round(530 * scale), 1, 1).data;
    expect((red ?? 0) - (blue ?? 0)).toBeGreaterThan(40);
  }
});

it("refuses a canvas it cannot draw on, a picture of him it does not hold and art that is not served", async () => {
  const art = await loadArt();
  const director = new Director(art.manifest, GROUND);
  const taken = document.createElement("canvas");
  taken.getContext("webgl");
  expect(() => new Scene(taken, art, director)).toThrow("FAIRY_BEAR_CANVAS");
  const short = new Scene(document.createElement("canvas"), { ...art, frames: { ...art.frames, idle: [] } }, director);
  expect(() => { short.draw(0); }).toThrow("FAIRY_BEAR_PICTURE: The art holds no picture 0 of idle.");
  await expect(picture("/bear/absent.webp")).rejects.toThrow("FAIRY_BEAR_ART: /bear/absent.webp could not be loaded.");
  await expect(loadArt("/absent")).rejects.toThrow("FAIRY_BEAR_MANIFEST_MISSING: /absent/sprites.json answered 404.");
  // A manifest that is served but names pictures that are not: the storybook's folder has no bear in it.
  await expect(loadArt("/bear", "/absent")).rejects.toThrow(/^FAIRY_BEAR_ART: \/absent\/(mushroom|rock|grasses)\.png could not be loaded\.$/);
});
