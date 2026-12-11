import type { Point } from "./rotation.js";
import type { BalloonString, Spline } from "./string.js";

interface Sample { readonly x: number; readonly y: number; readonly tx: number; readonly ty: number; readonly s: number }

interface SampledPath {
  readonly first: Sample;
  readonly last: Sample;
  readonly samples: readonly Sample[];
}

function toSamples(start: Point, raw: readonly Point[]): SampledPath {
  const samples: Sample[] = [];
  let arc = 0;
  let before = start;
  let first: Sample = { x: start.x, y: start.y, tx: 0, ty: 1, s: 0 };
  let last: Sample = first;
  for (const [index, pt] of raw.entries()) {
    if (index > 0) arc += Math.hypot(pt.x - before.x, pt.y - before.y);
    const after = raw[index + 1] ?? pt;
    const dx = after.x - before.x;
    const dy = after.y - before.y;
    const len = Math.max(1e-6, Math.hypot(dx, dy));
    const sample: Sample = { x: pt.x, y: pt.y, tx: dx / len, ty: dy / len, s: arc };
    if (index === 0) first = sample;
    last = sample;
    samples.push(sample);
    before = pt;
  }
  return { first, last, samples };
}

function sampleMainSpline(spline: Spline): SampledPath {
  const raw: Point[] = [spline.head];
  let prev = spline.head;
  for (const curve of spline.curves) {
    for (let step = 1; step <= 8; step++) {
      const t = step / 8;
      const u = 1 - t;
      raw.push({
        x: u * u * prev.x + 2 * u * t * curve.cx + t * t * curve.x,
        y: u * u * prev.y + 2 * u * t * curve.cy + t * t * curve.y,
      });
    }
    prev = { x: curve.x, y: curve.y };
  }
  raw.push(spline.tail);
  return toSamples(spline.head, raw);
}

function sampleTail(start: Point, dangle: readonly Point[]): SampledPath {
  const raw: Point[] = [start];
  let prev = start;
  for (const [index, pt] of dangle.entries()) {
    const next = dangle[index + 1];
    const target = next === undefined ? pt : { x: (pt.x + next.x) / 2, y: (pt.y + next.y) / 2 };
    for (let step = 1; step <= 6; step++) {
      const t = step / 6;
      const u = 1 - t;
      raw.push({
        x: u * u * prev.x + 2 * u * t * pt.x + t * t * target.x,
        y: u * u * prev.y + 2 * u * t * pt.y + t * t * target.y,
      });
    }
    prev = target;
  }
  return toSamples(start, raw);
}

function strokeOffset(ctx: CanvasRenderingContext2D, samples: readonly Sample[], ox: number, oy: number): void {
  ctx.beginPath();
  for (const [index, pt] of samples.entries()) {
    if (index === 0) ctx.moveTo(pt.x + ox, pt.y + oy);
    else ctx.lineTo(pt.x + ox, pt.y + oy);
  }
  ctx.stroke();
}

function strokeHelicalPly(
  ctx: CanvasRenderingContext2D,
  samples: readonly Sample[],
  phase: number,
  amp: number,
  ox: number,
  oy: number,
): void {
  ctx.beginPath();
  for (const [index, pt] of samples.entries()) {
    const nx = -pt.ty;
    const ny = pt.tx;
    const wave = Math.sin(pt.s * 0.44 + phase) * amp;
    const x = pt.x + nx * wave + ox;
    const y = pt.y + ny * wave + oy;
    if (index === 0) ctx.moveTo(x, y);
    else ctx.lineTo(x, y);
  }
  ctx.stroke();
}

