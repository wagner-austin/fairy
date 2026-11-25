import { expect, it } from "vitest";
import { loadPaintings, Scene } from "../../src/storybook/scene.js";
import { startStorybook } from "../../src/storybook/entry.js";
import { seekEnvironment } from "./storybook-media.js";

it("draws actual painted poses and independently moves the forest", async () => {
  const paintings = await loadPaintings();
  expect([paintings.fairy.width, paintings.fairy.height]).toEqual([1448, 1086]);
  const canvas = document.createElement("canvas");
  const scene = new Scene(canvas, paintings);
  scene.draw(0);
  const before = canvas.toDataURL();
  await seekEnvironment(paintings.environment, 2);
  scene.draw(2); expect(canvas.toDataURL()).not.toBe(before);
  scene.sequence.step(4440); scene.draw(0);
  expect(canvas.toDataURL()).not.toBe(before);
  const context = canvas.getContext("2d");
  if (context === null) throw new Error("Expected real canvas context");
  // The output is a fully painted scene, including the visible fairy's face.
  expect(context.getImageData(700, 640, 1, 1).data[3]).toBe(255);
  const badAtlas = new Image(); badAtlas.src = "data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' width='1' height='1'/>";
  await badAtlas.decode();
  expect(() => new Scene(canvas, { ...paintings, fairy: badAtlas })).toThrow("FAIRY_STUDY_ATLAS");
  const incompatible = document.createElement("canvas"); incompatible.getContext("webgl");
  expect(() => new Scene(incompatible, paintings)).toThrow("FAIRY_STUDY_CANVAS");
});

it("binds real canvas and button taps, reports readiness and disposes the animation", async () => {
  let doc = document.implementation.createHTMLDocument();
  for (const markup of ["", "<canvas></canvas>", "<canvas></canvas><button></button>"]) {
    doc.body.innerHTML = markup;
    await expect(startStorybook(doc)).rejects.toThrow("FAIRY_STUDY_MARKUP");
  }
  // Actual video playback requires an active document. Keep the malformed
  // markup cases inert, then exercise the lifecycle in the real browser page.
  doc = document;
  doc.body.innerHTML = "<canvas></canvas><button></button><output></output>";
  const dispose = await startStorybook(doc);
  const video = doc.querySelector("video");
  if (video === null) throw new Error("Expected environment playback");
  expect(video.paused).toBe(false);
  const canvas = doc.querySelector("canvas"); const button = doc.querySelector("button");
  if (canvas === null || button === null) throw new Error("Test document missing controls");
  await new Promise<void>(resolve => requestAnimationFrame(() => resolve()));
  expect(doc.querySelector("output")?.textContent).toBe("Tap to catch her attention");
  expect(canvas.dataset.moment).toBe("away");
  canvas.dispatchEvent(new PointerEvent("pointerdown")); button.click();
  await new Promise<void>(resolve => requestAnimationFrame(() => resolve()));
  expect(canvas.dataset.moment).toBe("turn");
  dispose();
  expect(video.paused).toBe(true); expect(doc.querySelector("video")).toBeNull();
  const frame = canvas.dataset.frame;
  canvas.dispatchEvent(new PointerEvent("pointerdown")); button.click();
  await new Promise<void>(resolve => requestAnimationFrame(() => resolve()));
  expect(canvas.dataset.frame).toBe(frame);
});
