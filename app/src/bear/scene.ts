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
import { IMAGE_RETRY_DELAYS_MS, loadImageWithRetry } from "../image-load.js";
import type { ImagePriority } from "../image-load.js";
import { bearBox } from "./layout.js";
import type { Prop, StagePoint } from "./layout.js";
import { Clip, decodeManifest } from "./manifest.js";
import { drawCutout } from "./scenery.js";
import { PLUSH_PATCH, Plush, drawPlush } from "./plush.js";
import { DEFAULT_THEMES, DEFAULT_THEME_ID, resolvePlateFolder, themeProps } from "./themes.js";
import type { ThemeRegistry, ThemeSpec, ThemeWeather } from "./themes.js";
import { Facing } from "./director.js";
import type { Director } from "./director.js";
import type { Manifest } from "./manifest.js";
import type { ClearingBalloons } from "../balloons/clearing.js";
import rawBearManifest from "../../static/bear/sprites.json" with { type: "json" };

/** Validated studio bear manifest bundled at build time (zero runtime JSON fetch). */
export const BEAR_MANIFEST: Manifest = decodeManifest(rawBearManifest);

/** Priority hint applied to each queued picture request. */
export type PicturePriority = ImagePriority;

/** Backoff delays in milliseconds used by `picture` before rejecting `FAIRY_BEAR_ART`. */
export const PICTURE_RETRY_DELAYS_MS: readonly number[] = IMAGE_RETRY_DELAYS_MS;

/** Function loading and decoding one picture URL with a fetch priority hint. */
export type PictureLoader = (url: string, priority: PicturePriority) => Promise<HTMLImageElement>;

/** Theme options accepted by `loadArt`. */
export interface LoadArtOptions {
  /** Registered theme id (defaults to `"woodland"`). */
  readonly theme?: string | undefined;
  /** Optional override for the plate's URL folder (e.g. `"/bear"` on hosted mirror). */
  readonly plateFolder?: string | undefined;
  /** Theme registry to resolve against (defaults to `DEFAULT_THEMES`). */
  readonly themes?: ThemeRegistry | undefined;
  /** Optional abort signal that stops draining queued pictures when startup fails. */
  readonly signal?: AbortSignal | undefined;
}

/** One picture in the single priority load queue. */
export type QueuedPicture =
  | { readonly kind: "plate"; readonly name: string; readonly folder: string; readonly priority: "high" }
  | { readonly kind: "prop"; readonly name: Prop; readonly folder: string; readonly priority: "high" }
  | { readonly kind: "frame"; readonly name: string; readonly folder: string; readonly clip: Clip; readonly frameIndex: number; readonly priority: PicturePriority };

