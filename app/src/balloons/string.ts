import { breeze } from "../breeze.js";
import type { Point } from "./rotation.js";

interface Node { x: number; y: number; px: number; py: number }

interface Link {
  readonly a: Node;
  readonly b: Node;
  readonly lockA: boolean;
  readonly atTail: boolean;
}

export interface RopeGrab { readonly index: number; readonly point: Point }

export interface Spline {
  readonly head: Point;
  readonly curves: readonly { readonly cx: number; readonly cy: number; readonly x: number; readonly y: number }[];
  readonly tail: Point;
  readonly held: boolean;
}

/** Single-source rest length and segment count of the heart balloon rope in stage pixels. */
export const STRING_REST_LENGTH = 236;
export const ROPE_SEGMENTS = 10;
const SEG_LEN = STRING_REST_LENGTH / ROPE_SEGMENTS;
const GRAVITY = 740;
const DAMP_PAR = 0.988;
const DAMP_PERP = 0.984;
const HOLD_BLEND_SECONDS = 0.22;
const ITERATIONS = 16;

function pointSegmentDistance(point: Point, a: Point, b: Point): { readonly dist: number; readonly t: number } {
  const dx = b.x - a.x;
  const dy = b.y - a.y;
  const t = Math.max(0, Math.min(1, ((point.x - a.x) * dx + (point.y - a.y) * dy) / Math.max(1e-6, dx * dx + dy * dy)));
  return { dist: Math.hypot(point.x - (a.x + dx * t), point.y - (a.y + dy * t)), t };
}

/** Multi-node Verlet rope with calm air damping, touch grab, and smooth paw pickup. */
export class BalloonString {
  private readonly head: Node;
  private readonly neck: Node;
  private readonly tail: Node;
  private readonly movable: readonly Node[];
  private readonly lower: readonly Node[];
  private readonly links: readonly Link[];
  private isHeld = false;
  private grabStart: Point;
  private holdElapsed = 0;

  constructor(top: Point, wind = 1) {
    const makeNode = (index: number): Node => {
      const x = top.x + Math.sin(index / ROPE_SEGMENTS * Math.PI * 1.3) * 8 * wind;
      const y = top.y + index * SEG_LEN;
      return { x, y, px: x, py: y };
    };
    this.head = makeNode(0);
    const movable: Node[] = [];
    const lower: Node[] = [];
    const links: Link[] = [];
    let prev = this.head;
    let neck = this.head;
    for (let index = 1; index <= ROPE_SEGMENTS; index++) {
      const node = makeNode(index);
      if (index === 1) neck = node;
      movable.push(node);
      if (index >= Math.floor(ROPE_SEGMENTS / 2)) lower.push(node);
      links.push({ a: prev, b: node, lockA: index === 1, atTail: index === ROPE_SEGMENTS });
      prev = node;
    }
    this.neck = neck;
    this.tail = prev;
    this.movable = movable;
    this.lower = lower;
    this.links = links;
    this.grabStart = { x: this.tail.x, y: this.tail.y };
  }

  /** Current main rope vertices from the heart neck knot (0) to the held paw or free bottom end. */
  points(): readonly Point[] {
    return [this.head, ...this.movable].map(node => ({ x: node.x, y: node.y }));
  }

  /** Current bottom tip of the rope (smoothly blended into the bear's palm while held). */
  tailPoint(): Point {
    return { x: this.tail.x, y: this.tail.y };
  }

  /** Smooth quadratic Bezier segments for canvas rendering. */
  spline(): Spline {
    return {
      head: { x: this.head.x, y: this.head.y },
      curves: this.links.slice(1).map(({ a, b }) => ({
        cx: a.x, cy: a.y, x: (a.x + b.x) / 2, y: (a.y + b.y) / 2,
      })),
      tail: { x: this.tail.x, y: this.tail.y },
      held: this.isHeld,
    };
  }

