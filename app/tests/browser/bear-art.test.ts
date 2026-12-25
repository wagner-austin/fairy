/** The bear's real pictures and the clearing drawn from them, in real Chromium. */
import { afterEach, expect, it } from "vitest";
import { commands } from "vitest/browser";

import { Director } from "../../src/bear/director.js";
import { BEHIND, FRONT, GROUND, Prop } from "../../src/bear/layout.js";
import { Clip, pawAnchor } from "../../src/bear/manifest.js";
import { Scene, loadArt, picture } from "../../src/bear/scene.js";
import { drawCutout } from "../../src/bear/scenery.js";
import type { Art } from "../../src/bear/scene.js";
import { PLUSH_PATCH, PLUSH_PRESS_SECONDS, PLUSH_RADIUS, PLUSH_RELEASE_SECONDS, drawPlush } from "../../src/bear/plush.js";

it("dents a cheek or belly locally and restores the same sprite after release", async () => {
  const art = await sharedWhole();
  const touched = surface(), untouched = surface();
  const scene = new Scene(touched.canvas, art, directs(art));
  const baseline = new Scene(untouched.canvas, art, directs(art));
  expect([scene.plushCanvas.width, scene.plushCanvas.height]).toEqual([PLUSH_PATCH, PLUSH_PATCH]);
  for (const point of [{ x: 590, y: 440 }, { x: 640, y: 560 }]) {
    scene.poke(point, 1);
    const fullAt = 1 + PLUSH_PRESS_SECONDS;
    scene.draw(fullAt); baseline.draw(fullAt);
    expect(scene.pokePressure).toBe(1);
    const a = touched.context.getImageData(0, 0, 1600, 720).data;
    const b = untouched.context.getImageData(0, 0, 1600, 720).data;
    expect(differing(a, b, (x, y) => Math.abs(x - point.x) < PLUSH_RADIUS && Math.abs(y - point.y) < PLUSH_RADIUS)).toBeGreaterThan(300);
    expect(differing(a, b, (x, y) => Math.abs(x - point.x) > PLUSH_RADIUS + 1 || Math.abs(y - point.y) > PLUSH_RADIUS + 1)).toBe(0);
    const releaseAt = 1.05;
    scene.release(releaseAt);
    const restedAt = releaseAt + PLUSH_RELEASE_SECONDS + 0.005;
    scene.draw(restedAt); baseline.draw(restedAt);
    expect(scene.pokePressure).toBe(0);
    const restored = touched.context.getImageData(0, 0, 1600, 720).data;
    const original = untouched.context.getImageData(0, 0, 1600, 720).data;
    expect(restored.every((value, index) => value === original[index])).toBe(true);
  }
});

it("pushes the touched silhouette into the stuffing and darkens a recessed belly patch", async () => {
  const image = await picture("/bear/spr_idle_00.webp");
  const original = surface(800, 640), pressed = surface(800, 640), layer = surface(PLUSH_PATCH, PLUSH_PATCH);
  original.context.drawImage(image, 0, 0);
  const edge = (context: CanvasRenderingContext2D): number => {
    const row = context.getImageData(0, 340, 800, 1).data;
    for (let x = 0; x < 800; x++) if ((row[x * 4 + 3] ?? 0) > 245) return x;
    throw new Error("Missing solid fur");
  };
  const left = edge(original.context);
  const box = { x: 0, y: 0, width: 800, height: 640 };
  drawPlush(pressed.context, image, box, { x: left + 5, y: 340 }, 1, layer.context);
  expect(edge(pressed.context)).toBeGreaterThan(left + 2);
  expect(edge(pressed.context)).toBeLessThanOrEqual(left + 13);
  pressed.context.clearRect(0, 0, 800, 640);
  drawPlush(pressed.context, image, box, { x: 400, y: 400 }, 1, layer.context);
  const brightness = (context: CanvasRenderingContext2D): number => {
    const pixels = context.getImageData(392, 390, 16, 16).data;
    return pixels.reduce((sum, value, index) => sum + (index % 4 === 3 ? 0 : value), 0);
  };
  const ratio = brightness(pressed.context) / brightness(original.context);
  expect(ratio).toBeLessThan(0.985);
  expect(ratio).toBeGreaterThan(0.93);
  expect(pressed.context.getImageData(20, 20, 1, 1).data[3]).toBe(0);
});

