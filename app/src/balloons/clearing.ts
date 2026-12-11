import { BalloonWorld } from "./physics.js";
import type { TouchOutcome } from "./physics.js";
import { drawBalloons } from "./scene.js";
import type { BalloonArt, BalloonLayer } from "./scene.js";
import { clearingLayout } from "./layout.js";

interface Point { readonly x: number; readonly y: number }

/** The banner hangs above the bear; its source layout, swaying heart string, and physics stay intact. */
export class ClearingBalloons {
  readonly world: BalloonWorld;
  private readonly fingers = new Set<number>();

  constructor(private readonly art: BalloonArt) {
    this.world = new BalloonWorld(clearingLayout(art.manifest), 1);
  }

  draw(context: CanvasRenderingContext2D, layer: BalloonLayer): void {
    drawBalloons(context, this.art, this.world, true, layer);
  }

  /** Capture an actual balloon or its immediate finger-width neighborhood. */
  touch(id: number, stage: Point, begin: boolean): TouchOutcome {
    if (begin) {
      const outcome = this.world.tapDown(id, stage);
      if (outcome === "pushed") this.fingers.add(id);
      return outcome;
    }
    if (!this.fingers.has(id)) return "none";
    this.world.pointer(id, stage);
    return "pushed";
  }

  release(id: number): void {
    this.fingers.delete(id);
    this.world.release(id);
  }

  releaseAll(): void {
    this.fingers.clear();
    this.world.releaseAll();
  }
}