function drawRopeBody(ctx: CanvasRenderingContext2D, samples: readonly Sample[]): void {
  // Grounded soft drop shadow + contact shadow lifting the braided rope cleanly off the scene.
  ctx.strokeStyle = "rgba(22, 16, 10, 0.24)";
  ctx.lineWidth = 5.4;
  strokeOffset(ctx, samples, 2.4, 3.0);
  ctx.strokeStyle = "rgba(28, 20, 12, 0.30)";
  ctx.lineWidth = 4.3;
  strokeOffset(ctx, samples, 1.1, 1.5);

  // Shaded twisted valley recess core between the overlapping cotton plies.
  ctx.strokeStyle = "rgba(74, 52, 34, 0.94)";
  ctx.lineWidth = 4.1;
  strokeOffset(ctx, samples, 0.35, 0.4);

  // Intertwined dual helical cotton twine strands (oatmeal + raw cream cotton) with sunlight rim.
  ctx.strokeStyle = "rgba(196, 170, 132, 0.99)";
  ctx.lineWidth = 2.35;
  strokeHelicalPly(ctx, samples, 0, 1.12, 0, 0);
  ctx.strokeStyle = "rgba(224, 202, 168, 0.99)";
  ctx.lineWidth = 2.35;
  strokeHelicalPly(ctx, samples, Math.PI, 1.12, -0.15, -0.15);
  ctx.strokeStyle = "rgba(255, 250, 236, 0.82)";
  ctx.lineWidth = 0.95;
  strokeHelicalPly(ctx, samples, Math.PI, 1.12, -0.65, -0.65);

  // Over/under ply-crossing tuck shadows, spun-fiber sheen, and fuzzy sunlit cotton wisps.
  let nextTwist = 4.2;
  let twistIndex = 0;
  for (const pt of samples) {
    if (pt.s < nextTwist) continue;
    const nx = -pt.ty;
    const ny = pt.tx;
    ctx.strokeStyle = "rgba(62, 40, 22, 0.62)";
    ctx.lineWidth = 1.25;
    ctx.beginPath();
    ctx.moveTo(pt.x - nx * 1.9 - pt.tx * 1.6, pt.y - ny * 1.9 - pt.ty * 1.6);
    ctx.lineTo(pt.x + nx * 1.9 + pt.tx * 1.6, pt.y + ny * 1.9 + pt.ty * 1.6);
    ctx.stroke();

    ctx.strokeStyle = "rgba(255, 249, 234, 0.72)";
    ctx.lineWidth = 1.0;
    ctx.beginPath();
    ctx.moveTo(pt.x - nx * 1.5 - pt.tx * 0.4, pt.y - ny * 1.5 - pt.ty * 0.4);
    ctx.lineTo(pt.x + nx * 1.1 + pt.tx * 1.5, pt.y + ny * 1.1 + pt.ty * 1.5);
    ctx.stroke();

    if (twistIndex % 2 === 0) {
      const side = Math.sin(twistIndex * 12.9898) >= 0 ? 1 : -1;
      const wispLen = 3.2 + Math.abs(Math.sin(twistIndex * 4.13)) * 2.2;
      ctx.strokeStyle = "rgba(248, 236, 212, 0.52)";
      ctx.lineWidth = 0.65;
      ctx.beginPath();
      ctx.moveTo(pt.x + nx * side * 1.6, pt.y + ny * side * 1.6);
      ctx.lineTo(pt.x + nx * side * wispLen + pt.tx * 1.8, pt.y + ny * side * wispLen + pt.ty * 1.8);
      ctx.stroke();
    }
    nextTwist = pt.s + 6.8;
    twistIndex += 1;
  }
}

function drawTwineBowLoop(
  ctx: CanvasRenderingContext2D,
  kx: number,
  ky: number,
  nx: number,
  ny: number,
  tx: number,
  ty: number,
  side: number,
): void {
  const c1x = kx + nx * side * 11.5 - tx * 5.0;
  const c1y = ky + ny * side * 11.5 - ty * 5.0;
  const c2x = kx + nx * side * 12.0 + tx * 5.5;
  const c2y = ky + ny * side * 12.0 + ty * 5.5;
  ctx.beginPath();
  ctx.moveTo(kx + nx * side * 2.0, ky + ny * side * 2.0);
  ctx.bezierCurveTo(c1x, c1y, c2x, c2y, kx + nx * side * 2.2 + tx * 1.4, ky + ny * side * 2.2 + ty * 1.4);
  ctx.stroke();
}

