/**
 * Local light and drifting fireflies, following Lantern Dock comp4.py's
 * soft glow and independent phase motion. The room painting never warps.
 */
import { Container, Sprite, Texture } from "pixi.js";

export interface Atmosphere {
  readonly root: Container;
  readonly lamp: Sprite;
  readonly reflectedLight: Sprite;
  readonly fireflies: readonly Sprite[];
  readonly texture: Texture;
}

/** One reusable soft light texture, generated once rather than filtered per frame. */
function glowTexture(canvas: HTMLCanvasElement): Texture {
  canvas.width = 128;
  canvas.height = 128;
  const context = canvas.getContext("2d");
  if (context === null) throw new Error("ATMOSPHERE_CANVAS_UNAVAILABLE: cannot paint the light texture");
  const gradient = context.createRadialGradient(64, 64, 0, 64, 64, 64);
  gradient.addColorStop(0, "rgba(255,235,190,1)");
  gradient.addColorStop(0.15, "rgba(255,215,150,0.55)");
  gradient.addColorStop(0.5, "rgba(255,190,120,0.12)");
  gradient.addColorStop(1, "rgba(255,180,100,0)");
  context.fillStyle = gradient;
  context.fillRect(0, 0, 128, 128);
  return Texture.from(canvas);
}

/** A light on the same stage as the painting. */
function light(texture: Texture, x: number, y: number, width: number, height: number): Sprite {
  const sprite = new Sprite(texture);
  sprite.anchor.set(0.5);
  sprite.position.set(x, y);
  sprite.width = width;
  sprite.height = height;
  sprite.blendMode = "screen";
  return sprite;
}

/** Attach atmosphere behind the character, over the painted room. */
export function buildAtmosphere(canvas: HTMLCanvasElement): Atmosphere {
  const root = new Container();
  root.eventMode = "none";
  const texture = glowTexture(canvas);
  const lamp = light(texture, 230, 215, 460, 400);
  const reflectedLight = light(texture, 585, 585, 680, 180);
  const fireflies = Array.from({ length: 12 }, (_, index) =>
    light(texture, 0, 0, 12 + index % 3 * 3, 12 + index % 3 * 3));
  root.addChild(lamp, reflectedLight, ...fireflies);
  return { root, lamp, reflectedLight, fireflies, texture };
}

/** Slow, smooth light changes; fireflies stay within the window opening. */
export function animateAtmosphere(scene: Atmosphere, time: number): void {
  const warmth = 0.5 + 0.5 * Math.sin(time * 0.65) * Math.sin(time * 0.23 + 1);
  scene.lamp.alpha = 0.12 + 0.24 * warmth;
  scene.reflectedLight.alpha = 0.08 + 0.14 * warmth;
  for (const [index, sprite] of scene.fireflies.entries()) {
    const phase = index * 2.399963;
    sprite.x = 800 + 108 * Math.sin(phase + time * (0.08 + index * 0.003));
    sprite.y = 265 + 85 * Math.cos(phase * 1.7 + time * 0.12);
    sprite.alpha = 0.22 + 0.55 * (0.5 + 0.5 * Math.sin(time * 0.8 + phase));
  }
}
