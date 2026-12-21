import { BalloonWorld } from "./physics.js";
import type { BearDropTarget, DropOutcome, TouchOutcome } from "./physics.js";
import { drawBalloons } from "./scene.js";
import type { BalloonArt, BalloonLayer } from "./scene.js";
import { clearingLayout } from "./layout.js";

interface Point { readonly x: number; readonly y: number }

/** The banner hangs above the bear; its source layout, swaying heart string, and physics stay intact. */
export class ClearingBalloons {
  readonly world: BalloonWorld;
  private readonly fingers = new Set<number>();
  private readonly hovers = new Map<number, Point>();

  constructor(private readonly art: BalloonArt) {
    this.world = new BalloonWorld(clearingLayout(art.manifest), 1);
  }

  draw(context: CanvasRenderingContext2D, layer: BalloonLayer): void {
    drawBalloons(context, this.art, this.world, true, layer);
  }

  /** Capture an actual balloon or rope, or brush the hanging rope on free pointer sweeps. */
  touch(id: number, stage: Point, begin: boolean, includeLetters = true): TouchOutcome {
    if (begin) {
      this.hovers.delete(id);
      const outcome = this.world.tapDown(id, stage, includeLetters);
      if (outcome === "pushed" || outcome === "grabbed-string" || outcome === "grabbed-heart") this.fingers.add(id);
      return outcome;
    }
    if (!this.fingers.has(id)) {
      const prev = this.hovers.get(id);
      if (prev !== undefined) this.world.brushRope(prev, stage);
      this.hovers.set(id, stage);
      return "none";
    }
    this.world.pointer(id, stage);
    return "pushed";
  }

  release(
    id: number,
    dropTarget: BearDropTarget | null = null,
    dropPoint: Point | null = null,
    allowTapRelease = false,
  ): DropOutcome {
    this.fingers.delete(id);
    this.hovers.delete(id);
    return this.world.release(id, dropTarget, dropPoint, allowTapRelease);
  }

  releaseAll(): DropOutcome {
    this.fingers.clear();
    this.hovers.clear();
    return this.world.releaseAll();
  }
}
