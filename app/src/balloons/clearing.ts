import { BalloonWorld } from "./physics.js";
import { drawBalloons } from "./scene.js";
import type { BalloonArt } from "./scene.js";

interface Point { readonly x: number; readonly y: number }

/** The banner hangs above the bear; its source layout and physics stay intact. */
export class ClearingBalloons {
  readonly world: BalloonWorld;
  private readonly fingers = new Set<number>();
  private readonly scale = 0.46;
  private readonly left = 524;
  private readonly top = -25;

  constructor(private readonly art: BalloonArt) {
    this.world = new BalloonWorld(art.manifest);
  }

  draw(context: CanvasRenderingContext2D): void {
    context.save();
    context.translate(this.left, this.top);
    context.scale(this.scale, this.scale);
    drawBalloons(context, this.art, this.world);
    context.restore();
  }

  /** Capture only an actual balloon or its immediate finger-width neighborhood. */
  touch(id: number, stage: Point, begin: boolean): boolean {
    const point = { x: (stage.x - this.left) / this.scale, y: (stage.y - this.top) / this.scale };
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
