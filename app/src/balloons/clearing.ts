import { BalloonWorld } from "./physics.js";
import { drawBalloons } from "./scene.js";
import { clearingLayout } from "./layout.js";
import type { BalloonArt } from "./scene.js";

interface Point { readonly x: number; readonly y: number }

/** The banner hangs above the bear; its source layout and physics stay intact. */
export class ClearingBalloons {
  readonly world: BalloonWorld;
  private readonly fingers = new Set<number>();

  constructor(private readonly art: BalloonArt) {
    this.world = new BalloonWorld(clearingLayout(art.manifest), 1);
  }

  draw(context: CanvasRenderingContext2D): void {
    drawBalloons(context, this.art, this.world);
  }

  /** Capture only an actual balloon or its immediate finger-width neighborhood. */
  touch(id: number, stage: Point, begin: boolean): boolean {
    const point = stage;
    if (begin) {
      const hit = this.world.bodies.some(body => body.letter.colliders.some(box => {
        const dx = Math.max(body.x + box.x - point.x, 0, point.x - body.x - box.x - box.width);
        const dy = Math.max(body.y + box.y - point.y, 0, point.y - body.y - box.y - box.height);
        return Math.hypot(dx, dy) < 32;
      }));
      if (!hit) return false;
      this.fingers.add(id);
    }
    if (!this.fingers.has(id)) return false;
    this.world.pointer(id, point);
    return true;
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
