/** Registered eyelid patches with feathered edges against the held face. */
export interface Feature {
  readonly x: number; readonly y: number;
  readonly rx: number; readonly ry: number;
}
const patches = new WeakMap<HTMLImageElement | HTMLCanvasElement, WeakMap<Feature, HTMLCanvasElement>>();

export function composeFeature(canvas: HTMLCanvasElement, image: HTMLImageElement | HTMLCanvasElement, source: Feature): void {
  const c = canvas.getContext("2d", { willReadFrequently: true });
  if (c === null) throw new Error("FAIRY_STUDY_FEATURE_CANVAS: Eyelid preparation requires a two-dimensional canvas.");
  canvas.width = source.rx * 2; canvas.height = source.ry * 2;
  c.drawImage(image, source.x - source.rx, source.y - source.ry, canvas.width, canvas.height, 0, 0, canvas.width, canvas.height);
  c.translate(source.rx, source.ry); c.scale(source.rx, source.ry);
  const mask = c.createRadialGradient(0, 0, 0.65, 0, 0, 1);
  mask.addColorStop(0, "#fff"); mask.addColorStop(1, "#fff0");
  c.globalCompositeOperation = "destination-in";
  c.fillStyle = mask; c.fillRect(-1, -1, 2, 2);
}

export function featurePatch(image: HTMLImageElement | HTMLCanvasElement, source: Feature): HTMLCanvasElement {
  let features = patches.get(image);
  if (features === undefined) { features = new WeakMap(); patches.set(image, features); }
  let patch = features.get(source);
  if (patch === undefined) {
    patch = document.createElement("canvas"); composeFeature(patch, image, source);
    features.set(source, patch);
  }
  return patch;
}
