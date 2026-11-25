import { expect, it } from "vitest";
import { loadPaintings, painting, Scene } from "../../src/storybook/scene.js";
import { loadEnvironment } from "../../src/storybook/environment.js";
import { seekEnvironment } from "./storybook-media.js";

it("loads the actual Reels environment as a decoded twelve-second film", async () => {
  const art = await loadPaintings();
  expect("environment" in art, "Use the original Reels rendering, not reconstructed strokes").toBe(true);
  if (!("environment" in art) || !(art.environment.video instanceof HTMLVideoElement)) throw new Error("Expected decoded Reels film");
  expect([art.environment.video.videoWidth, art.environment.video.videoHeight]).toEqual([1080, 1350]);
  expect(art.environment.video.duration).toBeCloseTo(12, 2);
  expect(art.environment.video.currentTime).toBe(0);
  expect(art.environment.video.dataset.frameTime).toBe("0");
  expect(art.environment.video.readyState).toBeGreaterThanOrEqual(2);
  expect(art.environment.video.muted && art.environment.video.loop && art.environment.video.playsInline).toBe(true);
  const canvas = document.createElement("canvas"); canvas.width = 1080; canvas.height = 1350;
  const c = canvas.getContext("2d"); if (c === null) throw new Error("Expected real canvas");
  // Read the first frame immediately, without a test-side seek or playback.
  c.drawImage(art.environment.frame, 0, 0);
  const first = c.getImageData(0, 0, 100, 100).data;
  const reference = new Image(); reference.src = "/tests/fixtures/reels-environment-0.png"; await reference.decode();
  c.drawImage(reference, 0, 0); const expected = c.getImageData(0, 0, 100, 100).data;
  const error = first.reduce((sum, value, index) => sum + Math.abs(value - (expected[index] ?? 0)), 0);
  expect(error / first.length).toBeLessThan(3);
});

it("reports an actual unavailable media asset instead of leaving a frozen scene", async () => {
  await expect(loadEnvironment("/storybook/missing-environment.webm")).rejects.toThrow("FAIRY_STUDY_FILM");
  const incompatibleFilm = document.createElement("canvas"); incompatibleFilm.getContext("webgl2");
  await expect(loadEnvironment("/storybook/environment.webm", incompatibleFilm)).rejects.toThrow("FAIRY_STUDY_FILM_CANVAS");
  const incompatible = document.createElement("canvas"); incompatible.getContext("webgl2");
  await expect(painting("expressions", incompatible)).rejects.toThrow("FAIRY_STUDY_PAINTING");
});

it("renders every compressed character pixel exactly like the original PNG sheets", async () => {
  const art = await loadPaintings();
  for (const [name, sheet] of [["expressions", art.expressions], ["turns-v2", art.fairy]]) {
    if (typeof name !== "string" || typeof sheet === "string" || sheet === undefined) throw new Error("Expected named artwork");
    const image = new Image(); image.src = `/storybook/${name}.png`; await image.decode();
    const canvas = document.createElement("canvas"); canvas.width = image.width; canvas.height = image.height;
    const c = canvas.getContext("2d", { willReadFrequently: true });
    if (c === null) throw new Error("Expected real canvas");
    c.drawImage(image, 0, 0); const expected = c.getImageData(0, 0, canvas.width, canvas.height).data;
    c.clearRect(0, 0, canvas.width, canvas.height); c.drawImage(sheet, 0, 0);
    const actual = c.getImageData(0, 0, canvas.width, canvas.height).data;
    expect(actual.every((value, index) => value === expected[index])).toBe(true);
  }
});

it("preserves the original renderer's cap splashes and runoff in the actual scene", async () => {
  const art = await loadPaintings();
  const canvas = document.createElement("canvas");
  const c = canvas.getContext("2d", { willReadFrequently: true });
  if (c === null) throw new Error("Expected real canvas");
  const scene = new Scene(canvas, art);
  // Independent lossless frames from Reels 814be39 using weather.json, with
  // its fairy hidden and camera zoom zero. 3/255 allows video quantization only.
  const reference = document.createElement("canvas"); reference.width = 1080; reference.height = 1350;
  const r = reference.getContext("2d", { willReadFrequently: true });
  if (r === null) throw new Error("Expected reference canvas");
  const regions = [
    { x: 0, y: 0, w: 1080, h: 160 }, // open rain
    { x: 480, y: 145, w: 520, h: 160 }, // cap crown, spray and mist
    { x: 280, y: 540, w: 70, h: 600 }, // original two rim streams
  ];
  const first: Uint8ClampedArray[] = [];
  for (const [index, seconds] of [0, 2].entries()) {
    await seekEnvironment(art.environment, seconds); scene.draw(seconds);
    const image = new Image(); image.src = `/tests/fixtures/reels-environment-${String(index)}.png`; await image.decode();
    r.drawImage(image, 0, 0);
    for (const [j, box] of regions.entries()) {
      const actual = c.getImageData(box.x, box.y, box.w, box.h).data;
      const expected = r.getImageData(box.x, box.y, box.w, box.h).data;
      let error = 0;
      for (let i = 0; i < actual.length; i += 1) error += Math.abs((actual[i] ?? 0) - (expected[i] ?? 0));
      expect(error / actual.length).toBeLessThan(3);
      if (index === 0) first.push(actual);
      else {
        const before = first[j]; if (before === undefined) throw new Error("Missing earlier region");
        expect(actual.filter((value, i) => Math.abs(value - (before[i] ?? 0)) > 10).length).toBeGreaterThan(100);
      }
    }
  }
});
