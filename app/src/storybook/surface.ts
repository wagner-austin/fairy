/** Alpha-derived collision geometry, in the same coordinates as the painting. */
export interface Point { readonly x: number; readonly y: number }
export interface Placement { readonly height: number; readonly x: number; readonly y: number; readonly px: number; readonly py: number }
export const mushroomPlace: Placement = { height: 1150, x: 880, y: 1325, px: 0.68, py: 0.99 };
export const rockPlace: Placement = { height: 400, x: 720, y: 1335, px: 0.5, py: 1 };
export const rainSlant = 0.1;
export function mushroomAngle(seconds: number): number { return Math.sin(seconds * 0.52) * 0.002; }

export class Surface {
  readonly top: readonly Point[];
  readonly rim: readonly Point[];
  constructor(readonly image: HTMLImageElement, readonly placement: Placement, capFraction: number, canvas = document.createElement("canvas")) {
    if (!Number.isFinite(capFraction) || capFraction <= 0 || capFraction > 1) throw new Error("FAIRY_STUDY_SURFACE_RANGE: The sampled height fraction must be in (0, 1].");
    const c = canvas.getContext("2d", { willReadFrequently: true });
    if (c === null) throw new Error("FAIRY_STUDY_SURFACE_CANVAS: Rain collision needs a two-dimensional canvas.");
    canvas.width = image.width; canvas.height = image.height;
    c.drawImage(image, 0, 0);
    const pixels = c.getImageData(0, 0, image.width, image.height).data;
    const columns = new Map<number, { readonly first: number; readonly last: number }>();
    for (const [i, alpha] of pixels.entries()) {
      if (i % 4 !== 3 || alpha < 128) continue;
      const pixel = Math.floor(i / 4); const x = pixel % image.width; const y = Math.floor(pixel / image.width);
      if (y >= image.height * capFraction) continue;
      const column = columns.get(x);
      columns.set(x, { first: column === undefined ? y : column.first, last: y });
    }
    const ordered = [...columns].sort(([a], [b]) => a - b);
    const top = ordered.map(([x, column]) => ({ x, y: column.first }));
    const rim = ordered.map(([x, column]) => ({ x, y: column.last + 1 }));
    if (top.length < 2) throw new Error("FAIRY_STUDY_SURFACE_EMPTY: The painting has no solid rain-catching surface.");
    this.top = top; this.rim = rim;
  }

  point(point: Point, angle: number): Point {
    const placement = this.placement;
    const scale = placement.height / this.image.height;
    const x = (point.x - this.image.width * placement.px) * scale;
    const y = (point.y - this.image.height * placement.py) * scale;
    return { x: placement.x + x * Math.cos(angle) - y * Math.sin(angle), y: placement.y + x * Math.sin(angle) + y * Math.cos(angle) };
  }

  /** First intersection along each slanted rain path u = x - slant*y. */
  roof(angle: number, slant: number): ReadonlyMap<number, Point> {
    const roof = new Map<number, Point>();
    let previous: Point | null = null;
    for (const sample of this.top) {
      const point = this.point(sample, angle);
      if (previous !== null) {
        const a = previous.x - previous.y * slant; const b = point.x - point.y * slant;
        for (let u = Math.ceil(Math.min(a, b)); u <= Math.floor(Math.max(a, b)); u += 1) {
          const y = b === a ? Math.min(previous.y, point.y) : previous.y + (point.y - previous.y) * (u - a) / (b - a);
          const old = roof.get(u);
          if (old === undefined || y < old.y) roof.set(u, { x: u + y * slant, y });
        }
      }
      previous = point;
    }
    return roof;
  }
}
