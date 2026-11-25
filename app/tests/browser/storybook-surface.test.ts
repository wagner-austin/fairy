import { expect, it } from "vitest";
import { Surface, mushroomAngle, mushroomPlace, rainSlant } from "../../src/storybook/surface.js";
import { drawRain, drawSplashes, Weather } from "../../src/storybook/rain.js";
import { composeHeadTransition, headLayers, transitionHead } from "../../src/storybook/turns.js";
import { loadPaintings, Scene } from "../../src/storybook/scene.js";

async function rectangle(markup: string): Promise<HTMLImageElement> {
  const image = new Image(); image.src = `data:image/svg+xml,${encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20">${markup}</svg>`)}`;
  await image.decode(); return image;
}

it("derives the roof and rim from actual alpha, placement, scale and rotation", async () => {
  const image = await rectangle('<rect x="4" y="4" width="12" height="6"/>');
  const place = { x: 0, y: 0, px: 0, py: 0, height: 20 };
  const surface = new Surface(image, place, 1);
  expect(surface.top).toEqual(Array.from({ length: 12 }, (_, i) => ({ x: i + 4, y: 4 })));
  expect(surface.rim).toEqual(Array.from({ length: 12 }, (_, i) => ({ x: i + 4, y: 10 })));
  expect([...surface.roof(0, 0.5).values()]).toEqual(surface.top);
  for (const scale of [0.5, 1, 2]) for (const angle of [-0.2, 0, 0.2, Math.PI]) {
    const moved = new Surface(image, { ...place, height: 20 * scale, x: 80, y: 50 }, 1);
    const point = moved.point({ x: 4, y: 4 }, angle);
    expect(point.x).toBeCloseTo(80 + scale * 4 * (Math.cos(angle) - Math.sin(angle)), 10);
    expect(point.y).toBeCloseTo(50 + scale * 4 * (Math.sin(angle) + Math.cos(angle)), 10);
    for (const [u, hit] of moved.roof(angle, 0.1)) { expect(hit.x - hit.y * 0.1).toBeCloseTo(u, 9); expect(Number.isFinite(hit.y)).toBe(true); }
  }
  const cropped = new Surface(image, place, 0.3);
  expect(cropped.rim.every(point => point.y === 6)).toBe(true);
  const parallel = await rectangle('<rect x="4" y="4" width="1" height="6"/><rect x="5" y="5" width="1" height="6"/>');
  // A roof edge parallel to the rain belongs to its first (highest) contact.
  expect(new Surface(parallel, place, 1).roof(0, 1).get(0)).toEqual({ x: 4, y: 4 });
  for (const fraction of [0, -1, 1.1, NaN]) expect(() => new Surface(image, place, fraction)).toThrow("FAIRY_STUDY_SURFACE_RANGE");
  const empty = await rectangle("");
  expect(() => new Surface(empty, place, 1)).toThrow("FAIRY_STUDY_SURFACE_EMPTY");
  const incompatible = document.createElement("canvas"); incompatible.getContext("webgl2");
  expect(() => new Surface(image, place, 1, incompatible)).toThrow("FAIRY_STUDY_SURFACE_CANVAS");
});

it("keeps actual falling rain off the sheltered fairy and attaches impacts to the moving cap", async () => {
  const art = await loadPaintings(); const weather = new Weather(art.mushroom, art.rock);
  const canvas = document.createElement("canvas"); canvas.width = 1080; canvas.height = 1350;
  const c = canvas.getContext("2d", { willReadFrequently: true });
  if (c === null) throw new Error("Expected real canvas");
  weather.background(c, 0);
  const backgroundRain = canvas.toDataURL();
  expect(c.getImageData(0, 0, 1080, 160).data.some(value => value > 0)).toBe(true);
  c.clearRect(0, 0, 1080, 1350); weather.background(c, 0.2);
  expect(canvas.toDataURL()).not.toBe(backgroundRain);
  c.clearRect(0, 0, 1080, 1350);
  let impacts = 0;
  for (let t = 0; t < 12; t += 0.13) {
    const roof = weather.cap.roof(mushroomAngle(t), rainSlant);
    const frame = weather.frame(t);
    impacts += frame.hits.length;
    for (const hit of frame.hits) {
      const stop = roof.get(Math.round(hit.x - hit.y * rainSlant));
      expect(stop?.x).toBe(hit.x); expect(stop?.y).toBe(hit.y);
    }
    for (const streak of frame.streaks) {
      const stop = roof.get(Math.round(streak.end.x - streak.end.y * rainSlant));
      if (stop !== undefined) expect(streak.end.y).toBeLessThanOrEqual(stop.y);
    }
    c.clearRect(0, 0, 1080, 1350); weather.foreground(c, t);
    expect(c.getImageData(0, 0, 1080, 160).data.some(value => value > 0)).toBe(true);
    expect(c.getImageData(600, 580, 200, 380).data.every(value => value === 0), "sheltered face and torso must stay dry").toBe(true);
  }
  expect(impacts).toBeGreaterThan(100);
  expect([...weather.cap.roof(0, rainSlant)]).not.toEqual([...weather.cap.roof(0.002, rainSlant)]);
  // Compare every sampled world-space impact with the rendered mushroom mask.
  c.clearRect(0, 0, 1080, 1350);
  const width = mushroomPlace.height * art.mushroom.width / art.mushroom.height;
  c.drawImage(art.mushroom, mushroomPlace.x - width * mushroomPlace.px, mushroomPlace.y - mushroomPlace.height * mushroomPlace.py, width, mushroomPlace.height);
  for (const hit of weather.cap.roof(0, rainSlant).values()) {
    if (hit.x < 0 || hit.x >= 1080) continue;
    const near = c.getImageData(Math.round(hit.x) - 1, Math.round(hit.y) - 1, 3, 3).data;
    expect([...near].some((alpha, i) => i % 4 === 3 && alpha >= 128)).toBe(true);
  }
});

it("renders streaks, cap spray and animated rim runoff as separate visible layers", async () => {
  const art = await loadPaintings(); const weather = new Weather(art.mushroom, art.rock);
  const canvas = document.createElement("canvas"); canvas.width = 1080; canvas.height = 1350;
  const c = canvas.getContext("2d", { willReadFrequently: true });
  if (c === null) throw new Error("Expected real canvas");
  drawRain(c, { hits: [], streaks: [{ start: { x: 100, y: 70 }, end: { x: 103, y: 100 } }] }, 2, 0.8);
  expect(c.getImageData(100, 70, 4, 30).data.some(value => value > 0)).toBe(true);
  c.clearRect(0, 0, 1080, 1350); drawSplashes(c, [{ x: 500, y: 300, age: 0.1 }]);
  expect(c.getImageData(480, 280, 40, 20).data.some(value => value > 0)).toBe(true);
  const images = new Set<string>();
  for (let t = 0; t < 4; t += 0.125) {
    c.clearRect(0, 0, 1080, 1350); weather.runoff(c, t);
    expect(c.getImageData(0, 0, 1080, 1350).data.some(value => value > 0)).toBe(true);
    images.add(canvas.toDataURL());
  }
  expect(images.size).toBe(32);
  // The low left rim is at approximately (285, 555) in the real painting.
  // At 1.2 seconds its first drop has fallen well below the 125-pixel stream.
  c.clearRect(0, 0, 1080, 1350); weather.runoff(c, 1.2);
  expect(c.getImageData(275, 780, 25, 70).data.some(value => value > 0)).toBe(true);
});

it("uses one raster path for held and moving heads and preserves their opacity", async () => {
  const art = await loadPaintings(); const atlas = headLayers(art.fairy, art.expressions);
  const canvas = document.createElement("canvas");
  composeHeadTransition(canvas, atlas, 5, 6, 1);
  const reference = document.createElement("canvas"); reference.width = 512; reference.height = 200;
  const referenceContext = reference.getContext("2d", { willReadFrequently: true });
  if (referenceContext === null) throw new Error("Expected real canvas");
  referenceContext.drawImage(art.expressions, 0, 0, 512, 200, 0, 0, 512, 200);
  expect(canvas.toDataURL()).toBe(reference.toDataURL());
  expect(transitionHead(art.fairy, art.expressions, 6, 6, 0).toDataURL()).toBe(canvas.toDataURL());
  expect(transitionHead(art.fairy, art.expressions, 5, 6, 0.4)).toBe(transitionHead(art.fairy, art.expressions, 5, 6, 0.6));
  const held = canvas.toDataURL();
  composeHeadTransition(canvas, atlas, 5, 6, 0.5); expect(canvas.toDataURL()).not.toBe(held);
  const c = canvas.getContext("2d");
  if (c === null) throw new Error("Expected real canvas");
  // Dense interior hair is opaque in both real endpoints; blending must not
  // introduce the transparency loss of source-over weighted contributions.
  expect(c.getImageData(350, 100, 1, 1).data[3]).toBeGreaterThanOrEqual(252);
  const incompatible = document.createElement("canvas"); incompatible.getContext("webgl2");
  expect(() => composeHeadTransition(incompatible, atlas, 5, 6, 0.5)).toThrow("FAIRY_STUDY_TRANSITION_CANVAS");
});

it("composes falling rim water into the actual scene", async () => {
  const art = await loadPaintings();
  const blank = new Image(); blank.src = 'data:image/svg+xml,<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="1350"/>';
  await blank.decode();
  const canvas = document.createElement("canvas");
  const c = canvas.getContext("2d", { willReadFrequently: true });
  if (c === null) throw new Error("Expected real canvas");
  const scene = new Scene(canvas, { ...art, background: blank, grasses: blank });
  scene.draw(1.2);
  // At the falling left-rim drop, no opaque painting covers this opening.
  // Background rain (alpha <=123) and glow cannot meet the runoff's alpha.
  const pixels = c.getImageData(275, 780, 25, 70).data;
  expect([...pixels].some((value, i) => i % 4 === 3 && value > 160)).toBe(true);
});
