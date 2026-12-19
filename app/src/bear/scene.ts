/**
 * The bear's clearing, drawn: the painted plate, the cut-outs behind him, the
 * rendered bear, and the cut-outs in front. The scenery moves on every display
 * frame; he changes only when the director shows his next picture.
 *
 * His art arrives in stages, so a slow network shows him soon: the scenery
 * and his breathing first, which is enough to draw him standing, then one
 * action after another.
 */
import { STAGE_HEIGHT, STAGE_WIDTH } from "../stage.js";
import { BEHIND, FRONT, Prop, bearBox } from "./layout.js";
import { Clip, decodeManifest } from "./manifest.js";
import { drawCutout, drawLeaves, drawMotes } from "./scenery.js";
import { PLUSH_PATCH, Plush, drawPlush } from "./plush.js";
import type { StagePoint } from "./layout.js";
import { Facing } from "./director.js";
import type { Director } from "./director.js";
import type { Manifest } from "./manifest.js";
import type { ClearingBalloons } from "../balloons/clearing.js";

/** Everything the clearing is drawn from. */
export interface Art {
  readonly manifest: Manifest;
  /** The painted clearing, the stage's own shape. */
  readonly plate: HTMLImageElement;
  readonly props: Readonly<Record<Prop, HTMLImageElement>>;
  /** His rendered pictures, clip by clip. A clip is here once every picture of it has arrived. */
  readonly frames: ReadonlyMap<Clip, readonly HTMLImageElement[]>;
}

/** The art he wakes with, and the rest of it on its way. */
export interface Arriving {
  /** The scenery and his breathing. The other clips join its `frames` as they arrive. */
  readonly art: Art;
  /** Settles once every clip has arrived, and rejects with `FAIRY_BEAR_ART` naming the first picture that could not be loaded. */
  readonly rest: Promise<void>;
}

/** The order his other actions arrive in: the wave first, then turns and walks, balloon grab/carry right after walking, then sitting, its fidgets, and his look round. */
const LATER: readonly (readonly Clip[])[] = [
  [Clip.Wave],
  [Clip.TurnRight, Clip.WalkRight, Clip.StopRight],
  [Clip.TurnLeft, Clip.WalkLeft, Clip.StopLeft],
  [
    Clip.GrabRight, Clip.GrabLeft, Clip.CarryWalkRight, Clip.CarryWalkLeft,
    Clip.CarryTurnRight, Clip.CarryTurnLeft, Clip.CarryStopRight, Clip.CarryStopLeft,
    Clip.CarryIdle, Clip.CarryRelease,
  ],
  [Clip.SitDown, Clip.StandUp, Clip.SitIdle],
  [Clip.SitLookLeft, Clip.SitLookRight, Clip.SitFeet, Clip.SitPat, Clip.SitWave],
  [Clip.Look],
];

/** The pictures that are not of him: the plate and the three cut-outs. */
const SCENERY = 4;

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
    image.onerror = (): void => { reject(new Error(`FAIRY_BEAR_ART: ${url} could not be loaded. Reload the page to fetch it again.`)); };
    image.src = url;
  });
  await image.decode();
  return image;
}

/**
 * Load the clearing's art, the scenery and his breathing first.
 *
 * @param arrived - Told after each picture arrives how many have, and how many there are in all.
 * @param folder - The folder holding the plate, the cut-outs, the manifest and his pictures.
 * @returns The art once he can be drawn standing, and a promise for the rest of it.
 * @throws Error `FAIRY_BEAR_MANIFEST_MISSING` when the folder serves no manifest, and whatever `decodeManifest` and `picture` throw.
 */
