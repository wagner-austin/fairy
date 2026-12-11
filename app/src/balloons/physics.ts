import type { BalloonManifest, Letter, Rectangle } from "./manifest.js";
import { breeze } from "../breeze.js";
import { bounds, maskSweeps, toLocal } from "./rotation.js";
import type { Interval } from "./rotation.js";

export interface Point { readonly x: number; readonly y: number }
export interface Body {
  readonly letter: Letter;
  x: number; y: number; vx: number; vy: number; angle: number; spin: number;
}
interface Contact { readonly x: number; readonly y: number; readonly depth: number }
const STEP = 1 / 120;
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

function letterContact(a: Body, b: Body): Contact | null {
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

function fingerContact(point: Point, body: Body): Contact | null {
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

/** Fixed-step rigid foil bodies with a soft upright tether; sprites never stretch. */
export class BalloonWorld {
  readonly bodies: readonly Body[];
  private owed = 0;
  private elapsed = 0;
  private readonly fingers = new Map<number, Point>();

  constructor(readonly manifest: BalloonManifest, private readonly wind = 0) {
    this.bodies = manifest.letters.map(letter => ({ letter, x: letter.x, y: letter.y, vx: 0, vy: 0, angle: 0, spin: 0 }));
  }

  hit(point: Point): boolean { return this.bodies.some(body => fingerContact(point, body) !== null); }

  pointer(id: number, point: Point): void {
    const held = this.fingers.get(id);
    const previous = held ?? point;
    const distance = Math.hypot(point.x - previous.x, point.y - previous.y);
    const steps = Math.max(1, Math.ceil(distance / 12));
    for (let i = 1; i <= steps; i++) {
      this.push({ x: previous.x + (point.x - previous.x) * i / steps,
        y: previous.y + (point.y - previous.y) * i / steps }, held === undefined ? 0.6 : distance / steps / 50,
      { x: (point.x - previous.x) / Math.max(1, distance), y: (point.y - previous.y) / Math.max(1, distance) });
    }
    this.fingers.set(id, point);
  }

  release(id: number): void { this.fingers.delete(id); }
  releaseAll(): void { this.fingers.clear(); }

  advance(seconds: number): void {
    this.owed += Math.min(Math.max(seconds, 0), 0.1);
    while (this.owed + 1e-12 >= STEP) {
      this.owed -= STEP;
      this.elapsed += STEP;
      for (const point of this.fingers.values()) this.push(point, STEP * 3.6);
      for (const [index, body] of this.bodies.entries()) {
        const dx = body.letter.x - body.x;
        const dy = body.letter.y - body.y;
        // A progressively stronger tether permits drifting but resists swapping
        // slots in the suspended banner. It never snaps a body to a position.
        const spring = 0.8 + 6 * (Math.hypot(dx, dy) / 65) ** 4;
        const gust = breeze(this.elapsed, index * 1.3);
        body.vx += (dx * spring - body.vx * 1.8 + gust.x * this.wind) * STEP;
        body.vy += (dy * spring - body.vy * 1.8 + gust.y * this.wind) * STEP;
        body.spin += (-body.angle * 5 - body.spin * 2.8 + gust.x * this.wind * 0.025) * STEP;
        body.angle = Math.max(-0.12, Math.min(0.12, body.angle + body.spin * STEP));
        this.limitSpeed(body);
        body.x += body.vx * STEP;
        body.y += body.vy * STEP;
      }
      this.contacts();
      for (const body of this.bodies) {
        const box = bounds(body);
        body.x += Math.max(0, -box.x) - Math.max(0, box.x + box.width - this.manifest.stageWidth);
        body.y += Math.max(0, -box.y) - Math.max(0, box.y + box.height - this.manifest.stageHeight);
      }
    }
  }

  private push(point: Point, strength: number, motion: Point = { x: 0, y: 0 }): void {
    for (const body of this.bodies) {
      const contact = fingerContact(point, body);
      if (contact === null) continue;
      const impulse = Math.min(70, contact.depth) * strength;
      body.vx += (contact.x + motion.x * 0.8) * impulse;
      body.vy += (contact.y + motion.y * 0.8) * impulse;
      const rx = point.x - body.x - body.letter.width / 2, ry = point.y - body.y - body.letter.height / 2;
      const torque = (rx * (contact.y + motion.y * 0.8) - ry * (contact.x + motion.x * 0.8)) * impulse;
      body.spin = Math.max(-0.6, Math.min(0.6, body.spin + torque * 6 / (body.letter.width ** 2 + body.letter.height ** 2)));
      this.limitSpeed(body);
    }
  }

  private limitSpeed(body: Body): void {
    const scale = Math.min(1, 140 / Math.max(1, Math.hypot(body.vx, body.vy)));
    body.vx *= scale; body.vy *= scale;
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
