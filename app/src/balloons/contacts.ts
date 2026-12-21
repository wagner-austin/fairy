import type { Letter, Rectangle } from "./manifest.js";
import { bounds, maskSweeps, toLocal, toWorld } from "./rotation.js";
import type { Interval, Point, Pose } from "./rotation.js";

export interface Contact { readonly x: number; readonly y: number; readonly depth: number }

export interface CollidableBody extends Pose { readonly letter: Letter }

const FINGER_RADIUS = 32;

/** Minimum translation separating two rectangles, normal pointing from a to b. */
export function rectangleContact(a: Rectangle, b: Rectangle): Contact | null {
  const dx = b.x + b.width / 2 - a.x - a.width / 2;
  const dy = b.y + b.height / 2 - a.y - a.height / 2;
  const px = (a.width + b.width) / 2 - Math.abs(dx);
  const py = (a.height + b.height) / 2 - Math.abs(dy);
  if (px <= 0 || py <= 0) return null;
  return px < py ? { x: Math.sign(dx) || 1, y: 0, depth: px }
    : { x: 0, y: Math.sign(dy) || 1, depth: py };
}

/** Exact oriented mask-strip contact between two rotated foil bodies, normal from a to b. */
export function letterContact(a: CollidableBody, b: CollidableBody): Contact | null {
  if (rectangleContact(bounds(a), bounds(b)) === null) return null;
  const { horizontal, vertical, intersects } = maskSweeps(a, a.letter.colliders, b, b.letter.colliders);
  if (!intersects) return null;
  const x = escapeDistance(horizontal);
  const y = escapeDistance(vertical);
  return Math.abs(x) < Math.abs(y)
    ? { x: -Math.sign(x), y: 0, depth: Math.abs(x) }
    : { x: 0, y: -Math.sign(y), depth: Math.abs(y) };
}

/** Exit the connected forbidden interval containing zero, not just one mask strip. */
function escapeDistance(intervals: Interval[]): number {
  intervals.sort((a, b) => a.low - b.low);
  let low = Infinity; let high = -Infinity;
  for (const interval of intervals) {
    if (interval.low >= high) {
      if (low < 0 && high > 0) break;
      low = interval.low;
      high = interval.high;
    } else {
      high = Math.max(high, interval.high);
    }
  }
  return -low < high ? low : high;
}

/** Contact between a circular pointer/finger point and a rotated foil body's collider strips. */
export function fingerContact(point: Point, body: CollidableBody): Contact | null {
  const local = toLocal(body, point);
  const horizontal: Interval[] = [];
  const vertical: Interval[] = [];
  let intersects = false;
  for (const box of body.letter.colliders) {
    const x = box.x - local.x; const y = box.y - local.y;
    const dx = Math.max(x, 0, -x - box.width);
    const dy = Math.max(y, 0, -y - box.height);
    if (dy < FINGER_RADIUS) {
      const reach = Math.sqrt(FINGER_RADIUS ** 2 - dy ** 2);
      const low = x - reach; const high = x + box.width + reach;
      horizontal.push({ low, high });
      if (low < 0 && high > 0) intersects = true;
    }
    if (dx < FINGER_RADIUS) {
      const reach = Math.sqrt(FINGER_RADIUS ** 2 - dx ** 2);
      vertical.push({ low: y - reach, high: y + box.height + reach });
    }
  }
  if (!intersects) return null;
  const x = escapeDistance(horizontal); const y = escapeDistance(vertical);
  const contact = Math.abs(x) < Math.abs(y)
    ? { x: -Math.sign(x), y: 0, depth: Math.abs(x) }
    : { x: 0, y: -Math.sign(y), depth: Math.abs(y) };
  const c = Math.cos(body.angle), s = Math.sin(body.angle);
  return { x: contact.x * c - contact.y * s, y: contact.x * s + contact.y * c, depth: contact.depth };
}

/** Sprite-local neck attachment point at the lowest visible collider strip of the heart foil. */
export function heartKnotLocal(letter: Letter): Point {
  let bestBottom = -1;
  let x = letter.width * 0.5;
  let y = letter.height;
  for (const box of letter.colliders) {
    const bottom = box.y + box.height;
    if (bottom > bestBottom) {
      bestBottom = bottom;
      x = box.x + box.width * 0.5;
      y = bottom - Math.min(1.5, box.height * 0.2);
    }
  }
  return { x, y };
}

/** World-space neck attachment point where the braided cord joins the visible heart tip. */
export function heartKnot(heart: CollidableBody): Point {
  return toWorld(heart, heartKnotLocal(heart.letter));
}