export async function loadArt(arrived: (got: number, all: number) => void, folder = "/bear", version = ""): Promise<Arriving> {
  const response = await fetch(`${folder}/sprites.json`);
  if (!response.ok) throw new Error(`FAIRY_BEAR_MANIFEST_MISSING: ${folder}/sprites.json answered ${String(response.status)}.`);
  const parsed: unknown = await response.json();
  const manifest = decodeManifest(parsed);
  const all = SCENERY + Object.values(manifest.frames).reduce((sum, count) => sum + count, 0);
  const suffix = version === "" ? "" : `?v=${encodeURIComponent(version)}`;
  let got = 0;
  const one = async (name: string): Promise<HTMLImageElement> => {
    const image = await picture(`${folder}/${name}.webp${suffix}`);
    got += 1;
    arrived(got, all);
    return image;
  };
  const frames = new Map<Clip, readonly HTMLImageElement[]>();
  const clip = async (name: Clip): Promise<void> => {
    frames.set(name, await Promise.all(Array.from({ length: manifest.frames[name] }, (_, index) => one(`spr_${name}_${String(index).padStart(2, "0")}`))));
  };
  const [plate, thicket, mossrock, ferns] = await Promise.all([one("clearing"), one(Prop.Thicket), one(Prop.MossRock), one(Prop.Ferns), clip(Clip.Idle)]);
  const later = async (): Promise<void> => {
    for (const group of LATER) await Promise.all(group.map(clip));
  };
  return { art: { manifest, plate, props: { thicket, mossrock, ferns }, frames }, rest: later() };
}

export class Scene {
  balloons: ClearingBalloons | null = null;
  /** Offscreen contact-patch canvas sized from `PLUSH_PATCH` for local plush deformation. */
  readonly plushCanvas: HTMLCanvasElement;
  private readonly context: CanvasRenderingContext2D;
  private readonly plushLayer: CanvasRenderingContext2D;
  private scale = 1;
  private readonly plush = new Plush();
  private pressure = 0;

  /** Sampled plush dent pressure in [0, 1] from the most recent draw. */
  get pokePressure(): number { return this.pressure; }

  /** Press only the touched patch, following his body as he moves. */
  poke(point: StagePoint, seconds: number): void {
    this.plush.press({ x: point.x - this.director.x, y: point.y }, seconds);
  }

  release(seconds: number): void { this.plush.release(seconds); }

  /**
   * @param canvas - The canvas the clearing is drawn on.
   * @param art - The clearing's art.
   * @param director - Who says which picture of the bear to draw, and where.
   * @throws Error `FAIRY_BEAR_CANVAS` when the canvas gives no two-dimensional context.
   */
  constructor(readonly canvas: HTMLCanvasElement, private readonly art: Art, private readonly director: Director) {
    this.context = canvasContext(canvas);
    this.plushCanvas = document.createElement("canvas");
    this.plushCanvas.width = PLUSH_PATCH;
    this.plushCanvas.height = PLUSH_PATCH;
    this.plushLayer = canvasContext(this.plushCanvas);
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
    const frame = frames.get(shot.clip)?.[shot.picture];
    if (frame === undefined) throw new Error(`FAIRY_BEAR_PICTURE: The art holds no picture ${String(shot.picture)} of ${shot.clip}.`);
    c.setTransform(this.scale, 0, 0, this.scale, 0, 0);
    c.imageSmoothingQuality = "high";
    c.drawImage(plate, 0, 0, STAGE_WIDTH, STAGE_HEIGHT);
    drawMotes(c, seconds);
    for (const cutout of BEHIND) drawCutout(c, props[cutout.prop], cutout, seconds);
    drawLeaves(c, seconds);
    const balloons = this.balloons;
    const heartInFront = this.director.facing !== Facing.Left;
    if (balloons !== null) {
      balloons.draw(c, "letters");
      if (!heartInFront) balloons.draw(c, "heart");
    }
    const box = bearBox(this.director.x, manifest, this.scale);
    const press = this.plush.sample(seconds);
    this.pressure = press === null ? 0 : press.pressure;
    if (press === null) c.drawImage(frame, box.x, box.y, box.width, box.height);
    else drawPlush(c, frame, box,
      { x: press.point.x + this.director.x, y: press.point.y }, press.pressure, this.plushLayer);
    if (balloons !== null && heartInFront) balloons.draw(c, "heart");
    for (const cutout of FRONT) drawCutout(c, props[cutout.prop], cutout, seconds);
  }
}

function canvasContext(canvas: HTMLCanvasElement): CanvasRenderingContext2D {
  const context = canvas.getContext("2d");
  if (context === null) throw new Error("FAIRY_BEAR_CANVAS: A two-dimensional canvas is required.");
  return context;
}