  /** Return the 1-based movable node index closest to `point` along any rope segment within `radius`, or null. */
  nearestNode(point: Point, radius = 28): number | null {
    let bestIndex: number | null = null;
    let bestDist = radius;
    for (const [linkIdx, { a, b }] of this.links.entries()) {
      const { dist, t } = pointSegmentDistance(point, a, b);
      if (dist <= bestDist) {
        bestDist = dist;
        bestIndex = Math.max(1, linkIdx + (t >= 0.5 ? 1 : 0));
      }
    }
    return bestIndex;
  }

  /** Transfer swipe/cursor brush momentum into nearby rope nodes so swiping across the rope whips it. */
  brush(from: Point, to: Point, radius = 34): boolean {
    const rawDx = to.x - from.x;
    const rawDy = to.y - from.y;
    const rawLen = Math.hypot(rawDx, rawDy);
    if (rawLen <= 0.5) return false;
    const scale = Math.min(38, rawLen) / rawLen;
    const dx = rawDx * scale;
    const dy = rawDy * scale;
    let hit = false;
    for (const [offset, node] of this.movable.entries()) {
      const { dist } = pointSegmentDistance(node, from, to);
      if (dist > radius) continue;
      const falloff = (1 - dist / radius) * ((offset + 1) / ROPE_SEGMENTS);
      node.px -= dx * falloff * 0.28;
      node.py -= dy * falloff * 0.18;
      hit = true;
    }
    return hit;
  }

  /** Normalized pull vector of the top rope segment beneath the balloon neck knot. */
  topPull(): Point {
    const dx = this.neck.x - this.head.x;
    const dy = this.neck.y - this.head.y;
    const len = Math.max(SEG_LEN, Math.hypot(dx, dy));
    return { x: dx / len, y: dy / len };
  }

