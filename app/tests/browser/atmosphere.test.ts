/** Exercise the actual browser canvas, lights and particles. */
import { expect, it } from "vitest";
import { animateAtmosphere, buildAtmosphere } from "../../src/atmosphere.js";

it("rejects a canvas already owned by WebGL with a named error", () => {
  const canvas = document.createElement("canvas");
  const context = canvas.getContext("webgl2");
  expect(context).not.toBeNull();
  expect(() => buildAtmosphere(canvas)).toThrow("ATMOSPHERE_CANVAS_UNAVAILABLE");
  context?.getExtension("WEBGL_lose_context")?.loseContext();
});

it("varies local light and keeps moving fireflies within the window", () => {
  const scene = buildAtmosphere(document.createElement("canvas"));
  try {
    animateAtmosphere(scene, 0);
    const original = scene.fireflies.map((sprite) => ({ x: sprite.x, y: sprite.y, alpha: sprite.alpha }));
    const lamp = scene.lamp.alpha;
    const floor = scene.reflectedLight.alpha;
    expect(scene.fireflies).toHaveLength(12);
    expect(scene.root.eventMode).toBe("none");
    for (let time = 0.4; time < 80; time += 0.4) {
      animateAtmosphere(scene, time);
      expect(scene.lamp.alpha).toBeGreaterThanOrEqual(0.12);
      expect(scene.lamp.alpha).toBeLessThanOrEqual(0.36);
      expect(scene.reflectedLight.alpha).toBeGreaterThanOrEqual(0.08);
      expect(scene.reflectedLight.alpha).toBeLessThanOrEqual(0.22);
      for (const [index, sprite] of scene.fireflies.entries()) {
        expect(sprite.x).toBeGreaterThanOrEqual(692);
        expect(sprite.x).toBeLessThanOrEqual(908);
        expect(sprite.y).toBeGreaterThanOrEqual(180);
        expect(sprite.y).toBeLessThanOrEqual(350);
        expect(sprite.alpha).toBeGreaterThanOrEqual(0.22);
        expect(sprite.alpha).toBeLessThanOrEqual(0.77);
        expect({ x: sprite.x, y: sprite.y, alpha: sprite.alpha }).not.toEqual(original[index]);
      }
    }
    expect(scene.lamp.alpha).not.toBe(lamp);
    expect(scene.reflectedLight.alpha).not.toBe(floor);
  } finally {
    scene.root.destroy({ children: true });
    scene.texture.destroy(true);
  }
});
