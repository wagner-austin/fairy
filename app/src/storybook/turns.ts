/** Head layers registered to the held drawing; seated anatomy never comes from a turn. */
const cell = 512;
export const headHeight = 200;
const layers = new WeakMap<HTMLImageElement | HTMLCanvasElement, WeakMap<HTMLImageElement | HTMLCanvasElement, HTMLCanvasElement>>();
const transitions = new WeakMap<HTMLCanvasElement, HTMLCanvasElement>();

/** Prepare six turn layers and the exact held head, including the hair/neck overlap. */
export function composeTurns(canvas: HTMLCanvasElement, turns: HTMLImageElement | HTMLCanvasElement, expressions: HTMLImageElement | HTMLCanvasElement): void {
  const c = canvas.getContext("2d", { willReadFrequently: true });
  if (c === null) throw new Error("FAIRY_STUDY_HEAD_CANVAS: Head composition requires a two-dimensional canvas.");
  canvas.width = cell * 7; canvas.height = headHeight;
  c.drawImage(expressions, 0, 0, cell, headHeight, cell * 6, 0, cell, headHeight);
  // Alpha-128 source bounds measured on turns-v2.png's 362-pixel square cells.
  const bounds = [
    { left: 12, width: 343 }, { left: 11, width: 344 }, { left: 12, width: 343 },
    { left: 12, width: 344 }, { left: 12, width: 343 }, { left: 12, width: 343 },
  ];
  for (const [frame, bound] of bounds.entries()) {
    // Measured endpoint eye centers after silhouette registration were (270,101)
    // and (309,94), versus master (272,94)/(310,88). Register crown and eye line,
    // not the lower body's bounds: the generated head was too tall.
    const width = 465 * 362 / bound.width; const height = 492 * 362 / 353 * 0.925;
    const x = 30.5 - bound.left * width / 362; const y = 9 - 7 * height / 362;
    // The last two drawings settle toward the exact held head. Only this
    // head layer blends: the body and feet do not dissolve or move.
    const settle = Math.max(0, (frame - 3) / 3);
    for (let row = 0; row < headHeight; row += 1) {
      const overlap = Math.max(0, (row - 140) / 59);
      const smooth = overlap * overlap * (3 - 2 * overlap);
      const held = settle + (1 - settle) * smooth;
      c.save(); c.translate(frame * cell, 0);
      c.beginPath(); c.rect(0, row, cell, 1); c.clip();
      c.globalAlpha = 1 - held;
      c.drawImage(turns, (frame % 4) * turns.width / 4, Math.floor(frame / 4) * turns.height / 3,
        turns.width / 4, turns.height / 3, x, y, width, height);
      // Add premultiplied contributions instead of source-over, which would
      // darken a partially transparent join. The weights always sum to one.
      c.globalCompositeOperation = "lighter"; c.globalAlpha = held;
      c.drawImage(expressions, 0, 0, cell, cell, 0, 0, cell, cell);
      c.restore();
    }
  }
}

export function headLayers(turns: HTMLImageElement | HTMLCanvasElement, expressions: HTMLImageElement | HTMLCanvasElement): HTMLCanvasElement {
  let masters = layers.get(turns);
  if (masters === undefined) { masters = new WeakMap(); layers.set(turns, masters); }
  let atlas = masters.get(expressions);
  if (atlas === undefined) {
    atlas = document.createElement("canvas"); composeTurns(atlas, turns, expressions);
    masters.set(expressions, atlas);
  }
  return atlas;
}

/** Blend only the registered head, preserving premultiplied edge opacity. */
export function composeHeadTransition(canvas: HTMLCanvasElement, atlas: HTMLCanvasElement, from: number, to: number, weight: number): void {
  const c = canvas.getContext("2d", { willReadFrequently: true });
  if (c === null) throw new Error("FAIRY_STUDY_TRANSITION_CANVAS: Head interpolation requires a two-dimensional canvas.");
  canvas.width = cell; canvas.height = headHeight;
  const blend = Math.round(weight * 255) / 255;
  for (const { frame, alpha } of [{ frame: from, alpha: 1 - blend }, { frame: to, alpha: blend }]) {
    c.globalAlpha = alpha; c.globalCompositeOperation = "lighter";
    c.drawImage(atlas, frame * cell, 0, cell, headHeight, 0, 0, cell, headHeight);
  }
}

export function transitionHead(turns: HTMLImageElement | HTMLCanvasElement, expressions: HTMLImageElement | HTMLCanvasElement, from: number, to: number, weight: number): HTMLCanvasElement {
  const atlas = headLayers(turns, expressions);
  let canvas = transitions.get(atlas);
  if (canvas === undefined) { canvas = document.createElement("canvas"); transitions.set(atlas, canvas); }
  composeHeadTransition(canvas, atlas, from, to, weight);
  return canvas;
}
