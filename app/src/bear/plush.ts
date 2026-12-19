import type { StagePoint } from "./layout.js";

/** Radius of the local plush dent in stage pixels; patch, mesh, clip, shadow and scene layer derive from it. */
export const PLUSH_RADIUS = 36;
/** Width and height of the offscreen plush contact patch in stage pixels. */
export const PLUSH_PATCH = PLUSH_RADIUS * 2;
/** Seconds from pointerdown to full dent depth. */
export const PLUSH_PRESS_SECONDS = 0.03;
/** Seconds from pointerup to full release. */
export const PLUSH_RELEASE_SECONDS = 0.095;
/** Peak inward pull along X (stage px) at full pressure. */
export const PLUSH_INWARD_X = 7.5;
/** Peak inward pull along Y (stage px) at full pressure. */
export const PLUSH_INWARD_Y = 5;
/** Downward bias added to inward pull along Y (stage px) at full pressure. */
export const PLUSH_INWARD_Y_BIAS = 2;
/** Peak radial occlusion shadow alpha at full pressure. */
export const PLUSH_SHADOW_ALPHA = 0.055;

const MESH_CELLS = 8;
const MESH_STEP = PLUSH_PATCH / MESH_CELLS;
const LOCAL_COMPRESSION = 0.12;
const SHADOW_OFFSET_Y = (PLUSH_RADIUS * 1.75) / 18;
const SHADOW_INNER_RADIUS = PLUSH_RADIUS / 18;
const SHADOW_OUTER_RADIUS = (PLUSH_RADIUS * 11) / 18;

/** A fingertip-sized dent; the outer ring and every point beyond it stay fixed. */
export function dent(point: StagePoint, centre: StagePoint, pressure: number, inward: StagePoint): StagePoint {
  const dx = point.x - centre.x, dy = point.y - centre.y;
  const falloff = Math.max(0, 1 - (dx * dx + dy * dy) / (PLUSH_RADIUS * PLUSH_RADIUS));
  const pull = pressure * falloff * falloff;
  // Move fur into the body, with only a small local compression. A strong
  // radial lens stretches the surrounding fur and reads as an inflated bubble.
  return { x: point.x + (inward.x - dx * LOCAL_COMPRESSION) * pull, y: point.y + (inward.y - dy * LOCAL_COMPRESSION) * pull };
}

/** One local press, attached to the bear rather than to the screen. */
export class Plush {
  private contact: { point: StagePoint; began: number; released: number } | null = null;

  press(point: StagePoint, seconds: number): void {
    this.contact = { point, began: seconds, released: Infinity };
  }

  release(seconds: number): void {
    if (this.contact !== null) this.contact.released = Math.min(this.contact.released, Math.max(seconds, this.contact.began + PLUSH_PRESS_SECONDS));
  }

  sample(seconds: number): { point: StagePoint; pressure: number } | null {
    if (this.contact === null) return null;
    const pressure = Math.min(1, (seconds - this.contact.began) / PLUSH_PRESS_SECONDS)
      * Math.min(1, Math.max(0, 1 - (seconds - this.contact.released) / PLUSH_RELEASE_SECONDS));
    if (pressure <= 0) return null;
    return { point: this.contact.point, pressure: Math.min(1, pressure) };
  }
}

interface SpriteBox { readonly x: number; readonly y: number; readonly width: number; readonly height: number }

/** Draw the unchanged sprite outside the contact patch, and a continuous mesh inside it. */
export function drawPlush(c: CanvasRenderingContext2D, image: HTMLImageElement, box: SpriteBox,
  centre: StagePoint, pressure: number, layer: CanvasRenderingContext2D): void {
  if (layer.canvas.width !== PLUSH_PATCH || layer.canvas.height !== PLUSH_PATCH) {
    throw new Error(`FAIRY_BEAR_PLUSH_LAYER: Expected ${String(PLUSH_PATCH)}x${String(PLUSH_PATCH)} plush layer, got ${String(layer.canvas.width)}x${String(layer.canvas.height)}.`);
  }
  const left = centre.x - PLUSH_RADIUS, top = centre.y - PLUSH_RADIUS;
  const dx = box.x + box.width / 2 - centre.x, dy = box.y + box.height * 0.62 - centre.y;
  const length = Math.max(24, Math.hypot(dx, dy));
  const inward = { x: dx / length * PLUSH_INWARD_X, y: dy / length * PLUSH_INWARD_Y + PLUSH_INWARD_Y_BIAS };
  c.save();
  c.beginPath();
  c.rect(box.x - PLUSH_PATCH, box.y - PLUSH_PATCH, box.width + PLUSH_PATCH * 2, box.height + PLUSH_PATCH * 2);
  c.rect(left, top, PLUSH_PATCH, PLUSH_PATCH);
  c.clip("evenodd");
  c.drawImage(image, box.x, box.y, box.width, box.height);
  c.restore();
  layer.setTransform(1, 0, 0, 1, 0, 0);
  layer.clearRect(0, 0, PLUSH_PATCH, PLUSH_PATCH);
  layer.translate(-left, -top);
  // Adjacent antialiased triangles contribute their coverage instead of
  // repeatedly attenuating it (which would print a visible mesh on the fur).
  layer.globalCompositeOperation = "lighter";
  for (let row = 0; row < MESH_CELLS; row++) {
    for (let column = 0; column < MESH_CELLS; column++) {
      const a = { x: left + column * MESH_STEP, y: top + row * MESH_STEP };
      const b = { x: a.x + MESH_STEP, y: a.y };
      const d = { x: a.x, y: a.y + MESH_STEP };
      const e = { x: b.x, y: d.y };
      triangle(layer, image, box, a, b, d, centre, pressure, inward);
      triangle(layer, image, box, e, d, b, centre, pressure, inward);
    }
  }
  // Subtle warm occlusion softens the recessed fur, strongest on the upper side.
  // Mask it to the deformed sprite so touching a silhouette never paints the clearing.
  layer.globalCompositeOperation = "source-atop";
  const shadow = layer.createRadialGradient(
    centre.x, centre.y - SHADOW_OFFSET_Y, SHADOW_INNER_RADIUS,
    centre.x, centre.y, SHADOW_OUTER_RADIUS,
  );
  shadow.addColorStop(0, `rgba(68, 38, 18, ${String(pressure * PLUSH_SHADOW_ALPHA)})`);
  shadow.addColorStop(1, "rgba(68, 38, 18, 0)");
  layer.fillStyle = shadow;
  layer.fillRect(left, top, PLUSH_PATCH, PLUSH_PATCH);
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
