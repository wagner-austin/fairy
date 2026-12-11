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

export interface Spline {
  readonly head: Point;
  readonly curves: readonly { readonly cx: number; readonly cy: number; readonly x: number; readonly y: number }[];
  readonly tail: Point;
}

/** Single-source rest length of the heart balloon twine in stage pixels. */
export const STRING_REST_LENGTH = 208;
const SEGMENTS = 10;
const SEG_LEN = STRING_REST_LENGTH / SEGMENTS;
const GRAVITY = 520;
const DAMP_PAR = 0.96;
const DAMP_PERP = 0.86;
const ITERATIONS = 16;

/** Multi-node Verlet twine with tension-aware slack, gravity, breeze sway, and optional paw pin. */
export class BalloonString {
  private readonly head: Node;
  private readonly tail: Node;
  private readonly movable: readonly Node[];
  private readonly lower: readonly Node[];
  private readonly links: readonly Link[];

  constructor(top: Point) {
    const makeNode = (index: number): Node => {
      const x = top.x + Math.sin(index / SEGMENTS * Math.PI * 1.3) * 12;
      const y = top.y + index * SEG_LEN;
      return { x, y, px: x, py: y };
    };
    this.head = makeNode(0);
    const movable: Node[] = [];
    const lower: Node[] = [];
    const links: Link[] = [];
    let prev = this.head;
    for (let index = 1; index <= SEGMENTS; index++) {
      const node = makeNode(index);
      movable.push(node);
      if (index >= Math.floor(SEGMENTS / 2)) lower.push(node);
      links.push({ a: prev, b: node, lockA: index === 1, atTail: index === SEGMENTS });
      prev = node;
    }
    this.tail = prev;
    this.movable = movable;
    this.lower = lower;
    this.links = links;
  }

  /** Current rope vertices from the heart neck knot (0) to the dangling or held end. */
  points(): readonly Point[] {
    return [this.head, ...this.movable].map(node => ({ x: node.x, y: node.y }));
  }

  /** Smooth quadratic Bezier segments for canvas rendering. */
  spline(): Spline {
    return {
      head: { x: this.head.x, y: this.head.y },
      curves: this.links.slice(1).map(({ a, b }) => ({
        cx: a.x, cy: a.y, x: (a.x + b.x) / 2, y: (a.y + b.y) / 2,
      })),
      tail: { x: this.tail.x, y: this.tail.y },
    };
  }

  /** Advance one fixed physics substep with anisotropic air drag and unilateral inextensible cord links. */
  step(dt: number, top: Point, elapsed: number, held: Point | null): void {
    const dt2 = dt * dt;
    const slack = held === null
      ? 1
      : Math.min(1, Math.max(0, (STRING_REST_LENGTH - Math.hypot(top.x - held.x, top.y - held.y)) / (STRING_REST_LENGTH * 0.28)));
    const swayScale = held === null ? 1 : 0.05 + 0.65 * slack;
    const gravity = held === null ? GRAVITY : GRAVITY * (0.22 + 0.78 * slack);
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
      const vx = tx * vPar * DAMP_PAR + (rawVx - tx * vPar) * DAMP_PERP;
      const vy = ty * vPar * DAMP_PAR + (rawVy - ty * vPar) * DAMP_PERP;
      node.px = node.x;
      node.py = node.y;
      const gust = breeze(elapsed, index * 0.45);
      const wave = Math.sin(elapsed * 1.3 + index * 0.6) * 44;
      const curl = Math.sin(index / SEGMENTS * Math.PI * 1.45) * 62;
      const ax = (gust.x * 24 + wave + curl) * swayScale;
      node.x += vx + ax * dt2;
      node.y += vy + (gravity + gust.y * 10 * swayScale) * dt2;
      prevNode = node;
    }
    for (let pass = 0; pass < ITERATIONS; pass++) {
      this.head.x = top.x;
      this.head.y = top.y;
      if (held !== null) { this.tail.x = held.x; this.tail.y = held.y; }
      for (const { a, b, lockA, atTail } of this.links) {
        const dx = b.x - a.x;
        const dy = b.y - a.y;
        const distance = Math.hypot(dx, dy);
        if (distance <= SEG_LEN) continue;
        const diff = (distance - SEG_LEN) / distance;
        const lockB = held !== null && atTail;
        const weightA = lockA ? 0 : lockB ? 1 : 0.5;
        const weightB = lockB ? 0 : lockA ? 1 : 0.5;
        a.x += dx * diff * weightA;
        a.y += dy * diff * weightA;
        b.x -= dx * diff * weightB;
        b.y -= dy * diff * weightB;
      }
    }
    this.head.x = top.x;
    this.head.y = top.y;
    if (held !== null) { this.tail.x = held.x; this.tail.y = held.y; }
  }

  /** Whether the dangling lower string passes within reach of the walking bear's grip space. */
  reachableFrom(bearX: number, pawY: number, reachX = 76, reachY = 85): boolean {
    return this.lower.some(node => Math.abs(node.x - bearX) <= reachX && Math.abs(node.y - pawY) <= reachY);
  }
}

function sampleSpline(spline: Spline): { readonly top: Sample; readonly samples: readonly Sample[] } {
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
  const samples: Sample[] = [];
  let arc = 0;
  let before = spline.head;
  let top: Sample = { x: spline.head.x, y: spline.head.y, tx: 0, ty: 1, s: 0 };
  for (const [index, pt] of raw.entries()) {
    if (index > 0) arc += Math.hypot(pt.x - before.x, pt.y - before.y);
    const after = raw[index + 1] ?? pt;
    const dx = after.x - before.x;
    const dy = after.y - before.y;
    const len = Math.max(1e-6, Math.hypot(dx, dy));
    const sample = { x: pt.x, y: pt.y, tx: dx / len, ty: dy / len, s: arc };
    if (index === 0) top = sample;
    samples.push(sample);
    before = pt;
  }
  return { top, samples };
}