it("refuses a plush layer whose size disagrees with PLUSH_PATCH, including when Scene's layer is mismatched", async () => {
  const art = await sharedWhole();
  const image = pictures(art, Clip.Idle)[0];
  if (image === undefined) throw new Error("Missing idle frame");
  const box = { x: 0, y: 0, width: 800, height: 640 };
  const target = surface(800, 640);
  for (const [width, height] of [[PLUSH_PATCH * 2, PLUSH_PATCH], [PLUSH_PATCH, PLUSH_PATCH * 2], [PLUSH_PATCH * 2, PLUSH_PATCH * 2]] as const) {
    const wrong = surface(width, height);
    expect(() => { drawPlush(target.context, image, box, { x: 400, y: 400 }, 1, wrong.context); })
      .toThrow(`FAIRY_BEAR_PLUSH_LAYER: Expected ${String(PLUSH_PATCH)}x${String(PLUSH_PATCH)} plush layer, got ${String(width)}x${String(height)}.`);
  }
  const scene = new Scene(surface().canvas, art, directs(art));
  expect([scene.plushCanvas.width, scene.plushCanvas.height]).toEqual([PLUSH_PATCH, PLUSH_PATCH]);
  scene.poke({ x: 620, y: 530 }, 1);
  scene.plushCanvas.width = PLUSH_PATCH * 2;
  expect(() => { scene.draw(1 + PLUSH_PRESS_SECONDS); }).toThrow("FAIRY_BEAR_PLUSH_LAYER");
  scene.plushCanvas.width = PLUSH_PATCH;
  scene.plushCanvas.height = PLUSH_PATCH * 2;
  expect(() => { scene.draw(1 + PLUSH_PRESS_SECONDS); }).toThrow("FAIRY_BEAR_PLUSH_LAYER");
});

/** The clearing's art with every picture of him arrived. */
async function whole(): Promise<Art> {
  const { art, rest } = await loadArt(() => undefined);
  await rest;
  return art;
}

let cachedArt: Promise<Art> | null = null;
/** Shared read-only art load reused across tests that inspect or draw without testing loadArt itself. */
function sharedWhole(): Promise<Art> {
  cachedArt ??= whole();
  return cachedArt;
}

/** His pictures of one clip. */
function pictures(art: Art, clip: Clip): readonly HTMLImageElement[] {
  const found = art.frames.get(clip);
  if (found === undefined) throw new Error(`The art holds no ${clip}`);
  return found;
}

/** A director for art that has all arrived. */
function directs(art: Art, start: number = GROUND.start): Director {
  return new Director(art.manifest, { ...GROUND, start }, clip => art.frames.has(clip));
}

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
async function clearing(x: number, seconds: number, loaded?: Art): Promise<Uint8ClampedArray> {
  const { canvas, context } = surface();
  const art = loaded ?? await sharedWhole();
  new Scene(canvas, art, directs(art, x)).draw(seconds);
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
  const art = await whole();
  for (const clip of Object.values(Clip)) {
    expect(pictures(art, clip).length, clip).toBe(art.manifest.frames[clip]);
    // Rendered 640 tall and a quarter wider than tall.
    for (const frame of pictures(art, clip)) expect([frame.naturalWidth, frame.naturalHeight], clip).toEqual([800, 640]);
  }
  // The plate is the stage's 20:9 at twice its size. Each layered woodland cut-out is at twice its tallest drawn height.
  expect([art.plate.naturalWidth, art.plate.naturalHeight]).toEqual([3200, 1440]);
  const thicket = art.props.get(Prop.Thicket);
  const mossrock = art.props.get(Prop.MossRock);
  const ferns = art.props.get(Prop.Ferns);
  expect([thicket?.naturalWidth, thicket?.naturalHeight]).toEqual([848, 760]);
  expect([mossrock?.naturalWidth, mossrock?.naturalHeight]).toEqual([801, 360]);
  expect([ferns?.naturalWidth, ferns?.naturalHeight]).toEqual([781, 720]);
});

afterEach(async () => { await commands.releaseRequests(); });

