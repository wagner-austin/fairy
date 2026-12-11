import { breeze } from "../breeze.js";
import type { Point } from "./rotation.js";

interface Node { x: number; y: number; px: number; py: number }

interface Link {
  readonly a: Node;
  readonly b: Node;
  readonly lockA: boolean;
  readonly atTail: boolean;
}

interface Sample { readonly x: number; readonly y: number; readonly tx: number; readonly ty: number; readonly s: number }

export interface RopeGrab { readonly index: number; readonly point: Point }

export interface Spline {
  readonly head: Point;
  readonly curves: readonly { readonly cx: number; readonly cy: number; readonly x: number; readonly y: number }[];
  readonly tail: Point;
  readonly held: boolean;
  readonly dangle: readonly Point[];
}

/** Single-source rest length and segment count of the heart balloon rope in stage pixels. */
export const STRING_REST_LENGTH = 262;
export const ROPE_SEGMENTS = 10;
const SEG_LEN = STRING_REST_LENGTH / ROPE_SEGMENTS;
const TAIL_SEGMENTS = 3;
const TAIL_SEG_LEN = 11;
const GRAVITY = 880;
const TAIL_GRAVITY = 1040;
const DAMP_PAR = 0.9985;
const DAMP_PERP = 0.9945;
const ITERATIONS = 16;
const TAIL_ITERATIONS = 8;

function pointSegmentDistance(point: Point, a: Point, b: Point): { readonly dist: number; readonly t: number } {
  const dx = b.x - a.x;
  const dy = b.y - a.y;
  const t = Math.max(0, Math.min(1, ((point.x - a.x) * dx + (point.y - a.y) * dy) / Math.max(1e-6, dx * dx + dy * dy)));
  return { dist: Math.hypot(point.x - (a.x + dx * t), point.y - (a.y + dy * t)), t };
}

/** Multi-node Verlet rope with touch grab, tension-aware slack, paw clasp, and live dangling tail. */
export class BalloonString {
  private readonly head: Node;
  private readonly neck: Node;
  private readonly tail: Node;
  private readonly movable: readonly Node[];
  private readonly lower: readonly Node[];
  private readonly links: readonly Link[];
  private readonly dangle: readonly Node[];
  private readonly dangleLinks: readonly { readonly a: Node; readonly b: Node; readonly lockA: boolean }[];
  private isHeld = false;

