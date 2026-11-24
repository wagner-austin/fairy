/** Registered facial artwork over a single held three-quarter drawing. */
import { headHeight, headLayers } from "./turns.js";
interface Feature {
  readonly x: number; readonly y: number;
  readonly rx: number; readonly ry: number;
}
interface Expression {
  readonly left: Feature; readonly right: Feature; readonly mouth: Feature;
  readonly strength: number;
}
// Pixel landmarks inspected on expressions.png (1536 by 1024). Source cells
// have different registration; never replace the master head or body with them.
const master: Expression = {
  strength: 1,
  left: { x: 272, y: 94, rx: 12, ry: 9 },
  right: { x: 310, y: 88, rx: 14, ry: 9 },
  mouth: { x: 294, y: 129, rx: 18, ry: 9 },
};
// A quarter source pixel is 0.20 scene pixels. Reuse the resting eye artwork so
// a glance does not replace her eyelids, lashes or eye shape with another drawing.
const glance = 0.25;
const features: Readonly<Record<number, Expression>> = {
  7: { strength: 1, left: { x: 762, y: 98, rx: 12, ry: 9 }, right: { x: 799, y: 93, rx: 14, ry: 9 }, mouth: master.mouth },
  8: { strength: 1, left: { x: 1253, y: 98, rx: 12, ry: 9 }, right: { x: 1289, y: 91, rx: 14, ry: 9 }, mouth: master.mouth },
  9: { strength: 0.5, left: { ...master.left, x: master.left.x + glance }, right: { ...master.right, x: master.right.x + glance }, mouth: master.mouth },
  10: { strength: 1, left: master.left, right: master.right, mouth: { x: 786, y: 640, rx: 18, ry: 9 } },
  11: { strength: 0.5, left: { ...master.left, x: master.left.x - glance }, right: { ...master.right, x: master.right.x - glance }, mouth: master.mouth },
};

function feature(c: CanvasRenderingContext2D, image: HTMLImageElement, source: Feature, target: Feature): void {
  if (source === target) return;
  c.save(); c.beginPath();
  c.ellipse(target.x, target.y, target.rx, target.ry, 0, 0, Math.PI * 2); c.clip();
  c.drawImage(image, source.x - source.rx, source.y - source.ry, source.rx * 2, source.ry * 2,
    target.x - target.rx, target.y - target.ry, target.rx * 2, target.ry * 2);
  c.restore();
}

export function drawFigure(c: CanvasRenderingContext2D, turns: HTMLImageElement, expressions: HTMLImageElement, frame: number, seconds: number): void {
  if (frame < 6 && (!Number.isInteger(frame) || frame < 0)) throw new Error("FAIRY_STUDY_TURN: A registered turn frame from zero through five is required.");
  const breath = Math.sin(seconds * Math.PI / 2.4) * 0.7;
  c.save(); c.translate(450, 580 - breath); c.scale(400 / 512, (400 + breath) / 512);
  c.save(); c.beginPath(); c.rect(0, headHeight, 512, 512 - headHeight); c.clip();
  c.drawImage(expressions, 0, 0, 512, 512, 0, 0, 512, 512);
  c.restore();
  if (frame < 6) {
    c.drawImage(headLayers(turns, expressions), frame * 512, 0, 512, headHeight, 0, 0, 512, headHeight);
  } else {
    c.beginPath(); c.rect(0, 0, 512, headHeight); c.clip();
    c.drawImage(expressions, 0, 0, 512, 512, 0, 0, 512, 512);
    const expression = features[frame];
    if (expression !== undefined) {
      c.globalAlpha *= expression.strength;
      feature(c, expressions, expression.left, master.left);
      feature(c, expressions, expression.right, master.right);
      feature(c, expressions, expression.mouth, master.mouth);
    }
  }
  c.restore();
}