it("hands him over with the scenery and his breathing ready, and streams later clips without group barriers", async () => {
  await commands.holdRequests("**/bear/spr_wave_00.webp");
  const counts: (readonly [number, number])[] = [];
  const { art, rest } = await loadArt((got, all) => { counts.push([got, all]); });
  const total = 4 + Object.values(art.manifest.frames).reduce((sum, count) => sum + count, 0);
  expect(art.frames.has(Clip.Idle)).toBe(true);
  expect(counts.length).toBeGreaterThanOrEqual(20);
  new Scene(surface().canvas, art, directs(art)).draw(0);
  // No group barrier: Look finishes decoding even while Wave frame 0 is still held at the network.
  await expect.poll(() => art.frames.has(Clip.Look), { timeout: 30000 }).toBe(true);
  expect(art.frames.has(Clip.Wave)).toBe(false);
  await commands.passRequests("**/bear/spr_wave_00.webp");
  await rest;
  expect(art.frames.size).toBe(Object.values(Clip).length);
  expect(counts).toEqual(Array.from({ length: total }, (_, index) => [index + 1, total]));
});

it("ends every picture of him in clear edges, with his feet on the manifest's ground line", async () => {
  const art = await sharedWhole();
  const { context } = surface(800, 640);
  let examined = 0;
  for (const clip of Object.values(Clip)) for (const [index, frame] of pictures(art, clip).entries()) {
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
    const anchor = pawAnchor(art.manifest, clip, index);
    if (anchor !== null) {
      expect(alpha(Math.round(anchor.u * 800), Math.round(anchor.v * 640)), `${clip} ${String(index)} paw`).toBeGreaterThan(180);
    }
    examined += 1;
  }
  const expectedTotal = Object.values(art.manifest.frames).reduce((sum, count) => sum + count, 0);
  expect(examined).toBe(expectedTotal);
}, 60000);

it("draws him over the painted clearing, and changes nothing but him when his picture changes", async () => {
  const art = await sharedWhole();
  const { canvas, context } = surface();
  const director = directs(art);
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
  const art = await sharedWhole();
  const still = await clearing(620, 0, art);
  const later = await clearing(620, 1.5, art);
  // The left grasses lean, and the dust drifts in the sun shafts over his head, where no cut-out reaches.
  expect(differing(still, later, (x, y) => x < 280 && y > 400)).toBeGreaterThan(500);
  expect(differing(still, later, (x, y) => x > 600 && x < 900 && y > 80 && y < 300)).toBeGreaterThan(20);
  // The same time draws the same picture.
  expect(differing(still, await clearing(620, 0, art), () => true)).toBe(0);
});

it("stands him in front of the mossy rock and behind the foreground ferns", async () => {
  const art = await sharedWhole();
  const away = await clearing(620, 0, art);
  // At the mossy rock: drawn alone, it is solid where his belly will be, and with him there it is his fur.
  const stone = surface();
  stone.context.imageSmoothingQuality = "high";
  for (const cutout of BEHIND) {
    const img = art.props.get(cutout.prop);
    if (img === undefined) throw new Error(`Missing ${cutout.prop}`);
    drawCutout(stone.context, img, cutout, 0);
  }
  expect(stone.context.getImageData(1170, 585, 1, 1).data[3]).toBe(255);
  const rock = await clearing(1170, 0, art);
  const belly = (1170 + 585 * 1600) * 4;
  expect([away[belly], away[belly + 1], away[belly + 2]]).toEqual([...stone.context.getImageData(1170, 585, 1, 1).data.slice(0, 3)]);
  expect([rock[belly], rock[belly + 1], rock[belly + 2]]).not.toEqual([away[belly], away[belly + 1], away[belly + 2]]);
  expect((rock[belly] ?? 0) - (rock[belly + 2] ?? 0)).toBeGreaterThan(40);
  // At the left end of his walk: the foreground ferns, drawn alone, say where their fronds are solid.
  const mask = surface();
  mask.context.imageSmoothingQuality = "high";
  for (const cutout of FRONT) {
    const img = art.props.get(cutout.prop);
    if (img === undefined) throw new Error(`Missing ${cutout.prop}`);
    drawCutout(mask.context, img, cutout, 0);
  }
  const blades = mask.context.getImageData(0, 0, 1600, 720).data;
  const solid = (x: number, y: number): boolean => blades[(y * 1600 + x) * 4 + 3] === 255;
  const clear = (x: number, y: number): boolean => blades[(y * 1600 + x) * 4 + 3] === 0;
  const body = (x: number, y: number): boolean => Math.abs(x - GROUND.left) < 90 && y > 380 && y < 672;
  const behind = await clearing(GROUND.left, 0, art);
  // Blades cross his body, and not one solid blade pixel changes for his standing behind it.
  let crossing = 0;
  for (let y = 380; y < 672; y += 1) for (let x = GROUND.left - 90; x < GROUND.left + 90; x += 1) if (solid(x, y)) crossing += 1;
  expect(crossing).toBeGreaterThan(300);
  expect(differing(away, behind, solid)).toBe(0);
  // He is there all the same: between the blades his body shows.
  expect(differing(away, behind, (x, y) => body(x, y) && clear(x, y))).toBeGreaterThan(2000);
});