function strokeOffset(ctx: CanvasRenderingContext2D, samples: readonly Sample[], ox: number, oy: number): void {
  ctx.beginPath();
  for (const [index, pt] of samples.entries()) {
    if (index === 0) ctx.moveTo(pt.x + ox, pt.y + oy);
    else ctx.lineTo(pt.x + ox, pt.y + oy);
  }
  ctx.stroke();
}

function drawNeckKnot(ctx: CanvasRenderingContext2D, top: Sample): void {
  const nx = -top.ty;
  const ny = top.tx;
  // Two tiny loose twine tails curving down from the knot beneath the foil neck.
  ctx.lineWidth = 0.85;
  ctx.strokeStyle = "rgba(196, 178, 150, 0.88)";
  for (const side of [-1, 1]) {
    ctx.beginPath();
    ctx.moveTo(top.x + nx * side * 1.1, top.y + ny * side * 1.1);
    ctx.quadraticCurveTo(
      top.x + nx * side * 3.8 + top.tx * 2.4,
      top.y + ny * side * 3.8 + top.ty * 2.4,
      top.x + nx * side * 5.2 + top.tx * 5.8,
      top.y + ny * side * 5.2 + top.ty * 5.8,
    );
    ctx.stroke();
  }
  // Compact cinched twine collar right at the visible balloon tip.
  ctx.fillStyle = "rgba(116, 94, 70, 0.9)";
  ctx.beginPath();
  ctx.ellipse(top.x + 0.4, top.y + 0.6, 2.3, 1.5, Math.atan2(ny, nx), 0, Math.PI * 2);
  ctx.fill();
  ctx.fillStyle = "rgba(224, 208, 182, 0.96)";
  ctx.beginPath();
  ctx.ellipse(top.x, top.y, 2.1, 1.35, Math.atan2(ny, nx), 0, Math.PI * 2);
  ctx.fill();
  ctx.fillStyle = "rgba(255, 250, 236, 0.8)";
  ctx.beginPath();
  ctx.arc(top.x - 0.55, top.y - 0.4, 0.6, 0, Math.PI * 2);
  ctx.fill();
}

/** Draw realistic fine twisted natural cotton cord with directional light, ply texture, micro-fibers, and neck knot. */
export function drawString(ctx: CanvasRenderingContext2D, rope: BalloonString): void {
  const { top, samples } = sampleSpline(rope.spline());
  ctx.save();
  ctx.lineCap = "round";
  ctx.lineJoin = "round";

  // Soft cast shadow consistent with upper-left woodland sunlight (no thick cartoon outline).
  ctx.strokeStyle = "rgba(38, 28, 22, 0.22)";
  ctx.lineWidth = 1.85;
  strokeOffset(ctx, samples, 0.85, 1.05);

  // Fine unbleached natural cotton cord core.
  ctx.strokeStyle = "rgba(216, 200, 174, 0.96)";
  ctx.lineWidth = 1.5;
  strokeOffset(ctx, samples, 0, 0);

  // Directional core shadow on lower-right face and warm sunlight catch on upper-left face.
  ctx.strokeStyle = "rgba(96, 78, 58, 0.58)";
  ctx.lineWidth = 0.72;
  strokeOffset(ctx, samples, 0.38, 0.42);
  ctx.strokeStyle = "rgba(255, 250, 236, 0.76)";
  ctx.lineWidth = 0.62;
  strokeOffset(ctx, samples, -0.34, -0.34);

  // Helical 2-ply twisted cotton ridges along arc length.
  let nextTwist = 3.2;
  let twistIndex = 0;
  for (const pt of samples) {
    if (pt.s < nextTwist) continue;
    const nx = -pt.ty;
    const ny = pt.tx;
    const dark = twistIndex % 2 === 0;
    ctx.strokeStyle = dark ? "rgba(98, 78, 56, 0.46)" : "rgba(252, 245, 228, 0.58)";
    ctx.lineWidth = dark ? 0.55 : 0.62;
    ctx.beginPath();
    ctx.moveTo(pt.x - nx * 0.72 - pt.tx * 0.65, pt.y - ny * 0.72 - pt.ty * 0.65);
    ctx.lineTo(pt.x + nx * 0.72 + pt.tx * 0.65, pt.y + ny * 0.72 + pt.ty * 0.65);
    ctx.stroke();

    // Subtle deterministic stray cotton micro-fibers catching sunlight.
    if (twistIndex % 3 === 0) {
      const side = Math.sin(twistIndex * 12.9898) >= 0 ? 1 : -1;
      const wispLen = 1.9 + Math.abs(Math.sin(twistIndex * 4.13)) * 1.4;
      ctx.strokeStyle = "rgba(248, 238, 218, 0.36)";
      ctx.lineWidth = 0.45;
      ctx.beginPath();
      ctx.moveTo(pt.x + nx * side * 0.6, pt.y + ny * side * 0.6);
      ctx.lineTo(pt.x + nx * side * wispLen + pt.tx * 1.1, pt.y + ny * side * wispLen + pt.ty * 1.1);
      ctx.stroke();
    }
    nextTwist = pt.s + 3.6;
    twistIndex += 1;
  }

  drawNeckKnot(ctx, top);
  ctx.restore();
}
