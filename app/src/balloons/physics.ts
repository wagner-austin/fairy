import type { BalloonManifest, Letter, Rectangle } from "./manifest.js";
import { breeze } from "../breeze.js";
import { HeartTether, clampHeartPosition, clampStagePoint } from "./drag.js";
import type { BearDropTarget, DropOutcome, HeartMode, StageBounds } from "./drag.js";
import { bounds, maskSweeps, toLocal, toWorld } from "./rotation.js";
import type { Interval } from "./rotation.js";
import { BalloonString, ROPE_SEGMENTS, STRING_REST_LENGTH } from "./string.js";

export type { BearDropTarget, DropOutcome, HeartMode } from "./drag.js";
export interface Point { readonly x: number; readonly y: number }
export type LetterMode = "home" | "scattered" | "returning";
export type TouchOutcome = "none" | "restored-letter" | "pushed" | "grabbed-string" | "grabbed-heart";

export interface Body {
  readonly letter: Letter;
  x: number; y: number; vx: number; vy: number; angle: number; spin: number;
  mode: LetterMode;
}

interface Contact { readonly x: number; readonly y: number; readonly depth: number }
const STEP = 1 / 120;
const FINGER_RADIUS = 32;
const SCATTER_MARGIN = 12;
const RECAPTURE_COOLDOWN = 4;
const HEART_BUOYANCY = 680;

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