/** Draw the crimped metallic foil balloon neck and tied cotton twine bow/knot directly over the heart tip. */
export function drawNeckTie(ctx: CanvasRenderingContext2D, rope: BalloonString): void {
  const top = sampleMainSpline(rope.spline()).first;
  const nx = -top.ty;
  const ny = top.tx;
  const angle = Math.atan2(ny, nx);
  ctx.save();
  ctx.lineCap = "round";
  ctx.lineJoin = "round";

  // Crimped ruby-magenta metallic foil inflation neck tab emerging directly from the bottom point of the heart.
  ctx.fillStyle = "rgba(86, 6, 38, 0.99)";
  ctx.beginPath();
  ctx.moveTo(top.x - nx * 5.6 - top.tx * 3.8, top.y - ny * 5.6 - top.ty * 3.8);
  ctx.lineTo(top.x + nx * 5.6 - top.tx * 3.8, top.y + ny * 5.6 - top.ty * 3.8);
  ctx.lineTo(top.x + nx * 3.4 + top.tx * 6.5, top.y + ny * 3.4 + top.ty * 6.5);
  ctx.lineTo(top.x - nx * 3.4 + top.tx * 6.5, top.y - ny * 3.4 + top.ty * 6.5);
  ctx.closePath();
  ctx.fill();
  ctx.fillStyle = "rgba(224, 42, 102, 0.90)";
  ctx.beginPath();
  ctx.moveTo(top.x - nx * 3.2 - top.tx * 2.8, top.y - ny * 3.2 - top.ty * 2.8);
  ctx.lineTo(top.x + nx * 1.6 - top.tx * 2.8, top.y + ny * 1.6 - top.ty * 2.8);
  ctx.lineTo(top.x + nx * 0.9 + top.tx * 5.5, top.y + ny * 0.9 + top.ty * 5.5);
  ctx.lineTo(top.x - nx * 2.4 + top.tx * 5.5, top.y - ny * 2.4 + top.ty * 5.5);
  ctx.closePath();
  ctx.fill();
  ctx.fillStyle = "rgba(255, 198, 224, 0.72)";
  ctx.beginPath();
  ctx.ellipse(top.x - nx * 1.3 + top.tx * 0.6, top.y - ny * 1.3 + top.ty * 0.6, 1.3, 2.5, angle, 0, Math.PI * 2);
  ctx.fill();

  const kx = top.x + top.tx * 2.4;
  const ky = top.y + top.ty * 2.4;

  // Braided cotton twine bow loops + trailing bow ends with cast shadow and sunlit cotton sheen.
  for (const side of [-1, 1]) {
    ctx.strokeStyle = "rgba(38, 24, 14, 0.45)";
    ctx.lineWidth = 3.2;
    drawTwineBowLoop(ctx, kx + 0.9, ky + 1.2, nx, ny, top.tx, top.ty, side);
    ctx.strokeStyle = "rgba(74, 52, 34, 0.92)";
    ctx.lineWidth = 3.0;
    drawTwineBowLoop(ctx, kx, ky, nx, ny, top.tx, top.ty, side);
    ctx.strokeStyle = "rgba(218, 194, 158, 0.99)";
    ctx.lineWidth = 2.0;
    drawTwineBowLoop(ctx, kx - 0.2, ky - 0.2, nx, ny, top.tx, top.ty, side);
    ctx.strokeStyle = "rgba(255, 250, 236, 0.78)";
    ctx.lineWidth = 0.85;
    drawTwineBowLoop(ctx, kx - 0.6, ky - 0.6, nx, ny, top.tx, top.ty, side);

    const endX = kx + nx * side * 10.5 + top.tx * 15.5;
    const endY = ky + ny * side * 10.5 + top.ty * 15.5;
    const ctrlX = kx + nx * side * 9.0 + top.tx * 5.5;
    const ctrlY = ky + ny * side * 9.0 + top.ty * 5.5;
    ctx.strokeStyle = "rgba(62, 42, 24, 0.78)";
    ctx.lineWidth = 2.6;
    ctx.beginPath();
    ctx.moveTo(kx + nx * side * 2.0 + 0.6, ky + ny * side * 2.0 + 0.8);
    ctx.quadraticCurveTo(ctrlX + 0.6, ctrlY + 0.8, endX + 0.6, endY + 0.8);
    ctx.stroke();
    ctx.strokeStyle = "rgba(214, 190, 154, 0.98)";
    ctx.lineWidth = 1.9;
    ctx.beginPath();
    ctx.moveTo(kx + nx * side * 2.0, ky + ny * side * 2.0);
    ctx.quadraticCurveTo(ctrlX, ctrlY, endX, endY);
    ctx.stroke();
  }

  // Double-wrapped cinched cotton twine collar tightly gripping the balloon neck.
  for (const wrap of [-1.2, 1.3]) {
    const wx = kx + top.tx * wrap;
    const wy = ky + top.ty * wrap;
    ctx.fillStyle = "rgba(62, 42, 24, 0.96)";
    ctx.beginPath();
    ctx.ellipse(wx + 0.6, wy + 0.8, 5.4, 2.4, angle, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = "rgba(216, 192, 156, 0.99)";
    ctx.beginPath();
    ctx.ellipse(wx, wy, 5.0, 2.1, angle, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = "rgba(255, 250, 236, 0.84)";
    ctx.beginPath();
    ctx.ellipse(wx - 1.1, wy - 0.7, 2.4, 0.8, angle, 0, Math.PI * 2);
    ctx.fill();
  }

  // Center overhand knot cinch tying the bow securely at the front.
  ctx.fillStyle = "rgba(62, 42, 24, 0.95)";
  ctx.beginPath();
  ctx.ellipse(kx + 0.5, ky + 0.7, 3.6, 3.0, angle, 0, Math.PI * 2);
  ctx.fill();
  ctx.fillStyle = "rgba(226, 204, 170, 0.99)";
  ctx.beginPath();
  ctx.ellipse(kx, ky, 3.2, 2.6, angle, 0, Math.PI * 2);
  ctx.fill();
  ctx.fillStyle = "rgba(255, 250, 238, 0.90)";
  ctx.beginPath();
  ctx.arc(kx - 0.9, ky - 0.8, 1.0, 0, Math.PI * 2);
  ctx.fill();
  ctx.restore();
}

function drawPawClasp(ctx: CanvasRenderingContext2D, grip: Sample): void {
  const nx = -grip.ty;
  const ny = grip.tx;
  const shadow = ctx.createRadialGradient(grip.x, grip.y, 1, grip.x, grip.y, 10.5);
  shadow.addColorStop(0, "rgba(64, 36, 18, 0.58)");
  shadow.addColorStop(0.55, "rgba(86, 50, 26, 0.28)");
  shadow.addColorStop(1, "rgba(86, 50, 26, 0)");
  ctx.fillStyle = shadow;
  ctx.beginPath();
  ctx.arc(grip.x, grip.y, 10.5, 0, Math.PI * 2);
  ctx.fill();

  ctx.strokeStyle = "rgba(156, 108, 72, 0.74)";
  ctx.lineWidth = 3.4;
  ctx.beginPath();
  ctx.moveTo(grip.x - nx * 3.2, grip.y - ny * 3.2);
  ctx.lineTo(grip.x + nx * 3.2, grip.y + ny * 3.2);
  ctx.stroke();
}

function drawStopperKnot(ctx: CanvasRenderingContext2D, end: Sample): void {
  const nx = -end.ty;
  const ny = end.tx;
  // Frayed multi-fiber natural cotton twine tassel at the rope tip.
  ctx.strokeStyle = "rgba(204, 180, 144, 0.88)";
  ctx.lineWidth = 0.95;
  for (const spread of [-3.2, -1.5, 0, 1.5, 3.2]) {
    const len = 7.2 + Math.abs(spread) * 0.45;
    ctx.beginPath();
    ctx.moveTo(end.x, end.y);
    ctx.lineTo(end.x + end.tx * len + nx * spread, end.y + end.ty * len + ny * spread);
    ctx.stroke();
  }
  ctx.fillStyle = "rgba(62, 42, 24, 0.94)";
  ctx.beginPath();
  ctx.arc(end.x + 0.7, end.y + 0.9, 3.9, 0, Math.PI * 2);
  ctx.fill();
  ctx.fillStyle = "rgba(216, 192, 156, 0.99)";
  ctx.beginPath();
  ctx.arc(end.x, end.y, 3.5, 0, Math.PI * 2);
  ctx.fill();
  ctx.strokeStyle = "rgba(74, 52, 34, 0.62)";
  ctx.lineWidth = 0.95;
  ctx.beginPath();
  ctx.moveTo(end.x - nx * 2.4 - end.tx * 1.4, end.y - ny * 2.4 - end.ty * 1.4);
  ctx.lineTo(end.x + nx * 2.4 + end.tx * 1.4, end.y + ny * 2.4 + end.ty * 1.4);
  ctx.stroke();
  ctx.fillStyle = "rgba(255, 250, 236, 0.88)";
  ctx.beginPath();
  ctx.arc(end.x - 1.0, end.y - 1.0, 1.05, 0, Math.PI * 2);
  ctx.fill();
}

/** Draw the main braided cotton twine behind the bear (plus stopper knot when free). */
export function drawString(ctx: CanvasRenderingContext2D, rope: BalloonString): void {
  const spline = rope.spline();
  const main = sampleMainSpline(spline);
  ctx.save();
  ctx.lineCap = "round";
  ctx.lineJoin = "round";

  drawRopeBody(ctx, main.samples);
  if (!spline.held) drawStopperKnot(ctx, main.last);
  ctx.restore();
}

/** Draw the paw clasp and live dangling tail on top of the bear's hand (plus front-arm rope when facing front). */
export function drawPawGrip(ctx: CanvasRenderingContext2D, rope: BalloonString, includeFrontArm: boolean): void {
  const spline = rope.spline();
  if (!spline.held) return;
  const main = sampleMainSpline(spline);
  const tail = sampleTail(spline.tail, spline.dangle);
  ctx.save();
  ctx.lineCap = "round";
  ctx.lineJoin = "round";
  if (includeFrontArm) {
    ctx.save();
    ctx.beginPath();
    ctx.rect(0, main.last.y - 64, 1600, 720);
    ctx.clip();
    drawRopeBody(ctx, main.samples);
    ctx.restore();
  }
  drawRopeBody(ctx, tail.samples);
  drawPawClasp(ctx, main.last);
  drawStopperKnot(ctx, tail.last);
  ctx.restore();
}
