/** Registered facial artwork over a single held three-quarter drawing. */
import { headHeight, transitionHead } from "./turns.js";
import type { HeadTransition } from "./sequence.js";
import { featurePatch } from "./features.js";
import type { Feature } from "./features.js";
interface Expression {
  readonly left: Feature; readonly right: Feature;
  readonly strength: number;
}
// Pixel landmarks inspected on expressions.png (1536 by 1024). Source cells
// have different registration; never replace the master head or body with them.
const master: Expression = {
  strength: 1,
  left: { x: 272, y: 94, rx: 12, ry: 9 },
  right: { x: 310, y: 88, rx: 14, ry: 9 },
};
// A quarter source pixel is 0.20 scene pixels. Reuse the resting eye artwork so
// a glance does not replace her eyelids, lashes or eye shape with another drawing.
const glance = 0.25;
const features: Readonly<Record<number, Expression>> = {
  7: { strength: 1, left: { x: 762, y: 98, rx: 12, ry: 9 }, right: { x: 799, y: 93, rx: 14, ry: 9 } },
  8: { strength: 1, left: { x: 1253, y: 98, rx: 12, ry: 9 }, right: { x: 1289, y: 91, rx: 14, ry: 9 } },
  9: { strength: 0.5, left: { ...master.left, x: master.left.x + glance }, right: { ...master.right, x: master.right.x + glance } },
  11: { strength: 0.5, left: { ...master.left, x: master.left.x - glance }, right: { ...master.right, x: master.right.x - glance } },
};

export function drawFigure(c: CanvasRenderingContext2D, turns: HTMLImageElement | HTMLCanvasElement, expressions: HTMLImageElement | HTMLCanvasElement, frame: number, seconds: number, transition: HeadTransition | null = null): void {
  if (frame < 6 && (!Number.isInteger(frame) || frame < 0)) throw new Error("FAIRY_STUDY_TURN: A registered turn frame from zero through five is required.");
  const breath = Math.sin(seconds * Math.PI / 2.4) * 0.7;
  c.save(); c.translate(450, 580 - breath); c.scale(400 / 512, (400 + breath) / 512);
  c.save(); c.beginPath(); c.rect(0, headHeight, 512, 512 - headHeight); c.clip();
  c.drawImage(expressions, 0, 0, 512, 512, 0, 0, 512, 512);
  c.restore();
  const head = transition ?? { from: Math.min(frame, 6), to: Math.min(frame, 6), weight: 0 };
  c.drawImage(transitionHead(turns, expressions, head.from, head.to, head.weight), 0, 0);
  if (frame >= 6 && transition === null) {
    c.beginPath(); c.rect(0, 0, 512, headHeight); c.clip();
    const expression = features[frame];
    if (expression !== undefined) {
      c.globalAlpha *= expression.strength;
      for (const eye of [{ source: expression.left, target: master.left }, { source: expression.right, target: master.right }]) {
        const target = eye.target;
        c.drawImage(featurePatch(expressions, eye.source), target.x - target.rx, target.y - target.ry, target.rx * 2, target.ry * 2);
      }
    }
  }
  c.restore();
}
