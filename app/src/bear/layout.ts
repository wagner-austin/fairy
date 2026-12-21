/**
 * Where everything in the bear's clearing sits, in stage pixels.
 *
 * The clearing is laid out once at the touchscreen's 1600 x 720 stage
 * (`../stage.ts`): the painted woodland glade fills it, the bear stands on the
 * open meadow band along its foot, the sunlit thicket and mossy boulder stand
 * behind him and sparse woodland ferns frame the far edges in front, so he
 * passes naturally between them as he walks.
 */
import { STAGE_HEIGHT, STAGE_WIDTH } from "../stage.js";
import { Posture } from "./director.js";
import type { Ground, Shot } from "./director.js";
import { pawAnchor } from "./manifest.js";
import type { Manifest } from "./manifest.js";

/** The line on the stage his feet stand on. */
export const GROUND_Y = 672;

/** His height on the stage. */
export const BEAR_HEIGHT = 320;

/** Drop radius in stage pixels around the bear's attach center where a released string attaches. */
export const BEAR_ATTACH_RADIUS = 160;

/** Where he starts and how far he walks either way. */
export const GROUND: Ground = { start: 620, left: 170, right: 1430, bearHeight: BEAR_HEIGHT };

/** The painted woodland cut-outs, by the name of each picture file. */
export enum Prop { Thicket = "thicket", MossRock = "mossrock", Ferns = "ferns" }

/** One cut-out standing in the clearing. */
export interface Cutout {
  readonly prop: Prop;
  /** Its drawn height. */
  readonly height: number;
  /** The point inside the picture it is held by, as shares of its width and height. */
  readonly pivotX: number;
  readonly pivotY: number;
  /** Where that point sits on the stage. */
  readonly x: number;
  readonly y: number;
  /** How far it leans either way as it sways, in radians, and the seconds one sway takes. */
  readonly sway: number;
  readonly period: number;
  /** Whether the picture is drawn flipped left to right. */
  readonly mirrored: boolean;
}

/** The cut-outs behind him, farthest first. */
export const BEHIND: readonly Cutout[] = [
  { prop: Prop.Thicket, height: 380, pivotX: 0.55, pivotY: 0.96, x: 1340, y: 650, sway: 0.005, period: 13, mirrored: false },
  { prop: Prop.Thicket, height: 300, pivotX: 0.55, pivotY: 0.96, x: 220, y: 648, sway: 0.004, period: 15, mirrored: true },
  { prop: Prop.MossRock, height: 180, pivotX: 0.5, pivotY: 0.95, x: 1170, y: 666, sway: 0, period: 1, mirrored: false },
];

/** The cut-outs in front of him, framing the far corners so the meadow stays open. */
export const FRONT: readonly Cutout[] = [
  { prop: Prop.Ferns, height: 360, pivotX: 0.45, pivotY: 0.96, x: 115, y: 738, sway: 0.009, period: 6.5, mirrored: false },
  { prop: Prop.Ferns, height: 330, pivotX: 0.45, pivotY: 0.96, x: 1495, y: 742, sway: 0.008, period: 7.5, mirrored: true },
];

/** A point on the stage. */
export interface StagePoint { readonly x: number; readonly y: number }

/** Where an element lies in the window, as `getBoundingClientRect` gives it. */
export interface Box { readonly left: number; readonly top: number; readonly width: number; readonly height: number }

/**
 * A touch on the canvas, as a point on the stage.
 *
 * @param clientX - The touch in the window, across.
 * @param clientY - The touch in the window, down.
 * @param box - Where the canvas lies in the window.
 * @returns The same point in stage pixels.
 */
export function stagePoint(clientX: number, clientY: number, box: Box): StagePoint {
  return { x: (clientX - box.left) * STAGE_WIDTH / box.width, y: (clientY - box.top) * STAGE_HEIGHT / box.height };
}

/**
 * Whether a point on the stage is on the bear.
 *
 * @param point - The point.
 * @param bearX - Where he stands along the ground.
 * @returns True inside the upright box round his body, from just under his feet to just over his ears.
 */
export function touchesBear(point: StagePoint, bearX: number): boolean {
  return Math.abs(point.x - bearX) < BEAR_HEIGHT * 0.36 && point.y > GROUND_Y - BEAR_HEIGHT * 1.05 && point.y < GROUND_Y + 20;
}

/** Where the rendered bear frame sits on the stage. */
export interface BearBox { readonly x: number; readonly y: number; readonly width: number; readonly height: number }

/** Stage rectangle for the bear sprite at a ground x and backing scale. */
export function bearBox(bearX: number, manifest: Manifest, scale = 1): BearBox {
  const height = BEAR_HEIGHT * manifest.frameHeightsPerBear;
  const width = height * manifest.frameAspect;
  // On a whole canvas pixel, so his fur is not smeared between two as he walks.
  const x = Math.round((bearX - width / 2) * scale) / scale;
  const y = GROUND_Y - manifest.groundInFrame * height;
  return { x, y, width, height };
}

/** Center of the bear's balloon-string attach zone in stage pixels for his current posture. */
export function bearAttachPoint(bearX: number, posture: Posture): StagePoint {
  return { x: bearX, y: GROUND_Y - BEAR_HEIGHT * (posture === Posture.Sitting ? 0.35 : 0.52) };
}

/** Stage coordinates of the bear's projected right-paw grip center for a carry shot, or null. */
export function pawStagePoint(bearX: number, manifest: Manifest, shot: Shot, scale = 1): StagePoint | null {
  const anchor = pawAnchor(manifest, shot.clip, shot.picture);
  if (anchor === null) return null;
  const box = bearBox(bearX, manifest, scale);
  return { x: box.x + anchor.u * box.width, y: box.y + anchor.v * box.height };
}

/** Fallback carry-idle right-paw stage point used while transitioning from seated/standUp into carry. */
export function idleCarryPawPoint(bearX: number, manifest: Manifest, scale = 1): StagePoint {
  const anchor = manifest.pawAnchors.carryIdle[0];
  if (anchor === undefined) throw new Error("FAIRY_BEAR_PAW_ANCHOR: carryIdle holds no picture 0.");
  const box = bearBox(bearX, manifest, scale);
  return { x: box.x + anchor.u * box.width, y: box.y + anchor.v * box.height };
}

/** Stage coordinates of the bear's carry paw for any shot, falling back to carryIdle frame 0 when non-carry. */
export function carryPawPoint(bearX: number, manifest: Manifest, shot: Shot, scale = 1): StagePoint {
  return pawStagePoint(bearX, manifest, shot, scale) ?? idleCarryPawPoint(bearX, manifest, scale);
}

/**
 * How many canvas pixels to draw each stage pixel with.
 *
 * The touchscreen shows the stage one to one. A phone shows it on a denser
 * screen, and there the canvas holds up to twice the pixels so his fur is not
 * drawn small and stretched.
 *
 * @param shownHeight - The canvas's height on the page, in CSS pixels.
 * @param pixelRatio - The screen's device pixels per CSS pixel.
 * @returns A factor from 1 to 2.
 */
export function backingScale(shownHeight: number, pixelRatio: number): number {
  return Math.min(2, Math.max(1, shownHeight * pixelRatio / STAGE_HEIGHT));
}
