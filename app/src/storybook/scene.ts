/** A live composition of Reels paintings and the registered twelve-pose atlas. */
import { Sequence } from "./sequence.js";
import { drawFigure } from "./figure.js";
import { loadEnvironment } from "./environment.js";
import type { Environment } from "./environment.js";

export interface Paintings {
  readonly environment: Environment;
  readonly fairy: HTMLImageElement | HTMLCanvasElement;
  readonly expressions: HTMLImageElement | HTMLCanvasElement;
}

export async function painting(name: string, canvas = document.createElement("canvas")): Promise<HTMLCanvasElement> {
  const image = new Image();
  image.src = `/storybook/${name}.webp`;
  await image.decode();
  const bitmap = await createImageBitmap(image, { premultiplyAlpha: "none" });
  canvas.width = image.width; canvas.height = image.height;
  const c = canvas.getContext("2d", { willReadFrequently: true });
  if (c === null) throw new Error("FAIRY_STUDY_PAINTING: Artwork decoding requires a two-dimensional canvas.");
  // Normalize once before scaled/clipped drawing: native WebP and unpremultiplied
  // bitmaps take different browser raster paths. This matches the original PNG.
  c.drawImage(bitmap, 0, 0); bitmap.close();
  return canvas;
}

export async function loadPaintings(): Promise<Paintings> {
  const [environment, fairy, expressions] = await Promise.all([loadEnvironment(), painting("turns-v2"), painting("expressions")]);
  return { environment, fairy, expressions };
}

export class Scene {
  readonly sequence = new Sequence();
  private readonly context: CanvasRenderingContext2D;
  constructor(readonly canvas: HTMLCanvasElement, private readonly paintings: Paintings) {
    if (paintings.fairy.width % 4 !== 0 || paintings.fairy.height % 3 !== 0) throw new Error("FAIRY_STUDY_ATLAS: The atlas must have four columns and three rows.");
    if (paintings.expressions.width !== 1536 || paintings.expressions.height !== 1024) throw new Error("FAIRY_STUDY_EXPRESSIONS: Facial landmarks require the 1536 by 1024 expression sheet.");
    const context = canvas.getContext("2d");
    if (context === null) throw new Error("FAIRY_STUDY_CANVAS: A two-dimensional canvas is required.");
    this.context = context;
    canvas.width = 1080;
    canvas.height = 1350;
  }

  draw(seconds: number): void {
    const c = this.context;
    const p = this.paintings;
    c.drawImage(p.environment.frame, 0, 0, 1080, 1350);
    const frame = this.sequence.pose.frame;
    drawFigure(c, p.fairy, p.expressions, frame, seconds, this.sequence.headTransition);
  }
}
