/**
 * The bear's clearing, drawn: the painted plate, the cut-outs behind him, the
 * rendered bear, and the cut-outs in front. The scenery moves on every display
 * frame; he changes only when the director shows his next picture.
 */
import { STAGE_HEIGHT, STAGE_WIDTH } from "../stage.js";
import { BEAR_HEIGHT, BEHIND, FRONT, GROUND_Y, Prop } from "./layout.js";
import { Clip, decodeManifest } from "./manifest.js";
import { drawCutout, drawMotes } from "./scenery.js";
import type { Director } from "./director.js";
import type { Manifest } from "./manifest.js";

/** Everything the clearing is drawn from. */
export interface Art {
  readonly manifest: Manifest;
  /** The painted clearing, the stage's own shape. */
  readonly plate: HTMLImageElement;
  readonly props: Readonly<Record<Prop, HTMLImageElement>>;
  /** His rendered pictures, clip by clip. */
  readonly frames: Readonly<Record<Clip, readonly HTMLImageElement[]>>;
}

/**
 * Load and decode one picture.
 *
 * @param url - The picture's address.
 * @returns The decoded picture.
 * @throws Error `FAIRY_BEAR_ART` naming the address when it cannot be loaded.
 */
export async function picture(url: string): Promise<HTMLImageElement> {
  const image = new Image();
  await new Promise<void>((resolve, reject) => {
    image.onload = (): void => { resolve(); };
    image.onerror = (): void => { reject(new Error(`FAIRY_BEAR_ART: ${url} could not be loaded.`)); };
    image.src = url;
  });
  await image.decode();
  return image;
}

/**
 * Load the clearing's art.
 *
 * @param bear - The folder holding the plate, the manifest and his pictures.
 * @param cutouts - The folder holding the storybook's cut-outs.
 * @returns The art, every picture decoded.
 * @throws Error `FAIRY_BEAR_MANIFEST_MISSING` when the folder serves no manifest, and whatever `decodeManifest` and `picture` throw.
 */
export async function loadArt(bear = "/bear", cutouts = "/storybook"): Promise<Art> {
  const response = await fetch(`${bear}/sprites.json`);
  if (!response.ok) throw new Error(`FAIRY_BEAR_MANIFEST_MISSING: ${bear}/sprites.json answered ${String(response.status)}.`);
  const parsed: unknown = await response.json();
  const manifest = decodeManifest(parsed);
  const clip = (name: Clip): Promise<HTMLImageElement[]> => Promise.all(
    Array.from({ length: manifest.frames[name] }, (_, index) => picture(`${bear}/spr_${name}_${String(index).padStart(2, "0")}.webp`)),
  );
  const [plate, mushroom, rock, grasses, idle, look, wave, turnR, turnL, walkR, walkL] = await Promise.all([
    picture(`${bear}/clearing.webp`), picture(`${cutouts}/${Prop.Mushroom}.png`), picture(`${cutouts}/${Prop.Rock}.png`), picture(`${cutouts}/${Prop.Grasses}.png`),
    clip(Clip.Idle), clip(Clip.Look), clip(Clip.Wave), clip(Clip.TurnRight), clip(Clip.TurnLeft), clip(Clip.WalkRight), clip(Clip.WalkLeft),
  ]);
  return { manifest, plate, props: { mushroom, rock, grasses }, frames: { idle, look, wave, turnR, turnL, walkR, walkL } };
}

export class Scene {
  private readonly context: CanvasRenderingContext2D;
  private scale = 1;

  /**
   * @param canvas - The canvas the clearing is drawn on.
   * @param art - The clearing's art.
   * @param director - Who says which picture of the bear to draw, and where.
   * @throws Error `FAIRY_BEAR_CANVAS` when the canvas gives no two-dimensional context.
   */
  constructor(readonly canvas: HTMLCanvasElement, private readonly art: Art, private readonly director: Director) {
    const context = canvas.getContext("2d");
    if (context === null) throw new Error("FAIRY_BEAR_CANVAS: A two-dimensional canvas is required.");
    this.context = context;
    this.resize(1);
  }

  /**
   * Give the canvas the pixels for one stage pixel drawn at this scale.
   *
   * @param scale - Canvas pixels per stage pixel.
   */
  resize(scale: number): void {
    this.scale = scale;
    this.canvas.width = Math.round(STAGE_WIDTH * scale);
    this.canvas.height = Math.round(STAGE_HEIGHT * scale);
  }

  /**
   * Draw the clearing.
   *
   * @param seconds - The time in the scene, which the scenery's movement follows.
   * @throws Error `FAIRY_BEAR_PICTURE` when the art holds no such picture of him.
   */
  draw(seconds: number): void {
    const c = this.context;
    const { manifest, plate, props, frames } = this.art;
    const shot = this.director.shot;
    const frame = frames[shot.clip][shot.picture];
    if (frame === undefined) throw new Error(`FAIRY_BEAR_PICTURE: The art holds no picture ${String(shot.picture)} of ${shot.clip}.`);
    c.setTransform(this.scale, 0, 0, this.scale, 0, 0);
    c.imageSmoothingQuality = "high";
    c.drawImage(plate, 0, 0, STAGE_WIDTH, STAGE_HEIGHT);
    drawMotes(c, seconds);
    for (const cutout of BEHIND) drawCutout(c, props[cutout.prop], cutout, seconds);
    const height = BEAR_HEIGHT * manifest.frameHeightsPerBear;
    const width = height * manifest.frameAspect;
    // On a whole canvas pixel, so his fur is not smeared between two as he walks.
    const left = Math.round((this.director.x - width / 2) * this.scale) / this.scale;
    c.drawImage(frame, left, GROUND_Y - manifest.groundInFrame * height, width, height);
    for (const cutout of FRONT) drawCutout(c, props[cutout.prop], cutout, seconds);
  }
}