/** Everything the clearing is drawn from. */
export interface Art {
  readonly manifest: Manifest;
  readonly theme: ThemeSpec;
  /** The painted clearing, the stage's own shape. */
  readonly plate: HTMLImageElement;
  readonly props: ReadonlyMap<Prop, HTMLImageElement>;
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

/** Priority order for non-wake clips (used for request issue order, with no barriers between clips). */
export const LATER_CLIPS: readonly Clip[] = [
  Clip.Wave,
  Clip.TurnRight, Clip.WalkRight, Clip.StopRight,
  Clip.TurnLeft, Clip.WalkLeft, Clip.StopLeft,
  Clip.GrabRight, Clip.GrabLeft, Clip.CarryWalkRight, Clip.CarryWalkLeft,
  Clip.CarryTurnRight, Clip.CarryTurnLeft, Clip.CarryStopRight, Clip.CarryStopLeft,
  Clip.CarryIdle, Clip.CarryRelease,
  Clip.SitDown, Clip.StandUp, Clip.SitIdle,
  Clip.SitLookLeft, Clip.SitLookRight, Clip.SitFeet, Clip.SitPat, Clip.SitWave,
  Clip.Look,
];

function clipFrames(manifest: Manifest, clip: Clip, folder: string, priority: PicturePriority): readonly QueuedPicture[] {
  return Array.from({ length: manifest.frames[clip] }, (_, frameIndex): QueuedPicture => ({
    kind: "frame",
    name: `spr_${clip}_${String(frameIndex).padStart(2, "0")}`,
    folder,
    clip,
    frameIndex,
    priority,
  }));
}

/** Build the single priority queue: theme plate, theme cut-out props, and idle (`high`), then `LATER_CLIPS` (`low`). */
export function buildLoadQueue(
  manifest: Manifest,
  theme: ThemeSpec = DEFAULT_THEMES.get(DEFAULT_THEME_ID),
  folder = "/bear",
  plateFolder?: string | undefined,
): readonly QueuedPicture[] {
  return [
    { kind: "plate", name: theme.plate, folder: resolvePlateFolder(theme, folder, plateFolder), priority: "high" },
    ...themeProps(theme).map((prop): QueuedPicture => ({ kind: "prop", name: prop, folder, priority: "high" })),
    ...clipFrames(manifest, Clip.Idle, folder, "high"),
    ...LATER_CLIPS.flatMap(clip => clipFrames(manifest, clip, folder, "low")),
  ];
}

function emptyClipBuckets(): Record<Clip, Promise<HTMLImageElement>[]> {
  return {
    idle: [], look: [], wave: [], turnR: [], turnL: [], stopR: [], stopL: [],
    walkR: [], walkL: [], sitDown: [], standUp: [], sitIdle: [], sitLookL: [],
    sitLookR: [], sitFeet: [], sitPat: [], sitWave: [], grabR: [], grabL: [],
    carryWalkR: [], carryWalkL: [], carryTurnR: [], carryTurnL: [],
    carryStopR: [], carryStopL: [], carryIdle: [], carryRelease: [],
  };
}

/**
 * Load and decode one picture, retrying transient load or decode failures with short backoff.
 *
 * @param url - The picture's address.
 * @param priority - Browser fetch priority hint (`high` for wake set, `low` for the rest).
 * @returns The decoded picture.
 * @throws Error `FAIRY_BEAR_ART` naming the address when every attempt fails.
 */
export function picture(url: string, priority: PicturePriority = "high"): Promise<HTMLImageElement> {
  return loadImageWithRetry(
    url,
    priority,
    failedUrl => `FAIRY_BEAR_ART: ${failedUrl} could not be loaded. Reload the page to fetch it again.`,
  );
}

/** Maximum concurrent picture requests/decodes in flight across the single priority queue. */
export const LOAD_CONCURRENCY = 8;

/**
 * Load the clearing's art through one barrier-free, bounded-concurrency priority queue.
 *
 * Drains `buildLoadQueue(manifest)` strictly in priority order (`high` scenery + idle first,
 * then `low` `LATER_CLIPS`), refilling each slot as soon as any picture decodes so there are
 * no group barriers and no HTTP/2 burst starvation on slower connections.
 *
 * @param arrived - Told after each picture decodes how many have, and how many there are in all.
 * @param folder - The folder holding the plate, the cut-outs and his pictures.
 * @param version - Optional content hash query token (`?v=...`).
 * @param manifest - Validated bear manifest (defaults to the build-bundled studio manifest).
 * @param loadPicture - Picture loader (defaults to `picture`).
 * @returns The art once he can be drawn standing, and a promise for the rest of it.
 */
export async function loadArt(
  arrived: (got: number, all: number) => void,
  folder = "/bear",
  version = "",
  manifest: Manifest = BEAR_MANIFEST,
  loadPicture: PictureLoader = picture,
  options: LoadArtOptions = {},
): Promise<Arriving> {
  const registry = options.themes ?? DEFAULT_THEMES;
  const theme = registry.get(options.theme ?? DEFAULT_THEME_ID);
  const queue = buildLoadQueue(manifest, theme, folder, options.plateFolder);
  const all = queue.length;
  const suffix = version === "" ? "" : `?v=${encodeURIComponent(version)}`;
  const frames = new Map<Clip, readonly HTMLImageElement[]>();
  const buckets = emptyClipBuckets();
  const tasks: (() => Promise<void>)[] = [];
  let got = 0;
  const enqueue = (itemFolder: string, name: string, priority: PicturePriority): Promise<HTMLImageElement> =>
    new Promise<HTMLImageElement>((resolve, reject) => {
      tasks.push(() => loadPicture(`${itemFolder}/${name}.webp${suffix}`, priority).then(image => {
        got += 1;
        arrived(got, all);
        resolve(image);
      }, reject));
    });
  const plateFolder = resolvePlateFolder(theme, folder, options.plateFolder);
  const platePromise = enqueue(plateFolder, theme.plate, "high");
  const propPromises: (readonly [Prop, Promise<HTMLImageElement>])[] = [];
  for (const item of queue) {
    if (item.kind === "prop") propPromises.push([item.name, enqueue(item.folder, item.name, item.priority)]);
    else if (item.kind === "frame") buckets[item.clip].push(enqueue(item.folder, item.name, item.priority));
  }
  const completeClip = (clip: Clip): Promise<void> =>
    Promise.all(buckets[clip]).then(images => { frames.set(clip, images); });
  const wakeIdle = completeClip(Clip.Idle);
  const rest = Promise.all(LATER_CLIPS.map(completeClip)).then(() => undefined);
  rest.catch(() => undefined);
  const stop = (): void => { tasks.length = 0; };
  options.signal?.addEventListener("abort", stop, { once: true });
  const worker = async (): Promise<void> => {
    for (;;) {
      const next = tasks.shift();
      if (next === undefined) return;
      await next();
    }
  };
  for (let slot = 0; slot < LOAD_CONCURRENCY; slot += 1) void worker();
  try {
    const [plate, resolvedProps] = await Promise.all([
      platePromise,
      Promise.all(propPromises.map(async ([prop, promise]): Promise<readonly [Prop, HTMLImageElement]> => [prop, await promise])),
      wakeIdle,
    ]);
    return { art: { manifest, theme, plate, props: new Map(resolvedProps), frames }, rest };
  } catch (error) {
    stop();
    throw error;
  }
}

function requireProp(props: ReadonlyMap<Prop, HTMLImageElement>, prop: Prop): HTMLImageElement {
  const image = props.get(prop);
  if (image === undefined) throw new Error(`FAIRY_BEAR_PROP: The art holds no cut-out "${prop}".`);
  return image;
}

export class Scene {
  balloons: ClearingBalloons | null = null;
  /** Offscreen contact-patch canvas sized from `PLUSH_PATCH` for local plush deformation. */
  readonly plushCanvas: HTMLCanvasElement;
  private readonly context: CanvasRenderingContext2D;
  private readonly plushLayer: CanvasRenderingContext2D;
  private readonly weather: ThemeWeather;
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
    this.weather = art.theme.createWeather();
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
    const { manifest, theme, plate, props, frames } = this.art;
    const shot = this.director.shot;
    const frame = frames.get(shot.clip)?.[shot.picture];
    if (frame === undefined) throw new Error(`FAIRY_BEAR_PICTURE: The art holds no picture ${String(shot.picture)} of ${shot.clip}.`);
    c.setTransform(this.scale, 0, 0, this.scale, 0, 0);
    c.imageSmoothingQuality = "high";
    c.drawImage(plate, 0, 0, STAGE_WIDTH, STAGE_HEIGHT);
    this.weather.drawBack(c, seconds);
    for (const cutout of theme.cutouts.behind) drawCutout(c, requireProp(props, cutout.prop), cutout, seconds);
    this.weather.drawMid(c, seconds);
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
    for (const cutout of theme.cutouts.front) drawCutout(c, requireProp(props, cutout.prop), cutout, seconds);
    this.weather.drawFront(c, seconds);
  }
}

function canvasContext(canvas: HTMLCanvasElement): CanvasRenderingContext2D {
  const context = canvas.getContext("2d");
  if (context === null) throw new Error("FAIRY_BEAR_CANVAS: A two-dimensional canvas is required.");
  return context;
}
