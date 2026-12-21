import type { Point } from "./rotation.js";

/** Pointer travel in stage pixels before a press on a carried heart counts as a drag rather than a release tap. */
export const DRAG_MOVE_THRESHOLD = 12;

/** Bear drop target evaluated when releasing a dragged balloon. */
export interface BearDropTarget {
  /** Center of the bear's attach zone in stage pixels. */
  readonly center: Point;
  /** Attach radius in stage pixels (must be finite and positive to match). */
  readonly radius: number;
  /** Whether the bear can currently hold the balloon (all carry clips arrived). */
  readonly canAttach: boolean;
  /** Paw point in stage pixels that receives the rope tail when attaching. */
  readonly paw: Point;
}

/** Explicit stage dimensions used to clamp dragged points and anchored heart coordinates. */
export interface StageBounds {
  readonly width: number;
  readonly height: number;
}

/** Balloon body dimensions used to keep anchored heart coordinates inside the stage. */
export interface BodySize {
  readonly width: number;
  readonly height: number;
}

/** Where the user grabbed the heart balloon: a rope node or the heart body itself with its grab offset. */
export type DragHandle =
  | { readonly kind: "string"; readonly nodeIndex: number }
  | { readonly kind: "body"; readonly offset: Point };

/** Result of ending or cancelling an active balloon drag. */
export type DropOutcome = "none" | "attached" | "anchored" | "released-heart";

/**
 * Discriminated state of the heart balloon's tether.
 *
 * Single source of truth owned by `HeartTether`:
 * - `free`: drifting gently at home with dangling string; walking bear may auto-grab.
 * - `acquiring`: bear is playing its reach clip toward the string.
 * - `carried`: attached to the bear's paw; follows the bear until re-dragged or heart-tapped.
 * - `dragging`: active pointer drag by either the heart body or a grabbed string node.
 * - `anchored`: dropped outside the bear's attach radius; heart floats calmly at `anchor` with loose hanging string.
 * - `returning`: floating back home after tapping a carried heart.
 */
export type HeartState =
  | { readonly mode: "free" }
  | { readonly mode: "acquiring"; paw: Point | null }
  | { readonly mode: "carried"; paw: Point }
  | {
    readonly mode: "dragging";
    readonly pointerId: number;
    readonly handle: DragHandle;
    readonly startPoint: Point;
    readonly startedFromBear: boolean;
    moved: boolean;
    point: Point;
  }
  | { readonly mode: "anchored"; readonly anchor: Point }
  | { readonly mode: "returning" };

export type HeartMode = HeartState["mode"];

/** Clamp a stage coordinate inside `[0, width] x [0, height]`, failing closed on non-finite input. */
export function clampStagePoint(point: Point, bounds: StageBounds): Point {
  if (!Number.isFinite(point.x) || !Number.isFinite(point.y)) {
    throw new Error("FAIRY_BALLOON_POINT: Drag coordinates must be finite numbers.");
  }
  return {
    x: Math.min(bounds.width, Math.max(0, point.x)),
    y: Math.min(bounds.height, Math.max(0, point.y)),
  };
}

/** Clamp a heart top-left position inside `[0, stageWidth - width] x [0, stageHeight - height]`, failing closed on non-finite input. */
export function clampHeartPosition(position: Point, size: BodySize, bounds: StageBounds): Point {
  if (!Number.isFinite(position.x) || !Number.isFinite(position.y)) {
    throw new Error("FAIRY_BALLOON_POINT: Anchor coordinates must be finite numbers.");
  }
  const maxX = Math.max(0, bounds.width - size.width);
  const maxY = Math.max(0, bounds.height - size.height);
  return {
    x: Math.min(maxX, Math.max(0, position.x)),
    y: Math.min(maxY, Math.max(0, position.y)),
  };
}

/** Whether `point` lies within `radius` stage pixels of `center`; non-positive or non-finite radii fail closed. */
export function withinAttachRadius(point: Point, center: Point, radius: number): boolean {
  if (!Number.isFinite(radius) || radius <= 0) return false;
  return Math.hypot(point.x - center.x, point.y - center.y) <= radius;
}

/** Sole state owner for the heart balloon's drag, anchor, and bear-carry lifecycle. */
export class HeartTether {
  private current: HeartState = { mode: "free" };

  get state(): HeartState { return this.current; }

  get mode(): HeartMode { return this.current.mode; }

  get isHeldByBear(): boolean {
    return this.current.mode === "carried" || this.current.mode === "acquiring";
  }

  get anchorPoint(): Point | null {
    return this.current.mode === "anchored" ? this.current.anchor : null;
  }