  constructor(top: Point, wind = 1) {
    const makeNode = (index: number): Node => {
      const x = top.x + Math.sin(index / ROPE_SEGMENTS * Math.PI * 1.3) * 10 * wind;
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

    const dangle: Node[] = [];
    const dangleLinks: { readonly a: Node; readonly b: Node; readonly lockA: boolean }[] = [];
    let dPrev = this.tail;
    for (let index = 1; index <= TAIL_SEGMENTS; index++) {
      const node: Node = { x: this.tail.x, y: this.tail.y, px: this.tail.x, py: this.tail.y };
      dangle.push(node);
      dangleLinks.push({ a: dPrev, b: node, lockA: index === 1 });
      dPrev = node;
    }
    this.dangle = dangle;
    this.dangleLinks = dangleLinks;
  }

  /** Current main rope vertices from the heart neck knot (0) to the held paw or free bottom end. */
  points(): readonly Point[] {
    return [this.head, ...this.movable].map(node => ({ x: node.x, y: node.y }));
  }

  /** Live dangling tail vertices hanging below the bear's paw grip while held. */
  danglePoints(): readonly Point[] {
    return this.isHeld ? this.dangle.map(node => ({ x: node.x, y: node.y })) : [];
  }

  /** Smooth quadratic Bezier segments for canvas rendering, including live paw tail when held. */
  spline(): Spline {
    return {
      head: { x: this.head.x, y: this.head.y },
      curves: this.links.slice(1).map(({ a, b }) => ({
        cx: a.x, cy: a.y, x: (a.x + b.x) / 2, y: (a.y + b.y) / 2,
      })),
      tail: { x: this.tail.x, y: this.tail.y },
      held: this.isHeld,
      dangle: this.danglePoints(),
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
      node.px -= dx * falloff * 0.38;
      node.py -= dy * falloff * 0.24;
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

  /** Advance one fixed physics substep with continuous-time air drag, interactive grab, paw guide, and dangling tail. */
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
    const slack = held === null
      ? 1
      : Math.min(1, Math.max(0, (STRING_REST_LENGTH - Math.hypot(top.x - held.x, top.y - held.y)) / (STRING_REST_LENGTH * 0.28)));
    const swayScale = (held === null ? 1 : 0.08 + 0.65 * slack) * wind;
    const gravity = held === null ? GRAVITY : GRAVITY * (0.25 + 0.75 * slack);
    const curlAmp = held === null ? 10 : 0;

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
      const perpDrag = DAMP_PERP / (1 + Math.hypot(vPerpX, vPerpY) * 0.015);
      const vx = tx * vPar * DAMP_PAR + vPerpX * perpDrag;
      const vy = ty * vPar * DAMP_PAR + vPerpY * perpDrag;
      node.px = node.x;
      node.py = node.y;
      const gust = breeze(elapsed, index * 0.45);
      const wave = Math.sin(elapsed * 1.45 + index * 0.65) * 28;
      const curl = Math.sin(index / ROPE_SEGMENTS * Math.PI * 1.35) * curlAmp;
      let ax = (gust.x * 24 + wave + curl) * swayScale;
      let ay = gravity + gust.y * 10 * swayScale;
      if (guide !== null && held === null && index >= ROPE_SEGMENTS - 2) {
        ax += (guide.x - node.x) * 44;
        ay += (guide.y - node.y) * 44;
      }
      node.x += vx + ax * dt2;
      node.y += vy + ay * dt2;
      prevNode = node;
    }

    const grabNode = this.resolveGrabNode(grab, held !== null);
    for (let pass = 0; pass < ITERATIONS; pass++) {
      this.head.x = top.x;
      this.head.y = top.y;
      if (held !== null) { this.tail.x = held.x; this.tail.y = held.y; }
      if (grab !== null && grabNode !== null) { grabNode.x = grab.point.x; grabNode.y = grab.point.y; }
      for (const { a, b, lockA, atTail } of this.links) {
        const dx = b.x - a.x;
        const dy = b.y - a.y;
        const distance = Math.hypot(dx, dy);
        if (distance <= SEG_LEN) continue;
        const diff = (distance - SEG_LEN) / distance;
        const pinnedA = lockA || a === grabNode;
        const pinnedB = (held !== null && atTail) || b === grabNode;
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
    if (held !== null) { this.tail.x = held.x; this.tail.y = held.y; }
    if (grab !== null && grabNode !== null) { grabNode.x = grab.point.x; grabNode.y = grab.point.y; }

    this.stepDangle(dt2, elapsed, held, wasHeld);
  }

  /** Whether the dangling lower string passes within reach of the walking bear's grip space. */
  reachableFrom(bearX: number, pawY: number, reachX = 76, reachY = 85): boolean {
    return this.lower.some(node => Math.abs(node.x - bearX) <= reachX && Math.abs(node.y - pawY) <= reachY);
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

  private stepDangle(dt2: number, elapsed: number, held: Point | null, wasHeld: boolean): void {
    if (held === null) {
      for (const node of this.dangle) {
        node.x = this.tail.x;
        node.y = this.tail.y;
        node.px = this.tail.x;
        node.py = this.tail.y;
      }
      return;
    }
    if (!wasHeld) {
      for (const [offset, node] of this.dangle.entries()) {
        const y = held.y + (offset + 1) * TAIL_SEG_LEN;
        node.x = held.x;
        node.y = y;
        node.px = held.x;
        node.py = y;
      }
      return;
    }
    let prev = this.tail;
    for (const [offset, node] of this.dangle.entries()) {
      const next = this.dangle[offset + 1] ?? node;
      const tdx = next.x - prev.x;
      const tdy = next.y - prev.y;
      const tlen = Math.max(1e-6, Math.hypot(tdx, tdy));
      const tx = tdx / tlen;
      const ty = tdy / tlen;
      const rawVx = node.x - node.px;
      const rawVy = node.y - node.py;
      const vPar = rawVx * tx + rawVy * ty;
      const vPerpX = rawVx - tx * vPar;
      const vPerpY = rawVy - ty * vPar;
      const perpDrag = 0.984 / (1 + Math.hypot(vPerpX, vPerpY) * 0.04);
      const vx = tx * vPar * 0.994 + vPerpX * perpDrag;
      const vy = ty * vPar * 0.994 + vPerpY * perpDrag;
      node.px = node.x;
      node.py = node.y;
      const gust = breeze(elapsed, 6 + offset * 0.8);
      node.x += vx + (gust.x * 32 + Math.sin(elapsed * 2.2 + offset) * 12) * dt2;
      node.y += vy + (TAIL_GRAVITY + gust.y * 10) * dt2;
      prev = node;
    }
    for (let pass = 0; pass < TAIL_ITERATIONS; pass++) {
      for (const { a, b, lockA } of this.dangleLinks) {
        const dx = b.x - a.x;
        const dy = b.y - a.y;
        const distance = Math.max(1e-6, Math.hypot(dx, dy));
        const diff = (distance - TAIL_SEG_LEN) / distance;
        const weightA = lockA ? 0 : 0.5;
        const weightB = lockA ? 1 : 0.5;
        a.x += dx * diff * weightA;
        a.y += dy * diff * weightA;
        b.x -= dx * diff * weightB;
        b.y = Math.max(a.y + TAIL_SEG_LEN * 0.35, b.y - dy * diff * weightB);
      }
    }
  }
}

interface SampledPath {
  readonly first: Sample;
  readonly last: Sample;
  readonly samples: readonly Sample[];
}

function toSamples(start: Point, raw: readonly Point[]): SampledPath {
  const samples: Sample[] = [];
  let arc = 0;
  let before = start;
  let first: Sample = { x: start.x, y: start.y, tx: 0, ty: 1, s: 0 };
  let last: Sample = first;
  for (const [index, pt] of raw.entries()) {
    if (index > 0) arc += Math.hypot(pt.x - before.x, pt.y - before.y);
    const after = raw[index + 1] ?? pt;
    const dx = after.x - before.x;
    const dy = after.y - before.y;
    const len = Math.max(1e-6, Math.hypot(dx, dy));
    const sample: Sample = { x: pt.x, y: pt.y, tx: dx / len, ty: dy / len, s: arc };
    if (index === 0) first = sample;
    last = sample;
    samples.push(sample);
    before = pt;
  }
  return { first, last, samples };
}

function sampleMainSpline(spline: Spline): SampledPath {
  const raw: Point[] = [spline.head];
  let prev = spline.head;
  for (const curve of spline.curves) {
    for (let step = 1; step <= 4; step++) {
      const t = step / 4;
      const u = 1 - t;
      raw.push({
        x: u * u * prev.x + 2 * u * t * curve.cx + t * t * curve.x,
        y: u * u * prev.y + 2 * u * t * curve.cy + t * t * curve.y,
      });
    }
    prev = { x: curve.x, y: curve.y };
  }
  raw.push(spline.tail);
  return toSamples(spline.head, raw);
}

function sampleTail(start: Point, dangle: readonly Point[]): SampledPath {
  const raw: Point[] = [start];
  let prev = start;
  for (const [index, pt] of dangle.entries()) {
    const next = dangle[index + 1];
    const target = next === undefined ? pt : { x: (pt.x + next.x) / 2, y: (pt.y + next.y) / 2 };
    for (let step = 1; step <= 4; step++) {
      const t = step / 4;
      const u = 1 - t;
      raw.push({
        x: u * u * prev.x + 2 * u * t * pt.x + t * t * target.x,
        y: u * u * prev.y + 2 * u * t * pt.y + t * t * target.y,
      });
    }
    prev = target;
  }
  return toSamples(start, raw);
}

function strokeOffset(ctx: CanvasRenderingContext2D, samples: readonly Sample[], ox: number, oy: number): void {
  ctx.beginPath();
  for (const [index, pt] of samples.entries()) {
    if (index === 0) ctx.moveTo(pt.x + ox, pt.y + oy);
    else ctx.lineTo(pt.x + ox, pt.y + oy);
  }
  ctx.stroke();
}

function drawRopeBody(ctx: CanvasRenderingContext2D, samples: readonly Sample[]): void {
  // Grounded soft drop shadow + contact shadow lifting the rope off the watercolor background.
  ctx.strokeStyle = "rgba(22, 16, 10, 0.24)";
  ctx.lineWidth = 3.6;
  strokeOffset(ctx, samples, 2.1, 2.5);
  ctx.strokeStyle = "rgba(26, 18, 12, 0.34)";
  ctx.lineWidth = 2.55;
  strokeOffset(ctx, samples, 0.95, 1.25);

  // Cylindrical shaded underside, warm twisted flax core, and crisp upper-left sunlight catch.
  ctx.strokeStyle = "rgba(74, 52, 34, 0.94)";
  ctx.lineWidth = 2.55;
  strokeOffset(ctx, samples, 0.48, 0.52);
  ctx.strokeStyle = "rgba(212, 188, 152, 0.99)";
  ctx.lineWidth = 2.2;
  strokeOffset(ctx, samples, 0, 0);
  ctx.strokeStyle = "rgba(255, 250, 234, 0.90)";
  ctx.lineWidth = 0.9;
  strokeOffset(ctx, samples, -0.55, -0.55);

  // Readable 2-ply twisted diagonal cotton strands + sunlit micro-fibers.
  let nextTwist = 3.4;
  let twistIndex = 0;
  for (const pt of samples) {
    if (pt.s < nextTwist) continue;
    const nx = -pt.ty;
    const ny = pt.tx;
    const dark = twistIndex % 2 === 0;
    ctx.strokeStyle = dark ? "rgba(74, 52, 34, 0.48)" : "rgba(255, 248, 228, 0.72)";
    ctx.lineWidth = dark ? 0.85 : 0.82;
    ctx.beginPath();
    ctx.moveTo(pt.x - nx * 1.12 - pt.tx * 1.15, pt.y - ny * 1.12 - pt.ty * 1.15);
    ctx.lineTo(pt.x + nx * 1.12 + pt.tx * 1.15, pt.y + ny * 1.12 + pt.ty * 1.15);
    ctx.stroke();

    if (twistIndex % 3 === 0) {
      const side = Math.sin(twistIndex * 12.9898) >= 0 ? 1 : -1;
      const wispLen = 2.3 + Math.abs(Math.sin(twistIndex * 4.13)) * 1.6;
      ctx.strokeStyle = "rgba(248, 236, 212, 0.44)";
      ctx.lineWidth = 0.5;
      ctx.beginPath();
      ctx.moveTo(pt.x + nx * side * 0.95, pt.y + ny * side * 0.95);
      ctx.lineTo(pt.x + nx * side * wispLen + pt.tx * 1.3, pt.y + ny * side * wispLen + pt.ty * 1.3);
      ctx.stroke();
    }
    nextTwist = pt.s + 4.2;
    twistIndex += 1;
  }
}

/** Draw the metallic foil neck tab and cinched cotton twine collar knot directly over the balloon tip. */
export function drawNeckTie(ctx: CanvasRenderingContext2D, rope: BalloonString): void {
  const top = sampleMainSpline(rope.spline()).first;
  const nx = -top.ty;
  const ny = top.tx;
  const angle = Math.atan2(ny, nx);
  ctx.save();
  ctx.lineCap = "round";
  ctx.lineJoin = "round";

  // Crimped ruby-magenta metallic foil inflation neck tab emerging cleanly from the heart tip.
  ctx.fillStyle = "rgba(104, 10, 44, 0.98)";
  ctx.beginPath();
  ctx.moveTo(top.x - nx * 2.5 - top.tx * 2.2, top.y - ny * 2.5 - top.ty * 2.2);
  ctx.lineTo(top.x + nx * 2.5 - top.tx * 2.2, top.y + ny * 2.5 - top.ty * 2.2);
  ctx.lineTo(top.x + nx * 1.9 + top.tx * 3.8, top.y + ny * 1.9 + top.ty * 3.8);
  ctx.lineTo(top.x - nx * 1.9 + top.tx * 3.8, top.y - ny * 1.9 + top.ty * 3.8);
  ctx.closePath();
  ctx.fill();
  ctx.fillStyle = "rgba(218, 42, 92, 0.86)";
  ctx.beginPath();
  ctx.moveTo(top.x - nx * 1.4 - top.tx * 1.6, top.y - ny * 1.4 - top.ty * 1.6);
  ctx.lineTo(top.x + nx * 0.6 - top.tx * 1.6, top.y + ny * 0.6 - top.ty * 1.6);
  ctx.lineTo(top.x + nx * 0.3 + top.tx * 3.1, top.y + ny * 0.3 + top.ty * 3.1);
  ctx.lineTo(top.x - nx * 1.2 + top.tx * 3.1, top.y - ny * 1.2 + top.ty * 3.1);
  ctx.closePath();
  ctx.fill();

  // Two short knotted cotton bow ends hanging out from the cinched collar.
  const ky = top.y + top.ty * 1.2;
  const kx = top.x + top.tx * 1.2;
  ctx.lineWidth = 1.25;
  ctx.strokeStyle = "rgba(68, 46, 28, 0.55)";
  for (const side of [-1, 1]) {
    ctx.beginPath();
    ctx.moveTo(kx + nx * side * 1.5 + 0.5, ky + ny * side * 1.5 + 0.7);
    ctx.quadraticCurveTo(
      kx + nx * side * 5.2 + top.tx * 2.8 + 0.5,
      ky + ny * side * 5.2 + top.ty * 2.8 + 0.7,
      kx + nx * side * 6.8 + top.tx * 7.2 + 0.5,
      ky + ny * side * 6.8 + top.ty * 7.2 + 0.7,
    );
    ctx.stroke();
  }
  ctx.lineWidth = 1.15;
  ctx.strokeStyle = "rgba(212, 188, 152, 0.96)";
  for (const side of [-1, 1]) {
    ctx.beginPath();
    ctx.moveTo(kx + nx * side * 1.5, ky + ny * side * 1.5);
    ctx.quadraticCurveTo(
      kx + nx * side * 5.2 + top.tx * 2.8,
      ky + ny * side * 5.2 + top.ty * 2.8,
      kx + nx * side * 6.8 + top.tx * 7.2,
      ky + ny * side * 6.8 + top.ty * 7.2,
    );
    ctx.stroke();
  }

  // Tightly cinched 3D braided twine collar wrapped right around the foil neck tab.
  ctx.fillStyle = "rgba(62, 42, 24, 0.96)";
  ctx.beginPath();
  ctx.ellipse(kx + 0.5, ky + 0.7, 3.6, 2.1, angle, 0, Math.PI * 2);
  ctx.fill();
  ctx.fillStyle = "rgba(216, 192, 156, 0.99)";
  ctx.beginPath();
  ctx.ellipse(kx, ky, 3.3, 1.9, angle, 0, Math.PI * 2);
  ctx.fill();
  ctx.strokeStyle = "rgba(74, 52, 34, 0.65)";
  ctx.lineWidth = 0.8;
  ctx.beginPath();
  ctx.moveTo(kx - nx * 1.4 - top.tx * 1.3, ky - ny * 1.4 - top.ty * 1.3);
  ctx.lineTo(kx + nx * 1.4 + top.tx * 1.3, ky + ny * 1.4 + top.ty * 1.3);
  ctx.stroke();
  ctx.fillStyle = "rgba(255, 250, 234, 0.92)";
  ctx.beginPath();
  ctx.arc(kx - 0.8, ky - 0.55, 0.9, 0, Math.PI * 2);
  ctx.fill();
  ctx.restore();
}

function drawPawClasp(ctx: CanvasRenderingContext2D, grip: Sample): void {
  const nx = -grip.ty;
  const ny = grip.tx;
  // Soft warm fur-pinch shadow + subtle plush fur tuck grounding the rope into the bear's paw grip.
  const shadow = ctx.createRadialGradient(grip.x, grip.y, 0.5, grip.x, grip.y, 7.5);
  shadow.addColorStop(0, "rgba(64, 36, 18, 0.56)");
  shadow.addColorStop(0.55, "rgba(86, 50, 26, 0.28)");
  shadow.addColorStop(1, "rgba(86, 50, 26, 0)");
  ctx.fillStyle = shadow;
  ctx.beginPath();
  ctx.arc(grip.x, grip.y, 7.5, 0, Math.PI * 2);
  ctx.fill();

  ctx.strokeStyle = "rgba(156, 108, 72, 0.68)";
  ctx.lineWidth = 2.4;
  ctx.beginPath();
  ctx.moveTo(grip.x - nx * 2.1, grip.y - ny * 2.1);
  ctx.lineTo(grip.x + nx * 2.1, grip.y + ny * 2.1);
  ctx.stroke();
}

function drawStopperKnot(ctx: CanvasRenderingContext2D, end: Sample): void {
  const nx = -end.ty;
  const ny = end.tx;
  // Small tied stopper knot + delicate splayed cotton fibers at the free rope tip.
  ctx.strokeStyle = "rgba(196, 172, 138, 0.85)";
  ctx.lineWidth = 0.75;
  for (const spread of [-1.8, 0, 1.8]) {
    ctx.beginPath();
    ctx.moveTo(end.x, end.y);
    ctx.lineTo(end.x + end.tx * 4.5 + nx * spread, end.y + end.ty * 4.5 + ny * spread);
    ctx.stroke();
  }
  ctx.fillStyle = "rgba(68, 46, 28, 0.92)";
  ctx.beginPath();
  ctx.arc(end.x + 0.5, end.y + 0.6, 2.3, 0, Math.PI * 2);
  ctx.fill();
  ctx.fillStyle = "rgba(214, 190, 156, 0.98)";
  ctx.beginPath();
  ctx.arc(end.x, end.y, 2.0, 0, Math.PI * 2);
  ctx.fill();
  ctx.fillStyle = "rgba(255, 250, 234, 0.85)";
  ctx.beginPath();
  ctx.arc(end.x - 0.55, end.y - 0.55, 0.65, 0, Math.PI * 2);
  ctx.fill();
}

/** Draw tangible 3D twisted natural cotton rope with shadow depth, neck knot, paw clasp, and live dangling tail. */
export function drawString(ctx: CanvasRenderingContext2D, rope: BalloonString): void {
  const spline = rope.spline();
  const main = sampleMainSpline(spline);
  ctx.save();
  ctx.lineCap = "round";
  ctx.lineJoin = "round";

  drawRopeBody(ctx, main.samples);
  if (spline.held) {
    const tail = sampleTail(spline.tail, spline.dangle);
    drawRopeBody(ctx, tail.samples);
    drawPawClasp(ctx, main.last);
    drawStopperKnot(ctx, tail.last);
  } else {
    drawStopperKnot(ctx, main.last);
  }
  ctx.restore();
}
