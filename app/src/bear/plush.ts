import type { StagePoint } from "./layout.js";

/** A fingertip-sized dent; the outer ring and every point beyond it stay fixed. */
export function dent(point: StagePoint, centre: StagePoint, pressure: number, inward: StagePoint): StagePoint {
  const dx = point.x - centre.x, dy = point.y - centre.y;
  const falloff = Math.max(0, 1 - (dx * dx + dy * dy) / (72 * 72));
  const pull = pressure * falloff * falloff;
  // Move fur into the body, with only a small local compression. A strong
  // radial lens stretches the surrounding fur and reads as an inflated bubble.
  return { x: point.x + (inward.x - dx * 0.12) * pull, y: point.y + (inward.y - dy * 0.12) * pull };
}

const PRESS_SECONDS = 0.06;
const RELEASE_SECONDS = 0.22;

/** One local press, attached to the bear rather than to the screen. */
export class Plush {
  private contact: { point: StagePoint; began: number; released: number } | null = null;

  press(point: StagePoint, seconds: number): void {
    this.contact = { point, began: seconds, released: Infinity };
  }

  release(seconds: number): void {
    if (this.contact !== null) this.contact.released = Math.min(this.contact.released, Math.max(seconds, this.contact.began + PRESS_SECONDS));
  }

  sample(seconds: number): { point: StagePoint; pressure: number } | null {
    if (this.contact === null) return null;
    const pressure = Math.min(1, (seconds - this.contact.began) / PRESS_SECONDS)
      * Math.min(1, Math.max(0, 1 - (seconds - this.contact.released) / RELEASE_SECONDS));
    if (pressure <= 0) return null;
    return { point: this.contact.point, pressure: Math.min(1, pressure) };
  }
}

interface SpriteBox { readonly x: number; readonly y: number; readonly width: number; readonly height: number }

/** Draw the unchanged sprite outside the contact patch, and a continuous mesh inside it. */
export function drawPlush(c: CanvasRenderingContext2D, image: HTMLImageElement, box: SpriteBox,
  centre: StagePoint, pressure: number, layer: CanvasRenderingContext2D): void {
  const left = centre.x - 72, top = centre.y - 72;
  const dx = box.x + box.width / 2 - centre.x, dy = box.y + box.height * 0.62 - centre.y;
  const length = Math.max(24, Math.hypot(dx, dy));
  const inward = { x: dx / length * 15, y: dy / length * 10 + 4 };
  c.save();
  c.beginPath();
  c.rect(box.x - 144, box.y - 144, box.width + 288, box.height + 288);
  c.rect(left, top, 144, 144);
  c.clip("evenodd");
  c.drawImage(image, box.x, box.y, box.width, box.height);
  c.restore();
  layer.setTransform(1, 0, 0, 1, 0, 0);
  layer.clearRect(0, 0, 144, 144);
  layer.translate(-left, -top);
  // Adjacent antialiased triangles contribute their coverage instead of
  // repeatedly attenuating it (which would print a visible mesh on the fur).
  layer.globalCompositeOperation = "lighter";
  for (let row = 0; row < 8; row++) {
    for (let column = 0; column < 8; column++) {
      const a = { x: left + column * 18, y: top + row * 18 };
      const b = { x: a.x + 18, y: a.y };
      const d = { x: a.x, y: a.y + 18 };
      const e = { x: b.x, y: d.y };
      triangle(layer, image, box, a, b, d, centre, pressure, inward);
      triangle(layer, image, box, e, d, b, centre, pressure, inward);
    }
  }
  // Subtle warm occlusion softens the recessed fur, strongest on the upper side.
  // Mask it to the deformed sprite so touching a silhouette never paints the clearing.
  layer.globalCompositeOperation = "source-atop";
  const shadow = layer.createRadialGradient(centre.x, centre.y - 7, 4, centre.x, centre.y, 44);
  shadow.addColorStop(0, `rgba(68, 38, 18, ${String(pressure * 0.11)})`);
  shadow.addColorStop(1, "rgba(68, 38, 18, 0)");
  layer.fillStyle = shadow;
  layer.fillRect(left, top, 144, 144);
  layer.globalCompositeOperation = "source-over";
  c.drawImage(layer.canvas, left, top);
}

function triangle(c: CanvasRenderingContext2D, image: HTMLImageElement, box: SpriteBox,
  a: StagePoint, b: StagePoint, d: StagePoint, centre: StagePoint, pressure: number, inward: StagePoint): void {
  const p = dent(a, centre, pressure, inward), q = dent(b, centre, pressure, inward), r = dent(d, centre, pressure, inward);
  const xx = (q.x - p.x) / (b.x - a.x), yx = (q.y - p.y) / (b.x - a.x);
  const xy = (r.x - p.x) / (d.y - a.y), yy = (r.y - p.y) / (d.y - a.y);
  c.save();
  c.beginPath();
  c.moveTo(p.x, p.y); c.lineTo(q.x, q.y); c.lineTo(r.x, r.y); c.closePath();
  c.clip();
  c.transform(xx, yx, xy, yy, p.x - xx * a.x - xy * a.y, p.y - yx * a.x - yy * a.y);
  c.drawImage(image, box.x, box.y, box.width, box.height);
  c.restore();
}
