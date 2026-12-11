import type { BalloonManifest, Letter, Rectangle } from "./manifest.js";

export interface Point { readonly x: number; readonly y: number }
export interface Body {
  readonly letter: Letter;
  x: number; y: number; vx: number; vy: number;
}
interface Contact { readonly x: number; readonly y: number; readonly depth: number }
const STEP = 1 / 120;
const FINGER_RADIUS = 32;

function worldBox(body: Body, box: Rectangle): Rectangle {
  return { x: body.x + box.x, y: body.y + box.y, width: box.width, height: box.height };
}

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

function letterContact(a: Body, b: Body): Contact | null {
  if (rectangleContact({ ...a.letter, x: a.x, y: a.y }, { ...b.letter, x: b.x, y: b.y }) === null) return null;
  const horizontal: Interval[] = [];
  const vertical: Interval[] = [];
  let intersects = false;
  for (const left of a.letter.colliders) {
    const ax = a.x + left.x; const ay = a.y + left.y;
    for (const right of b.letter.colliders) {
      const bx = b.x + right.x; const by = b.y + right.y;
      const xOverlap = ax < bx + right.width && ax + left.width > bx;
      const yOverlap = ay < by + right.height && ay + left.height > by;
      if (yOverlap) horizontal.push({ low: bx - ax - left.width, high: bx + right.width - ax });
      if (xOverlap) vertical.push({ low: by - ay - left.height, high: by + right.height - ay });
      if (xOverlap && yOverlap) intersects = true;
    }
  }
  if (!intersects) return null;
  const x = escapeDistance(horizontal);
  const y = escapeDistance(vertical);
  return Math.abs(x) < Math.abs(y)
    ? { x: -Math.sign(x), y: 0, depth: Math.abs(x) }
    : { x: 0, y: -Math.sign(y), depth: Math.abs(y) };
}

interface Interval { readonly low: number; readonly high: number }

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

function circleContact(point: Point, box: Rectangle): Contact | null {
  const x = Math.max(box.x, Math.min(point.x, box.x + box.width));
  const y = Math.max(box.y, Math.min(point.y, box.y + box.height));
  const dx = x - point.x;
  const dy = y - point.y;
  const distance = Math.hypot(dx, dy);
  if (distance >= FINGER_RADIUS) return null;
  if (distance > 0) return { x: dx / distance, y: dy / distance, depth: FINGER_RADIUS - distance };
  // Inside the foil: eject along the nearest edge, away from the finger.
  const sides = [
    { x: 1, y: 0, depth: point.x - box.x + FINGER_RADIUS },
    { x: -1, y: 0, depth: box.x + box.width - point.x + FINGER_RADIUS },
    { x: 0, y: 1, depth: point.y - box.y + FINGER_RADIUS },
    { x: 0, y: -1, depth: box.y + box.height - point.y + FINGER_RADIUS },
  ];
  return sides.reduce((best, side) => side.depth < best.depth ? side : best);
}

/** Fixed-step, translational foil bodies: no sprite warping or per-frame scaling. */
export class BalloonWorld {
  readonly bodies: readonly Body[];
  private owed = 0;
  private readonly fingers = new Map<number, Point>();

  constructor(readonly manifest: BalloonManifest) {
    this.bodies = manifest.letters.map(letter => ({ letter, x: letter.x, y: letter.y, vx: 0, vy: 0 }));
  }

  pointer(id: number, point: Point): void {
    const previous = this.fingers.get(id) ?? point;
    const distance = Math.hypot(point.x - previous.x, point.y - previous.y);
    const steps = Math.max(1, Math.ceil(distance / 12));
    for (let i = 1; i <= steps; i++) {
      this.push({ x: previous.x + (point.x - previous.x) * i / steps,
        y: previous.y + (point.y - previous.y) * i / steps });
      this.contacts();
    }
    this.fingers.set(id, point);
  }

  release(id: number): void { this.fingers.delete(id); }
  releaseAll(): void { this.fingers.clear(); }

  advance(seconds: number): void {
    this.owed += Math.min(Math.max(seconds, 0), 0.1);
    while (this.owed + 1e-12 >= STEP) {
      this.owed -= STEP;
      for (const body of this.bodies) {
        const dx = body.letter.x - body.x;
        const dy = body.letter.y - body.y;
        body.vx += (dx * 2 - body.vx * 2.8) * STEP;
        body.vy += (dy * 2 - body.vy * 2.8) * STEP;
        body.x += body.vx * STEP;
        body.y += body.vy * STEP;
      }
      for (const point of this.fingers.values()) this.push(point);
      this.contacts();
      for (const body of this.bodies) {
        body.x = Math.max(0, Math.min(body.x, this.manifest.stageWidth - body.letter.width));
        body.y = Math.max(0, Math.min(body.y, this.manifest.stageHeight - body.letter.height));
      }
    }
  }

  private push(point: Point): void {
    for (const body of this.bodies) {
      let deepest: Contact | null = null;
      for (const box of body.letter.colliders) {
        const contact = circleContact(point, worldBox(body, box));
        if (contact !== null && (deepest === null || contact.depth > deepest.depth)) deepest = contact;
      }
      if (deepest === null) continue;
      body.x += deepest.x * deepest.depth;
      body.y += deepest.y * deepest.depth;
      const impulse = Math.min(180, deepest.depth * 8);
      body.vx = Math.max(-600, Math.min(600, body.vx + deepest.x * impulse));
      body.vy = Math.max(-600, Math.min(600, body.vy + deepest.y * impulse));
    }
  }

  private contacts(): void {
    for (let pass = 0; pass < 4; pass++) {
      let resolved = false;
      for (const [index, a] of this.bodies.entries()) for (const b of this.bodies.slice(index + 1)) {
        const contact = letterContact(a, b);
        if (contact === null || contact.depth < 1e-6) continue;
        resolved = true;
        const { x, y, depth } = contact;
        a.x -= x * depth / 2; a.y -= y * depth / 2;
        b.x += x * depth / 2; b.y += y * depth / 2;
        // When home lies through another letter, slide the pair around contact.
        // Opposing tangents preserve momentum and stop once the path is clear.
        const homeClosing = (a.letter.x - a.x - b.letter.x + b.x) * x
          + (a.letter.y - a.y - b.letter.y + b.y) * y;
        const slide = Math.max(0, Math.min(240, homeClosing * 8)) * STEP;
        a.vx -= y * slide; a.vy += x * slide;
        b.vx += y * slide; b.vy -= x * slide;
        const closing = (b.vx - a.vx) * x + (b.vy - a.vy) * y;
        if (closing < 0) {
          const impulse = -closing * 0.65;
          a.vx -= impulse * x; a.vy -= impulse * y;
          b.vx += impulse * x; b.vy += impulse * y;
        }
      }
      if (!resolved) break;
    }
  }
}