  /** Begin dragging by a string node from any non-dragging state; ignores secondary pointers while dragging. */
  grabString(pointerId: number, nodeIndex: number, point: Point, bounds: StageBounds): boolean {
    if (this.current.mode === "dragging") return false;
    const clamped = clampStagePoint(point, bounds);
    this.current = {
      mode: "dragging",
      pointerId,
      handle: { kind: "string", nodeIndex },
      startPoint: clamped,
      startedFromBear: this.isHeldByBear,
      moved: false,
      point: clamped,
    };
    return true;
  }

  /** Begin dragging by the heart body itself from any non-dragging state; ignores secondary pointers while dragging. */
  grabBody(pointerId: number, point: Point, heartTopLeft: Point, bounds: StageBounds): boolean {
    if (this.current.mode === "dragging") return false;
    const clamped = clampStagePoint(point, bounds);
    this.current = {
      mode: "dragging",
      pointerId,
      handle: { kind: "body", offset: { x: heartTopLeft.x - clamped.x, y: heartTopLeft.y - clamped.y } },
      startPoint: clamped,
      startedFromBear: this.isHeldByBear,
      moved: false,
      point: clamped,
    };
    return true;
  }

  /** Advance the active drag for its owning pointer only. */
  moveDrag(pointerId: number, point: Point, bounds: StageBounds): boolean {
    if (this.current.mode !== "dragging" || this.current.pointerId !== pointerId) return false;
    const clamped = clampStagePoint(point, bounds);
    if (Math.hypot(clamped.x - this.current.startPoint.x, clamped.y - this.current.startPoint.y) >= DRAG_MOVE_THRESHOLD) {
      this.current.moved = true;
    }
    this.current.point = clamped;
    return true;
  }

  /**
   * End the active drag for its owning pointer:
   * - On actual `pointerup` (`allowTapRelease = true`), a short tap on a bear-held heart body releases it home.
   * - Otherwise, attach when permitted and either `releasePoint` or any extra attach point lands inside the bear's radius.
   * - Otherwise, anchor the heart at its dimension-clamped position while the string hangs free.
   */
  endDrag(
    pointerId: number,
    heartTopLeft: Point,
    heartSize: BodySize,
    bounds: StageBounds,
    dropTarget: BearDropTarget | null = null,
    dropPoint: Point | null = null,
    extraAttachPoints: readonly Point[] = [],
    allowTapRelease = false,
  ): DropOutcome {
    if (this.current.mode !== "dragging" || this.current.pointerId !== pointerId) return "none";
    const releasePoint = clampStagePoint(dropPoint ?? this.current.point, bounds);
    const moved = this.current.moved
      || Math.hypot(releasePoint.x - this.current.startPoint.x, releasePoint.y - this.current.startPoint.y) >= DRAG_MOVE_THRESHOLD;
    if (allowTapRelease && this.current.startedFromBear && this.current.handle.kind === "body" && !moved) {
      this.current = { mode: "returning" };
      return "released-heart";
    }
    const candidates = [releasePoint, ...extraAttachPoints];
    if (
      dropTarget !== null
      && dropTarget.canAttach
      && candidates.some(candidate => withinAttachRadius(candidate, dropTarget.center, dropTarget.radius))
    ) {
      this.current = { mode: "carried", paw: dropTarget.paw };
      return "attached";
    }
    this.current = {
      mode: "anchored",
      anchor: this.anchorFor(this.current.handle, releasePoint, heartTopLeft, heartSize, bounds),
    };
    return "anchored";
  }

  /** Cancel any active drag on pause or blur by anchoring safely inside stage bounds without releasing home. */
  cancelAllDrags(heartTopLeft: Point, heartSize: BodySize, bounds: StageBounds): DropOutcome {
    if (this.current.mode !== "dragging") return "none";
    this.current = {
      mode: "anchored",
      anchor: this.anchorFor(this.current.handle, this.current.point, heartTopLeft, heartSize, bounds),
    };
    return "anchored";
  }

  beginAcquire(): boolean {
    if (this.current.mode !== "free") return false;
    this.current = { mode: "acquiring", paw: null };
    return true;
  }

  guideAcquiringPaw(paw: Point): void {
    if (this.current.mode === "acquiring") this.current.paw = paw;
  }

  attachToPaw(paw: Point): void {
    this.current = { mode: "carried", paw };
  }

  updateCarriedPaw(paw: Point): void {
    if (this.current.mode === "carried") this.current.paw = paw;
  }

  releaseFromBear(): boolean {
    if (!this.isHeldByBear) return false;
    this.current = { mode: "returning" };
    return true;
  }

  finishReturn(): void {
    if (this.current.mode === "returning") this.current = { mode: "free" };
  }

  private anchorFor(
    handle: DragHandle,
    point: Point,
    heartTopLeft: Point,
    heartSize: BodySize,
    bounds: StageBounds,
  ): Point {
    const raw = handle.kind === "body"
      ? { x: point.x + handle.offset.x, y: point.y + handle.offset.y }
      : heartTopLeft;
    return clampHeartPosition(raw, heartSize, bounds);
  }
}