function heartKnotLocal(letter: Letter): Point {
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

function heartKnot(heart: Body): Point {
  return toWorld(heart, heartKnotLocal(heart.letter));
}

/** Fixed-step rigid foil bodies with home springs, carried heart scattering, and tap-to-restore. */
export class BalloonWorld {
  readonly bodies: readonly Body[];
  private readonly tethered: { readonly heart: Body; readonly rope: BalloonString } | null;
  private owed = 0;
  private elapsed = 0;
  private readonly tether = new HeartTether();
  private heartCooldown = 0;
  private readonly fingers = new Map<number, Point>();

  constructor(readonly manifest: BalloonManifest, private readonly wind = 0) {
    this.bodies = manifest.letters.map(letter => ({
      letter, x: letter.x, y: letter.y, vx: 0, vy: 0, angle: 0, spin: 0, mode: "home",
    }));
    const heart = this.bodies.find(body => body.letter.role === "heart") ?? null;
    this.tethered = heart === null ? null : { heart, rope: new BalloonString(heartKnot(heart), this.wind) };
  }

  get rope(): BalloonString | null { return this.tethered?.rope ?? null; }

  get heartState(): HeartMode { return this.tether.mode; }

  get anchorPoint(): Point | null { return this.tether.anchorPoint; }

  get scatteredCount(): number {
    return this.bodies.filter(body => body.letter.role === "letter" && body.mode === "scattered").length;
  }

  heartBody(): Body | null { return this.tethered?.heart ?? null; }

  /** Exact world-space neck attachment point where the cord joins the visible heart tip. */
  heartKnotPoint(): Point | null { return this.tethered === null ? null : heartKnot(this.tethered.heart); }

  /** Live stage state for diagnostics and browser verification. */
  status(): Readonly<Record<string, string>> {
    const loose = this.bodies.find(body => body.letter.role === "letter" && body.mode === "scattered");
    const heart = this.tethered?.heart;
    const tail = this.tethered?.rope.tailPoint();
    const anchor = this.tether.anchorPoint;
    const anchorCenter = heart !== undefined && anchor !== null
      ? { x: Math.round(anchor.x + heart.letter.width / 2), y: Math.round(anchor.y + heart.letter.height / 2) }
      : null;
    return {
      heart: this.tether.mode, scattered: String(this.scatteredCount),
      heartX: heart === undefined ? "" : String(Math.round(heart.x + heart.letter.width / 2)),
      heartY: heart === undefined ? "" : String(Math.round(heart.y + heart.letter.height / 2)),
      stringX: tail === undefined ? "" : String(Math.round(tail.x)),
      stringY: tail === undefined ? "" : String(Math.round(tail.y)),
      anchorX: anchorCenter === null ? "" : String(anchorCenter.x),
      anchorY: anchorCenter === null ? "" : String(anchorCenter.y),
      looseX: loose === undefined ? "" : String(Math.round(loose.x + loose.letter.width / 2)),
      looseY: loose === undefined ? "" : String(Math.round(loose.y + loose.letter.height / 2)),
    };
  }

  hit(point: Point): boolean { return this.bodies.some(body => fingerContact(point, body) !== null); }

  /** Handle an initial tap: grab frontmost heart body, restore scattered letter, grab string, or push foil. */
  tapDown(id: number, point: Point): TouchOutcome {
    if (this.tethered !== null && fingerContact(point, this.tethered.heart) !== null) {
      const { heart } = this.tethered;
      return this.tether.grabBody(id, point, { x: heart.x, y: heart.y }, this.stageBounds()) ? "grabbed-heart" : "none";
    }
    const scattered = this.nearestHit(point, body => body.letter.role === "letter" && body.mode === "scattered");
    if (scattered !== null) {
      scattered.mode = "returning";
      return "restored-letter";
    }
    if (this.tethered !== null) {
      const nodeIndex = this.tethered.rope.nearestNode(point);
      if (nodeIndex !== null) {
        return this.tether.grabString(id, nodeIndex, point, this.stageBounds()) ? "grabbed-string" : "none";
      }
    }
    if (this.hit(point)) {
      this.pointer(id, point);
      return "pushed";
    }
    return "none";
  }

  canAcquire(bearX: number, pawY: number): boolean {
    return this.tethered !== null && this.tether.mode === "free" && this.heartCooldown <= 0
      && this.tethered.rope.reachableFrom(bearX, pawY);
  }

  beginAcquire(): void {
    if (this.tethered !== null) this.tether.beginAcquire();
  }

  guideAcquiringPaw(paw: Point): void {
    this.tether.guideAcquiringPaw(paw);
  }

  attachHeart(paw: Point): void {
    if (this.tethered !== null) this.tether.attachToPaw(paw);
  }

  updateCarriedPaw(paw: Point): void {
    this.tether.updateCarriedPaw(paw);
  }

  releaseHeart(): void {
    if (this.tethered === null || !this.tether.releaseFromBear()) return;
    this.heartCooldown = RECAPTURE_COOLDOWN;
    this.tethered.heart.vy = Math.min(this.tethered.heart.vy, -45);
  }

  pointer(id: number, point: Point): void {
    if (this.tether.moveDrag(id, point, this.stageBounds())) return;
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

  brushRope(from: Point, to: Point): boolean {
    return this.tethered !== null && this.tethered.rope.brush(from, to);
  }

  release(
    id: number,
    dropTarget: BearDropTarget | null = null,
    dropPoint: Point | null = null,
    allowTapRelease = false,
  ): DropOutcome {
    this.fingers.delete(id);
    if (this.tethered === null) return "none";
    const { heart } = this.tethered;
    const state = this.tether.state;
    const stage = this.stageBounds();
    const extraAttachPoints: Point[] = [];
    if (state.mode === "dragging" && state.pointerId === id && state.handle.kind === "body") {
      const clampedDrop = dropPoint === null ? state.point : clampStagePoint(dropPoint, stage);
      const anchor = clampHeartPosition(
        { x: clampedDrop.x + state.handle.offset.x, y: clampedDrop.y + state.handle.offset.y },
        heart.letter,
        stage,
      );
      const knot = heartKnotLocal(heart.letter);
      extraAttachPoints.push({ x: anchor.x + knot.x, y: anchor.y + knot.y + STRING_REST_LENGTH });
    }
    const outcome = this.tether.endDrag(id, { x: heart.x, y: heart.y }, heart.letter, stage, dropTarget, dropPoint, extraAttachPoints, allowTapRelease);
    if (outcome === "attached") this.heartCooldown = 0;
    else if (outcome === "released-heart") {
      this.heartCooldown = RECAPTURE_COOLDOWN;
      heart.vy = Math.min(heart.vy, -45);
    }
    return outcome;
  }

  releaseAll(): DropOutcome {
    this.fingers.clear();
    if (this.tethered === null) return "none";
    const { heart } = this.tethered;
    return this.tether.cancelAllDrags({ x: heart.x, y: heart.y }, heart.letter, this.stageBounds());
  }

  advance(seconds: number): void {
    this.owed += Math.min(Math.max(seconds, 0), 0.1);
    while (this.owed + 1e-12 >= STEP) {
      this.owed -= STEP;
      this.elapsed += STEP;
      this.heartCooldown = Math.max(0, this.heartCooldown - STEP);
      for (const point of this.fingers.values()) this.push(point, STEP * 3.6);
      for (const [index, body] of this.bodies.entries()) this.integrateBody(body, index);
      this.contacts();
      for (const body of this.bodies) this.clampBody(body);
      if (this.tethered !== null) {
        const state = this.tether.state;
        if (state.mode === "free" || state.mode === "anchored") {
          const pull = this.tethered.rope.topPull();
          if (Math.abs(pull.x) > 0.04) {
            this.tethered.heart.vx += pull.x * 65 * STEP;
            this.tethered.heart.spin += pull.x * 1.6 * STEP;
          }
        }
        const held = state.mode === "carried" ? state.paw : null;
        const grab = state.mode === "dragging" && state.handle.kind === "string"
          ? { index: state.handle.nodeIndex, point: state.point }
          : null;
        const guide = state.mode === "acquiring" ? state.paw : null;
        this.tethered.rope.step(STEP, heartKnot(this.tethered.heart), this.elapsed, held, grab, guide, this.wind);
      }
    }
  }

  private stageBounds(): StageBounds { return { width: this.manifest.stageWidth, height: this.manifest.stageHeight }; }

  private nearestHit(point: Point, match: (body: Body) => boolean): Body | null {
    let best: Body | null = null;
    let bestDist = Infinity;
    for (const body of this.bodies) {
      if (!match(body) || fingerContact(point, body) === null) continue;
      const dist = Math.hypot(point.x - (body.x + body.letter.width / 2), point.y - (body.y + body.letter.height / 2));
      if (dist < bestDist) { best = body; bestDist = dist; }
    }
    return best;
  }

  private integrateBody(body: Body, index: number): void {
    const gust = breeze(this.elapsed, index * 1.3);
    if (this.tethered !== null && body === this.tethered.heart) {
      this.integrateHeart(body, this.tethered.rope, gust);
      return;
    }
    if (body.mode === "scattered") {
      body.vx += (-body.vx * 2.4 + gust.x * this.wind * 0.45) * STEP;
      body.vy += (-body.vy * 2.4 + gust.y * this.wind * 0.45) * STEP;
      body.spin += (-body.angle * 1.4 - body.spin * 2.6 + gust.x * this.wind * 0.015) * STEP;
      body.angle = Math.max(-0.28, Math.min(0.28, body.angle + body.spin * STEP));
      this.limitSpeed(body, 220);
      body.x += body.vx * STEP;
      body.y += body.vy * STEP;
      return;
    }
    const dx = body.letter.x - body.x;
    const dy = body.letter.y - body.y;
    if (body.mode === "returning") {
      body.vx += (dx * 5.5 - body.vx * 3.8) * STEP;
      body.vy += (dy * 5.5 - body.vy * 3.8) * STEP;
      body.spin += (-body.angle * 7 - body.spin * 3.5) * STEP;
      body.angle = Math.max(-0.28, Math.min(0.28, body.angle + body.spin * STEP));
      this.limitSpeed(body, 220);
      body.x += body.vx * STEP;
      body.y += body.vy * STEP;
      if (Math.hypot(dx, dy) < 3 && Math.hypot(body.vx, body.vy) < 12 && Math.abs(body.angle) < 0.03) {
        body.mode = "home";
      }
      return;
    }
    const spring = 0.8 + 6 * (Math.hypot(dx, dy) / 65) ** 4;
    body.vx += (dx * spring - body.vx * 1.8 + gust.x * this.wind) * STEP;
    body.vy += (dy * spring - body.vy * 1.8 + gust.y * this.wind) * STEP;
    body.spin += (-body.angle * 5 - body.spin * 2.8 + gust.x * this.wind * 0.025) * STEP;
    body.angle = Math.max(-0.12, Math.min(0.12, body.angle + body.spin * STEP));
    this.limitSpeed(body, 140);
    body.x += body.vx * STEP;
    body.y += body.vy * STEP;
  }

  private integrateTetheredHeart(heart: Body, gust: Point, anchor: Point, maxLength: number): void {
    // XPBD buoyant inverted pendulum with calm helium air drag and non-bouncy inextensible tether.
    const prevX = heart.x;
    const prevY = heart.y;
    const prevAngle = heart.angle;
    const vRelX = heart.vx - gust.x * this.wind * 0.4;
    const vRelY = heart.vy - gust.y * this.wind * 0.3;
    const drag = 0.0036 * Math.hypot(vRelX, vRelY) + 1.35;
    heart.vx += (-vRelX * drag) * STEP;
    heart.vy += (-HEART_BUOYANCY - vRelY * drag) * STEP;
    heart.spin += (-heart.angle * 5.2 - heart.spin * (4.6 + Math.abs(heart.spin) * 2.0) + gust.x * this.wind * 0.01) * STEP;
    this.limitSpeed(heart, 340);
    heart.x += heart.vx * STEP;
    heart.y += heart.vy * STEP;
    heart.angle = Math.max(-0.34, Math.min(0.34, heart.angle + heart.spin * STEP));

    const knot = heartKnot(heart);
    const dx = knot.x - anchor.x;
    const dy = knot.y - anchor.y;
    const dist = Math.hypot(dx, dy);
    if (dist > maxLength) {
      const nx = dx / dist;
      const ny = dy / dist;
      const rx = knot.x - (heart.x + heart.letter.width / 2);
      const ry = knot.y - (heart.y + heart.letter.height / 2);
      const rCrossN = rx * ny - ry * nx;
      const invI = 2.0 / (heart.letter.width ** 2 + heart.letter.height ** 2);
      const lambda = -(dist - maxLength) / (1 + rCrossN * rCrossN * invI + 0.002);
      heart.x += lambda * nx;
      heart.y += lambda * ny;
      heart.angle = Math.max(-0.34, Math.min(0.34, heart.angle + lambda * rCrossN * invI));
      heart.vx = (heart.x - prevX) / STEP;
      heart.vy = (heart.y - prevY) / STEP;
      heart.spin = (heart.angle - prevAngle) / STEP;
      const radial = heart.vx * nx + heart.vy * ny;
      if (radial > 0) {
        heart.vx -= nx * radial * 0.95;
        heart.vy -= ny * radial * 0.95;
      }
      this.limitSpeed(heart, 340);
    }
  }

  private integrateHeart(heart: Body, rope: BalloonString, gust: Point): void {
    const state = this.tether.state;
    if (state.mode === "carried") {
      this.integrateTetheredHeart(heart, gust, rope.tailPoint(), STRING_REST_LENGTH);
      return;
    }
    if (state.mode === "dragging") {
      if (state.handle.kind === "string") {
        this.integrateTetheredHeart(heart, gust, state.point, state.handle.nodeIndex * (STRING_REST_LENGTH / ROPE_SEGMENTS));
        return;
      }
      const target = clampHeartPosition(
        { x: state.point.x + state.handle.offset.x, y: state.point.y + state.handle.offset.y },
        heart.letter,
        this.stageBounds(),
      );
      const prevX = heart.x;
      const prevY = heart.y;
      const follow = 1 - Math.exp(-26 * STEP);
      heart.x += (target.x - heart.x) * follow;
      heart.y += (target.y - heart.y) * follow;
      heart.vx = (heart.x - prevX) / STEP;
      heart.vy = (heart.y - prevY) / STEP;
      const targetAngle = Math.max(-0.24, Math.min(0.24, -heart.vx * 0.00055));
      heart.spin += ((targetAngle - heart.angle) * 28 - heart.spin * 8) * STEP;
      heart.angle = Math.max(-0.26, Math.min(0.26, heart.angle + heart.spin * STEP));
      return;
    }
    if (state.mode === "acquiring") {
      heart.vx += (-heart.vx * 4 + gust.x * this.wind * 0.3) * STEP;
      heart.vy += (-heart.vy * 4 + gust.y * this.wind * 0.3) * STEP;
      heart.spin += (-heart.angle * 5 - heart.spin * 3) * STEP;
      heart.angle = Math.max(-0.12, Math.min(0.12, heart.angle + heart.spin * STEP));
      heart.x += heart.vx * STEP;
      heart.y += heart.vy * STEP;
      return;
    }
    if (state.mode === "returning") {
      const dx = heart.letter.x - heart.x, dy = heart.letter.y - heart.y;
      heart.vx += (dx * 4.2 - heart.vx * 3.2 + gust.x * this.wind * 0.3) * STEP;
      heart.vy += (dy * 4.2 - heart.vy * 3.2 + gust.y * this.wind * 0.3) * STEP;
      heart.spin += (-heart.angle * 6 - heart.spin * 3.2) * STEP;
      heart.angle = Math.max(-0.18, Math.min(0.18, heart.angle + heart.spin * STEP));
      this.limitSpeed(heart, 240);
      heart.x += heart.vx * STEP;
      heart.y += heart.vy * STEP;
      if (Math.hypot(dx, dy) < 8 && Math.hypot(heart.vx, heart.vy) < 16) this.tether.finishReturn();
      return;
    }
    const anchored = state.mode === "anchored";
    const originX = anchored ? state.anchor.x : heart.letter.x;
    const originY = anchored ? state.anchor.y : heart.letter.y;
    const driftX = Math.sin(this.elapsed * 0.35) * (anchored ? 10 : 42) * this.wind;
    const driftY = Math.sin(this.elapsed * 0.55) * (anchored ? 6 : 8) * this.wind;
    const dx = originX + driftX - heart.x;
    const dy = originY + driftY - heart.y;
    const spring = (anchored ? 2.6 : 0.8) + 6 * (Math.hypot(dx, dy) / 65) ** 4;
    const damp = anchored ? 2.4 : 1.8;
    const gustScale = anchored ? 0.5 : 1;
    heart.vx += (dx * spring - heart.vx * damp + gust.x * this.wind * gustScale) * STEP;
    heart.vy += (dy * spring - heart.vy * damp + gust.y * this.wind * gustScale) * STEP;
    heart.spin += (-heart.angle * 5 - heart.spin * 2.8 + gust.x * this.wind * 0.025) * STEP;
    const maxAngle = anchored ? 0.14 : 0.12;
    heart.angle = Math.max(-maxAngle, Math.min(maxAngle, heart.angle + heart.spin * STEP));
    this.limitSpeed(heart, anchored ? 160 : 140);
    heart.x += heart.vx * STEP;
    heart.y += heart.vy * STEP;
  }

  private clampBody(body: Body): void {
    const box = bounds(body);
    const margin = body.mode === "scattered" ? SCATTER_MARGIN : 0;
    body.x += Math.max(0, margin - box.x) - Math.max(0, box.x + box.width - (this.manifest.stageWidth - margin));
    body.y += Math.max(0, margin - box.y) - Math.max(0, box.y + box.height - (this.manifest.stageHeight - margin));
  }

  private push(point: Point, strength: number, motion: Point = { x: 0, y: 0 }): void {
    for (const body of this.bodies) {
      if (body.letter.role === "heart" && (this.tether.isHeldByBear || this.tether.mode === "dragging")) continue;
      if (body.mode === "returning") continue;
      const contact = fingerContact(point, body);
      if (contact === null) continue;
      const impulse = Math.min(70, contact.depth) * strength;
      body.vx += (contact.x + motion.x * 0.8) * impulse;
      body.vy += (contact.y + motion.y * 0.8) * impulse;
      const rx = point.x - body.x - body.letter.width / 2, ry = point.y - body.y - body.letter.height / 2;
      const torque = (rx * (contact.y + motion.y * 0.8) - ry * (contact.x + motion.x * 0.8)) * impulse;
      body.spin = Math.max(-0.6, Math.min(0.6, body.spin + torque * 6 / (body.letter.width ** 2 + body.letter.height ** 2)));
      this.limitSpeed(body, 140);
    }
  }

  private limitSpeed(body: Body, max: number): void {
    const scale = Math.min(1, max / Math.max(1, Math.hypot(body.vx, body.vy)));
    body.vx *= scale; body.vy *= scale;
  }

  private contacts(): void {
    const heart = this.tethered?.heart ?? null;
    const ignoreHeartContacts = this.tether.mode === "dragging" || this.tether.mode === "anchored";
    for (let pass = 0; pass < 4; pass++) {
      let resolved = false;
      for (const [index, a] of this.bodies.entries()) for (const b of this.bodies.slice(index + 1)) {
        if (ignoreHeartContacts && (a === heart || b === heart)) continue;
        const contact = letterContact(a, b);
        if (contact === null || contact.depth < 1e-6) continue;
        resolved = true;
        this.resolvePair(a, b, contact);
      }
      if (!resolved) break;
    }
  }

  private resolvePair(a: Body, b: Body, contact: Contact): void {
    const { x, y, depth } = contact;
    const carriedA = a.letter.role === "heart" && this.tether.mode === "carried";
    const carriedB = b.letter.role === "heart" && this.tether.mode === "carried";
    if (carriedA || carriedB) {
      const heart = carriedA ? a : b;
      const other = carriedA ? b : a;
      const sign = carriedA ? 1 : -1;
      if (other.mode === "home") other.mode = "scattered";
      heart.x -= sign * x * depth * 0.15; heart.y -= sign * y * depth * 0.15;
      other.x += sign * x * depth * 0.85; other.y += sign * y * depth * 0.85;
      const kick = Math.max(85, Math.hypot(heart.vx, heart.vy) * 0.75);
      other.vx += sign * x * kick + heart.vx * 0.35;
      other.vy += sign * y * kick + heart.vy * 0.25 + (other.y < heart.y ? -28 : 28);
      other.spin = Math.max(-0.6, Math.min(0.6, other.spin + sign * (x * 0.18 - y * 0.12)));
      this.limitSpeed(other, 220);
      return;
    }
    a.x -= x * depth / 2; a.y -= y * depth / 2;
    b.x += x * depth / 2; b.y += y * depth / 2;
    if (a.mode !== "scattered" && b.mode !== "scattered") {
      const homeClosing = (a.letter.x - a.x - b.letter.x + b.x) * x
        + (a.letter.y - a.y - b.letter.y + b.y) * y;
      const slide = Math.max(0, Math.min(240, homeClosing * 8)) * STEP;
      a.vx -= y * slide; a.vy += x * slide;
      b.vx += y * slide; b.vy -= x * slide;
    }
    const closing = (b.vx - a.vx) * x + (b.vy - a.vy) * y;
    if (closing < 0) {
      const impulse = -closing * 0.65;
      a.vx -= impulse * x; a.vy -= impulse * y;
      b.vx += impulse * x; b.vy += impulse * y;
    }
  }
}