  /** Advance one fixed physics substep with calm air drag, interactive grab, and smooth paw pickup. */
  step(
    dt: number,
    top: Point,
    elapsed: number,
    held: Point | null,
    grab: RopeGrab | null = null,
    guide: Point | null = null,
    wind = 1,
  ): void {
    const dt2 = dt * dt;
    const wasHeld = this.isHeld;
    this.isHeld = held !== null;
    const pin = this.resolvePin(dt, held, wasHeld);
    const slack = pin === null
      ? 1
      : Math.min(1, Math.max(0, (STRING_REST_LENGTH - Math.hypot(top.x - pin.x, top.y - pin.y)) / (STRING_REST_LENGTH * 0.28)));
    const swayScale = (pin === null ? 1 : 0.06 + 0.45 * slack) * wind;
    const gravity = pin === null ? GRAVITY : GRAVITY * (0.2 + 0.8 * slack);
    const curlAmp = pin === null ? 7 : 0;

    let prevNode: Node = this.head;
    for (const [offset, node] of this.movable.entries()) {
      const index = offset + 1;
      const nextNode = this.movable[offset + 1] ?? node;
      const tdx = nextNode.x - prevNode.x;
      const tdy = nextNode.y - prevNode.y;
      const tlen = Math.max(1e-6, Math.hypot(tdx, tdy));
      const tx = tdx / tlen;
      const ty = tdy / tlen;
      const rawVx = node.x - node.px;
      const rawVy = node.y - node.py;
      const vPar = rawVx * tx + rawVy * ty;
      const vPerpX = rawVx - tx * vPar;
      const vPerpY = rawVy - ty * vPar;
      const perpDrag = DAMP_PERP / (1 + Math.hypot(vPerpX, vPerpY) * 0.045);
      const vx = tx * vPar * DAMP_PAR + vPerpX * perpDrag;
      const vy = ty * vPar * DAMP_PAR + vPerpY * perpDrag;
      node.px = node.x;
      node.py = node.y;
      const gust = breeze(elapsed, index * 0.45);
      const wave = Math.sin(elapsed * 1.3 + index * 0.65) * 14;
      const curl = Math.sin(index / ROPE_SEGMENTS * Math.PI * 1.35) * curlAmp;
      let ax = (gust.x * 16 + wave + curl) * swayScale;
      let ay = gravity + gust.y * 7 * swayScale;
      if (guide !== null && pin === null && index >= ROPE_SEGMENTS - 2) {
        const weight = (index - (ROPE_SEGMENTS - 3)) / 3;
        ax += (guide.x - node.x) * (34 * weight) - (vx / dt) * (11 * weight);
        ay += (guide.y - node.y) * (34 * weight) - (vy / dt) * (11 * weight);
      }
      node.x += vx + ax * dt2;
      node.y += vy + ay * dt2;
      prevNode = node;
    }

    const grabNode = this.resolveGrabNode(grab, pin !== null);
    for (let pass = 0; pass < ITERATIONS; pass++) {
      this.head.x = top.x;
      this.head.y = top.y;
      if (pin !== null) { this.tail.x = pin.x; this.tail.y = pin.y; }
      if (grab !== null && grabNode !== null) { grabNode.x = grab.point.x; grabNode.y = grab.point.y; }
      for (const { a, b, lockA, atTail } of this.links) {
        const dx = b.x - a.x;
        const dy = b.y - a.y;
        const distance = Math.hypot(dx, dy);
        if (distance <= SEG_LEN) continue;
        const diff = (distance - SEG_LEN) / distance;
        const pinnedA = lockA || a === grabNode;
        const pinnedB = (pin !== null && atTail) || b === grabNode;
        const weightA = pinnedA ? 0 : pinnedB ? 1 : 0.5;
        const weightB = pinnedB ? 0 : pinnedA ? 1 : 0.5;
        a.x += dx * diff * weightA;
        a.y += dy * diff * weightA;
        b.x -= dx * diff * weightB;
        b.y -= dy * diff * weightB;
      }
    }
    this.head.x = top.x;
    this.head.y = top.y;
    if (pin !== null) {
      this.tail.x = pin.x;
      this.tail.y = pin.y;
      this.tail.px = pin.x;
      this.tail.py = pin.y;
    }
    if (grab !== null && grabNode !== null) { grabNode.x = grab.point.x; grabNode.y = grab.point.y; }
  }

  /** Whether the dangling lower string passes within reach of the walking bear's grip space. */
  reachableFrom(bearX: number, pawY: number, reachX = 76, reachY = 85): boolean {
    return this.lower.some(node => Math.abs(node.x - bearX) <= reachX && Math.abs(node.y - pawY) <= reachY);
  }

  private resolvePin(dt: number, held: Point | null, wasHeld: boolean): Point | null {
    if (held === null) {
      this.holdElapsed = 0;
      return null;
    }
    if (!wasHeld) {
      this.grabStart = { x: this.tail.x, y: this.tail.y };
      this.holdElapsed = 0;
      return this.grabStart;
    }
    this.holdElapsed = Math.min(HOLD_BLEND_SECONDS, this.holdElapsed + dt);
    const t = this.holdElapsed / HOLD_BLEND_SECONDS;
    const ease = t * t * (3 - 2 * t);
    return ease >= 1
      ? held
      : {
          x: this.grabStart.x + (held.x - this.grabStart.x) * ease,
          y: this.grabStart.y + (held.y - this.grabStart.y) * ease,
        };
  }

  private resolveGrabNode(grab: RopeGrab | null, carried: boolean): Node | null {
    if (grab === null) return null;
    const clamped = carried ? Math.min(grab.index, ROPE_SEGMENTS - 1) : grab.index;
    const target = Math.max(1, Math.min(ROPE_SEGMENTS, clamped));
    let found: Node | null = null;
    for (const [offset, node] of this.movable.entries()) {
      if (offset + 1 === target) found = node;
    }
    return found;
  }
}