it("draws a mirrored cut-out as the same painting flipped about the point it is held by", async () => {
  const art = await sharedWhole();
  /** How far the painting's weight lies right of the stage's 800, and how much of it there is. */
  const fernsImg = art.props.get(Prop.Ferns);
  if (fernsImg === undefined) throw new Error("Missing ferns");
  const weight = (mirrored: boolean): { readonly lean: number; readonly mass: number } => {
    const { context } = surface();
    drawCutout(context, fernsImg, { prop: Prop.Ferns, height: 360, pivotX: 0.5, pivotY: 1, x: 800, y: 700, sway: 0, period: 1, mirrored }, 0);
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
  const art = await sharedWhole();
  const { canvas, context } = surface();
  const scene = new Scene(canvas, art, directs(art));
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
  const art = await sharedWhole();
  const director = directs(art);
  const taken = document.createElement("canvas");
  taken.getContext("bitmaprenderer");
  expect(() => new Scene(taken, art, director)).toThrow("FAIRY_BEAR_CANVAS");
  // A clip that has arrived short of the picture he shows, and one that has not arrived at all.
  for (const frames of [new Map<Clip, readonly HTMLImageElement[]>([[Clip.Idle, []]]), new Map<Clip, readonly HTMLImageElement[]>()]) {
    const short = new Scene(document.createElement("canvas"), { ...art, frames }, director);
    expect(() => { short.draw(0); }).toThrow("FAIRY_BEAR_PICTURE: The art holds no picture 0 of idle.");
  }
  await expect(picture("/bear/absent.webp")).rejects.toThrow("FAIRY_BEAR_ART: /bear/absent.webp could not be loaded. Reload the page to fetch it again.");
  await expect(loadArt(() => undefined, "/absent")).rejects.toThrow("FAIRY_BEAR_ART: /absent/");
});

it("shows on the page's poster the very picture he wakes in", async () => {
  const poster = await picture("/bear/poster.webp");
  // The poster is the stage's shape, with more than its 1600 x 720 pixels for a dense screen.
  expect(poster.naturalWidth / poster.naturalHeight).toBeCloseTo(1600 / 720, 2);
  expect(poster.naturalWidth).toBeGreaterThanOrEqual(1600);
  const shown = surface();
  shown.context.imageSmoothingQuality = "high";
  shown.context.drawImage(poster, 0, 0, 1600, 720);
  const printed = shown.context.getImageData(0, 0, 1600, 720).data;
  /** The mean difference per colour value between the poster and the clearing with him at x, over his own part of the stage. */
  const art = await sharedWhole();
  const apart = async (x: number): Promise<number> => {
    const drawn = await clearing(x, 0, art);
    let sum = 0; let count = 0;
    for (let y = 328; y <= 696; y += 1) for (let column = 390; column <= 850; column += 1) for (let channel = 0; channel < 3; channel += 1) {
      const p = (y * 1600 + column) * 4 + channel;
      sum += Math.abs((printed[p] ?? 0) - (drawn[p] ?? 0)); count += 1;
    }
    return sum / count;
  };
  // Where he wakes it differs only by its compression and its reduction to the stage's pixels, measured at 3.8 of 255
  // when it was printed. With him a twentieth of his height aside it is plainly another picture, measured at 13.2.
  const same = await apart(GROUND.start);
  const aside = await apart(GROUND.start + 16);
  expect(same).toBeLessThan(6);
  expect(aside).toBeGreaterThan(2 * same);
});
