import { fitStage } from "../stage.js";
import { balloonManifest } from "./manifest.js";
import type { BalloonManifest } from "./manifest.js";
import { BalloonWorld } from "./physics.js";
import type { Body } from "./physics.js";
import { drawNeckTie, drawString } from "./rope-render.js";
import rawBalloonManifest from "../../static/balloons/sprites.json" with { type: "json" };

/** Validated studio balloon manifest bundled at build time (zero runtime JSON fetch). */
export const BALLOON_MANIFEST: BalloonManifest = balloonManifest.parse(rawBalloonManifest);

export interface BalloonArt {
  readonly manifest: BalloonManifest;
  readonly images: ReadonlyMap<string, HTMLImageElement>;
}

/** Maximum concurrent low-priority balloon sprite loads so wake assets keep the wire on slow links. */
export const BALLOON_CONCURRENCY = 4;

/** Decode only the studio's bundled manifest and its explicitly named PNG sprites. */
export async function loadBalloons(base: string, version = "", manifest: BalloonManifest = BALLOON_MANIFEST): Promise<BalloonArt> {
  const suffix = version === "" ? "" : `?v=${encodeURIComponent(version)}`;
  const images = new Map<string, HTMLImageElement>();
  const pending = [...manifest.letters];
  const worker = async (): Promise<void> => {
    for (;;) {
      const letter = pending.shift();
      if (letter === undefined) return;
      const url = `${base}/${letter.image}${suffix}`;
      const image = new Image();
      image.fetchPriority = "low";
      await new Promise<void>((resolve, reject) => {
        image.onload = (): void => { resolve(); };
        image.onerror = (): void => { reject(new Error(`BALLOON_SPRITE: ${url} could not be loaded.`)); };
        image.src = url;
      });
      await image.decode();
      if (image.naturalWidth !== Math.round(letter.width * manifest.pixelRatio) ||
        image.naturalHeight !== Math.round(letter.height * manifest.pixelRatio)) throw new Error(`BALLOON_SIZE: ${letter.id}`);
      images.set(letter.id, image);
    }
  };
  await Promise.all(Array.from({ length: BALLOON_CONCURRENCY }, () => worker()));
  return { manifest, images };
}

export class BalloonScene {
  readonly world: BalloonWorld;
  private readonly context: CanvasRenderingContext2D;

  constructor(readonly canvas: HTMLCanvasElement, readonly art: BalloonArt) {
    const context = canvas.getContext("2d");
    if (context === null) throw new Error("BALLOON_CANVAS: Canvas2D is unavailable");
    this.context = context;
    this.world = new BalloonWorld(art.manifest);
    for (const letter of art.manifest.letters) {
      if (!art.images.has(letter.id)) throw new Error(`BALLOON_IMAGE: ${letter.id}`);
    }
  }

  resize(width: number, height: number, pixelRatio: number): void {
    const { stageWidth, stageHeight } = this.art.manifest;
    const fit = fitStage(width, height, stageWidth, stageHeight);
    this.canvas.style.width = `${String(fit.width)}px`;
    this.canvas.style.height = `${String(fit.height)}px`;
    const backing = Math.min(2, pixelRatio);
    this.canvas.width = Math.round(fit.width * backing);
    this.canvas.height = Math.round(fit.height * backing);
  }

  draw(): void {
    const { stageWidth, stageHeight } = this.art.manifest;
    const ctx = this.context;
    ctx.setTransform(this.canvas.width / stageWidth, 0, 0, this.canvas.height / stageHeight, 0, 0);
    ctx.clearRect(0, 0, stageWidth, stageHeight);
    drawBalloons(ctx, this.art, this.world);
  }
}

export type BalloonLayer = "all" | "letters" | "heart";

function drawBody(ctx: CanvasRenderingContext2D, art: BalloonArt, body: Body): void {
  const image = art.images.get(body.letter.id);
  if (image === undefined) throw new Error(`BALLOON_IMAGE: ${body.letter.id}`);
  ctx.save();
  ctx.translate(body.x + body.letter.width / 2, body.y + body.letter.height / 2);
  ctx.rotate(body.angle);
  ctx.drawImage(image, -body.letter.width / 2, -body.letter.height / 2, body.letter.width, body.letter.height);
  ctx.restore();
}

/** Draw all balloons, only the letter banner, or only the unified heart + braided string + neck bow. */
export function drawBalloons(
  ctx: CanvasRenderingContext2D,
  art: BalloonArt,
  world: BalloonWorld,
  showString = false,
  layer: BalloonLayer = "all",
): void {
  if (layer !== "heart") {
    for (const body of world.bodies) {
      if (body.letter.role !== "heart") drawBody(ctx, art, body);
    }
  }
  if (layer === "letters") return;
  const heart = world.heartBody();
  if (showString && world.rope !== null) drawString(ctx, world.rope);
  if (heart !== null) drawBody(ctx, art, heart);
  if (showString && world.rope !== null) drawNeckTie(ctx, world.rope);
}
