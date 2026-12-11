import type { StagePoint } from "./layout.js";

/** A fingertip-sized dent; the outer ring and every point beyond it stay fixed. */
export function dent(point: StagePoint, centre: StagePoint, pressure: number): StagePoint {
  const dx = point.x - centre.x, dy = point.y - centre.y;
  const falloff = Math.max(0, 1 - (dx * dx + dy * dy) / (72 * 72));
  const pull = pressure * 0.48 * falloff * falloff;
  return { x: point.x - dx * pull, y: point.y - dy * pull };
}

/** One local press, attached to the bear rather than to the screen. */
export class Plush {
  private contact: { point: StagePoint; began: number; released: number } | null = null;

  press(point: StagePoint, seconds: number): void {
    this.contact = { point, began: seconds, released: Infinity };
  }

  release(seconds: number): void {
    if (this.contact !== null) this.contact.released = Math.min(this.contact.released, Math.max(seconds, this.contact.began + 0.12));
  }

  sample(seconds: number): { point: StagePoint; pressure: number } | null {
    if (this.contact === null) return null;
    const pressure = Math.min(1, (seconds - this.contact.began) / 0.12)
      * Math.min(1, Math.max(0, 1 - (seconds - this.contact.released) / 0.45));
    if (pressure <= 0) return null;
    return { point: this.contact.point, pressure: Math.min(1, pressure) };
  }
}

interface SpriteBox { readonly x: number; readonly y: number; readonly width: number; readonly height: number }

/** Draw the unchanged sprite outside the contact patch, and a continuous mesh inside it. */
export function drawPlush(c: CanvasRenderingContext2D, image: HTMLImageElement, box: SpriteBox,
  centre: StagePoint, pressure: number): void {
  const left = centre.x - 72, top = centre.y - 72;
  c.save();
  c.beginPath();
  c.rect(box.x - 144, box.y - 144, box.width + 288, box.height + 288);
  c.rect(left, top, 144, 144);
  c.clip("evenodd");
  c.drawImage(image, box.x, box.y, box.width, box.height);
  c.restore();
  for (let row = 0; row < 8; row++) {
    for (let column = 0; column < 8; column++) {
      const a = { x: left + column * 18, y: top + row * 18 };
      const b = { x: a.x + 18, y: a.y };
      const d = { x: a.x, y: a.y + 18 };
      const e = { x: b.x, y: d.y };
      triangle(c, image, box, a, b, d, centre, pressure);
      triangle(c, image, box, e, d, b, centre, pressure);
    }
  }
}

function triangle(c: CanvasRenderingContext2D, image: HTMLImageElement, box: SpriteBox,
  a: StagePoint, b: StagePoint, d: StagePoint, centre: StagePoint, pressure: number): void {
  const p = dent(a, centre, pressure), q = dent(b, centre, pressure), r = dent(d, centre, pressure);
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
