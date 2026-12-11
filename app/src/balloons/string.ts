import { breeze } from "../breeze.js";
import type { Point } from "./rotation.js";

interface Node { x: number; y: number; px: number; py: number }

interface Link {
  readonly a: Node;
  readonly b: Node;
  readonly lockA: boolean;
  readonly atTail: boolean;
}

export interface Spline {
  readonly head: Point;
  readonly curves: readonly { readonly cx: number; readonly cy: number; readonly x: number; readonly y: number }[];
  readonly tail: Point;
}

const SEGMENTS = 10;
const REST_LENGTH = 240;
const SEG_LEN = REST_LENGTH / SEGMENTS;
const GRAVITY = 520;
const DAMPING = 0.91;
const ITERATIONS = 8;

/** Multi-node Verlet rope with slack, gravity, low-frequency breeze sway, and optional paw pin. */
export class BalloonString {
  private readonly head: Node;
  private readonly tail: Node;
  private readonly movable: readonly Node[];
  private readonly lower: readonly Node[];
  private readonly links: readonly Link[];

  constructor(top: Point) {
    const makeNode = (index: number): Node => {
      const x = top.x + Math.sin(index / SEGMENTS * Math.PI * 1.3) * 14;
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

  /** Current rope vertices from the heart knot (0) to the dangling or held end. */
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

  /** Advance one fixed physics substep; pins the lower end to `held` while carried. */
  step(dt: number, top: Point, elapsed: number, held: Point | null): void {
    const dt2 = dt * dt;
    const swayScale = held === null ? 1 : 0.45;
    for (const [offset, node] of this.movable.entries()) {
      const index = offset + 1;
      const vx = (node.x - node.px) * DAMPING;
      const vy = (node.y - node.py) * DAMPING;
      node.px = node.x;
      node.py = node.y;
      const gust = breeze(elapsed, index * 0.45);
      const wave = Math.sin(elapsed * 1.3 + index * 0.6) * 58;
      const curl = Math.sin(index / SEGMENTS * Math.PI * 1.45) * 92;
      const ax = (gust.x * 26 + wave + curl) * swayScale;
      node.x += vx + ax * dt2;
      node.y += vy + (GRAVITY + gust.y * 12) * dt2;
    }
    for (let pass = 0; pass < ITERATIONS; pass++) {
      this.head.x = top.x;
      this.head.y = top.y;
      if (held !== null) { this.tail.x = held.x; this.tail.y = held.y; }
      for (const { a, b, lockA, atTail } of this.links) {
        const dx = b.x - a.x;
        const dy = b.y - a.y;
        const distance = Math.max(1e-6, Math.hypot(dx, dy));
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

/** Draw the curved swaying balloon twine as a smooth quadratic spline. */
export function drawString(ctx: CanvasRenderingContext2D, rope: BalloonString): void {
  const { head, curves, tail } = rope.spline();
  const trace = (): void => {
    ctx.beginPath();
    ctx.moveTo(head.x, head.y);
    for (const curve of curves) ctx.quadraticCurveTo(curve.cx, curve.cy, curve.x, curve.y);
    ctx.lineTo(tail.x, tail.y);
  };
  ctx.save();
  ctx.lineCap = "round";
  ctx.lineJoin = "round";
  trace();
  ctx.strokeStyle = "rgba(54, 34, 48, 0.58)";
  ctx.lineWidth = 4.2;
  ctx.stroke();
  trace();
  ctx.strokeStyle = "rgba(255, 248, 224, 0.96)";
  ctx.lineWidth = 2.1;
  ctx.stroke();
  ctx.restore();
}
