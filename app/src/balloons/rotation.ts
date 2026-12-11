import type { Rectangle } from "./manifest.js";

export interface Point { readonly x: number; readonly y: number }
export interface Pose extends Point { readonly angle: number; readonly letter: Rectangle }
export interface Interval { readonly low: number; readonly high: number }

/** Sprite coordinates to world coordinates, about the same centre used to draw. */
export function toWorld(body: Pose, point: Point): Point {
  const x = point.x - body.letter.width / 2, y = point.y - body.letter.height / 2;
  const c = Math.cos(body.angle), s = Math.sin(body.angle);
  return { x: body.x + body.letter.width / 2 + x * c - y * s,
    y: body.y + body.letter.height / 2 + x * s + y * c };
}

export function toLocal(body: Pose, point: Point): Point {
  const x = point.x - body.x - body.letter.width / 2, y = point.y - body.y - body.letter.height / 2;
  const c = Math.cos(body.angle), s = Math.sin(body.angle);
  return { x: body.letter.width / 2 + x * c + y * s, y: body.letter.height / 2 - x * s + y * c };
}

export function bounds(body: Pose): Rectangle {
  const c = Math.abs(Math.cos(body.angle)), s = Math.abs(Math.sin(body.angle));
  const width = body.letter.width * c + body.letter.height * s;
  const height = body.letter.height * c + body.letter.width * s;
  return { x: body.x + (body.letter.width - width) / 2, y: body.y + (body.letter.height - height) / 2, width, height };
}

/** Translations of a along a world axis that overlap these two oriented mask strips.
 * Intersecting their four separating-axis intervals keeps holes and thin stems
 * exact; expanding each strip to an AABB would create false ridges on rotation.
 */
interface Axis extends Point { readonly ar: Point; readonly br: Point }
interface Projection { readonly centre: Point; readonly size: Point }

/** Cache trigonometry once per body pair, never per strip pair or sweep axis. */
export function maskSweeps(a: Pose, left: readonly Rectangle[], b: Pose, right: readonly Rectangle[]): {
  horizontal: Interval[]; vertical: Interval[]; intersects: boolean;
} {
  const axes = [a.angle, a.angle + Math.PI / 2, b.angle, b.angle + Math.PI / 2].map(angle => ({
    x: Math.cos(angle), y: Math.sin(angle),
    ar: { x: Math.abs(Math.cos(angle - a.angle)), y: Math.abs(Math.sin(angle - a.angle)) },
    br: { x: Math.abs(Math.cos(angle - b.angle)), y: Math.abs(Math.sin(angle - b.angle)) },
  }));
  const project = (pose: Pose, box: Rectangle): Projection => ({
    centre: toWorld(pose, { x: box.x + box.width / 2, y: box.y + box.height / 2 }),
    size: { x: box.width / 2, y: box.height / 2 },
  });
  const aa = left.map(box => project(a, box)), bb = right.map(box => project(b, box));
  const horizontal: Interval[] = [], vertical: Interval[] = [];
  // Most neighbouring sprite boxes overlap while their actual foil does not.
  // Reject those before constructing and sorting any translation intervals.
  const intersects = aa.some(p => bb.some(q => axes.every(axis => {
    const distance = Math.abs((q.centre.x - p.centre.x) * axis.x + (q.centre.y - p.centre.y) * axis.y);
    const radius = p.size.x * axis.ar.x + p.size.y * axis.ar.y + q.size.x * axis.br.x + q.size.y * axis.br.y;
    return distance < radius - 1e-9;
  })));
  if (!intersects) return { horizontal, vertical, intersects };
  for (const p of aa) for (const q of bb) {
    const x = sweep(p, q, axes, "x"), y = sweep(p, q, axes, "y");
    if (x !== null) horizontal.push(x);
    if (y !== null) vertical.push(y);
  }
  return { horizontal, vertical, intersects };
}

function sweep(a: Projection, b: Projection, axes: readonly Axis[], direction: "x" | "y"): Interval | null {
  let low = -Infinity, high = Infinity;
  for (const axis of axes) {
    const distance = (b.centre.x - a.centre.x) * axis.x + (b.centre.y - a.centre.y) * axis.y;
    const radius = a.size.x * axis.ar.x + a.size.y * axis.ar.y + b.size.x * axis.br.x + b.size.y * axis.br.y;
    const speed = axis[direction];
    if (Math.abs(speed) < 1e-10) {
      if (Math.abs(distance) >= radius - 1e-10) return null;
    } else {
      const start = (distance - radius) / speed, end = (distance + radius) / speed;
      low = Math.max(low, Math.min(start, end));
      high = Math.min(high, Math.max(start, end));
    }
  }
  return low < high ? { low, high } : null;
}
