import type { Point } from "./rotation.js";

/** Bear drop target evaluated when releasing a dragged balloon string. */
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

/** Explicit stage dimensions used to clamp dragged and anchored string endpoints. */
export interface StageBounds {
  readonly width: number;
  readonly height: number;
}

/** Result of ending or cancelling an active balloon-string drag. */
export type DropOutcome = "none" | "attached" | "anchored";

/**
 * Discriminated state of the heart balloon's tether.
 *
 * Single source of truth owned by `HeartTether`:
 * - `free`: drifting gently at home with dangling string; walking bear may auto-grab.
 * - `acquiring`: bear is playing its reach clip toward the string.
 * - `carried`: attached to the bear's paw; follows the bear until re-dragged or heart-tapped.
 * - `dragging`: active pointer drag on a grabbed string node.
 * - `anchored`: dropped outside the bear's attach radius; tail stays pinned at `anchor`.
 * - `returning`: floating back home after tapping a carried heart.
 */
export type HeartState =
  | { readonly mode: "free" }
  | { readonly mode: "acquiring"; paw: Point | null }
  | { readonly mode: "carried"; paw: Point }
  | { readonly mode: "dragging"; readonly pointerId: number; readonly nodeIndex: number; point: Point }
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
    this.current = {
      mode: "dragging",
      pointerId,
      nodeIndex,
      point: clampStagePoint(point, bounds),
    };
    return true;
  }

  /** Advance the active string drag for its owning pointer only. */
  moveDrag(pointerId: number, point: Point, bounds: StageBounds): boolean {
    if (this.current.mode !== "dragging" || this.current.pointerId !== pointerId) return false;
    this.current.point = clampStagePoint(point, bounds);
    return true;
  }

  /** End the active drag for its owning pointer: attach within bear radius when permitted, otherwise anchor. */
  endDrag(
    pointerId: number,
    bounds: StageBounds,
    dropTarget: BearDropTarget | null = null,
    dropPoint: Point | null = null,
  ): DropOutcome {
    if (this.current.mode !== "dragging" || this.current.pointerId !== pointerId) return "none";
    const releasePoint = clampStagePoint(dropPoint ?? this.current.point, bounds);
    if (dropTarget !== null && dropTarget.canAttach && withinAttachRadius(releasePoint, dropTarget.center, dropTarget.radius)) {
      this.current = { mode: "carried", paw: dropTarget.paw };
      return "attached";
    }
    this.current = { mode: "anchored", anchor: releasePoint };
    return "anchored";
  }

  /** Cancel any active drag on pause or blur by anchoring safely at the last drag point. */
  cancelAllDrags(bounds: StageBounds): DropOutcome {
    if (this.current.mode !== "dragging") return "none";
    this.current = { mode: "anchored", anchor: clampStagePoint(this.current.point, bounds) };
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
}
