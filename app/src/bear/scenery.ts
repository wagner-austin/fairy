/** The clearing's moving scenery: swaying cut-outs and dust drifting in the sun shafts. */
import type { Cutout } from "./layout.js";
import { breeze } from "../breeze.js";

/** The part of the stage the sun shafts cross, where dust shows. */
const SHAFTS = { left: 560, top: 70, width: 580, height: 540 } as const;

interface Mote { readonly x: number; readonly y: number; readonly radius: number; readonly driftX: number; readonly driftY: number; readonly phase: number }

// Spread evenly with no rows or diagonals: the two steps are the plastic number's first and second
// inverse powers, which fill a rectangle the way the golden ratio fills a line.
const MOTES: readonly Mote[] = Array.from({ length: 40 }, (_, index) => ({
  x: SHAFTS.width * (index * 0.7548776662 % 1),
  y: SHAFTS.height * (index * 0.569840291 % 1),
  radius: 0.9 + 1.4 * (index * 0.27 % 1),
  driftX: 3 + 5 * (index * 0.73 % 1),
  driftY: -2 - 4 * (index * 0.49 % 1),
  phase: index * 1.7,
}));

/**
 * Draw one cut-out, leaning about the point it is held by.
 *
 * @param c - The canvas to draw on, already scaled to stage pixels.
 * @param picture - The cut-out's painting.
 * @param cutout - Where it stands and how it sways.
 * @param seconds - The time in the scene.
 */
export function drawCutout(c: CanvasRenderingContext2D, picture: HTMLImageElement, cutout: Cutout, seconds: number): void {
  const width = picture.naturalWidth * cutout.height / picture.naturalHeight;
  c.save();
  c.translate(cutout.x, cutout.y);
  c.rotate(cutout.sway * Math.sin(2 * Math.PI * seconds / cutout.period));
  if (cutout.mirrored) c.scale(-1, 1);
  c.drawImage(picture, -cutout.pivotX * width, -cutout.pivotY * cutout.height, width, cutout.height);
  c.restore();
}

/**
 * Draw the dust in the sun shafts.
 *
 * @param c - The canvas to draw on, already scaled to stage pixels.
 * @param seconds - The time in the scene.
 */
export function drawMotes(c: CanvasRenderingContext2D, seconds: number): void {
  c.save();
  // Amber, like pollen: the shafts are painted nearly white, and a pale speck would not show on them.
  c.fillStyle = "#d9962e";
  for (const mote of MOTES) {
    // Each drifts up and across and comes round again at the far edge.
    const x = SHAFTS.left + ((mote.x + mote.driftX * seconds) % SHAFTS.width + SHAFTS.width) % SHAFTS.width;
    const y = SHAFTS.top + ((mote.y + mote.driftY * seconds) % SHAFTS.height + SHAFTS.height) % SHAFTS.height;
    c.globalAlpha = 0.15 + 0.35 * (0.5 + 0.5 * Math.sin(seconds * 0.9 + mote.phase));
    c.beginPath();
    c.arc(x, y, mote.radius, 0, 2 * Math.PI);
    c.fill();
  }
  c.restore();
}

/** Sparse small leaves turn slowly through the clearing's breeze. */
export function drawLeaves(c: CanvasRenderingContext2D, seconds: number): void {
  for (let index = 0; index < 7; index++) {
    const phase = index * 2.4;
    const gust = breeze(seconds, phase);
    const x = (index * 257 + seconds * (7 + index * 0.4)) % 1700 - 50;
    const y = 80 + (index * 79 + seconds * 2.8) % 470;
    c.save();
    c.translate(x + gust.x * 2, y + gust.y * 3);
    c.rotate(phase + seconds * 0.32);
    c.scale(0.35 + 0.65 * Math.abs(Math.sin(seconds * 0.5 + phase)), 1);
    c.globalAlpha = 0.45;
    c.fillStyle = index % 2 === 0 ? "#777248" : "#9a7748";
    c.beginPath();
    c.moveTo(-7, 0);
    c.quadraticCurveTo(0, -5, 7, 0);
    c.quadraticCurveTo(0, 5, -7, 0);
    c.fill();
    c.restore();
  }
}
