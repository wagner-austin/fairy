/** Reels-style layered rain: cap hits, ballistic spray and rim runoff. */
import { mushroomAngle, mushroomPlace, rainSlant, rockPlace, Surface } from "./surface.js";
import type { Point } from "./surface.js";

interface Drop { readonly path: number; readonly phase: number; readonly speed: number }
export interface RainHit extends Point { readonly age: number }
export interface RainStreak { readonly start: Point; readonly end: Point }
export interface RainFrame { readonly streaks: readonly RainStreak[]; readonly hits: readonly RainHit[] }
const travel = 1450;
const life = 0.32;

export function rainFrame(drops: readonly Drop[], roof: ReadonlyMap<number, Point>, seconds: number, length: number): RainFrame {
  const streaks: RainStreak[] = []; const hits: RainHit[] = [];
  for (const drop of drops) {
    const head = (drop.phase + seconds * drop.speed) % travel - 50;
    const hit = roof.get(drop.path);
    const stop = hit === undefined ? 1400 : hit.y;
    const end = Math.min(head, stop); const start = head - length;
    if (start < stop) streaks.push({ start: { x: drop.path + start * rainSlant, y: start }, end: { x: drop.path + end * rainSlant, y: end } });
    const age = ((head - stop + travel) % travel) / drop.speed;
    if (hit !== undefined && age < life) hits.push({ ...hit, age });
  }
  return { streaks, hits };
}

function drops(count: number, speed: number): readonly Drop[] {
  return Array.from({ length: count }, (_, i) => ({ path: Math.floor((i * 137.23) % 1300) - 150, phase: (i * 219.7) % travel, speed: speed + (i % 5) * 55 }));
}

export function drawRain(c: CanvasRenderingContext2D, frame: RainFrame, width: number, opacity: number): void {
  c.save(); c.lineWidth = width; c.strokeStyle = `rgba(104,125,142,${String(opacity)})`;
  c.beginPath();
  for (const streak of frame.streaks) { c.moveTo(streak.start.x, streak.start.y); c.lineTo(streak.end.x, streak.end.y); }
  c.stroke(); c.restore();
}

export function drawSplashes(c: CanvasRenderingContext2D, hits: readonly RainHit[]): void {
  c.save(); c.lineWidth = 1.6;
  for (const hit of hits) {
    c.strokeStyle = `rgba(92,113,128,${String((1 - hit.age / life) * 0.85)})`;
    c.beginPath(); c.ellipse(hit.x, hit.y - 1, 2 + hit.age * 24, 1 + hit.age * 5, 0, Math.PI, Math.PI * 2); c.stroke();
    for (let j = -2; j <= 2; j += 1) {
      const x = hit.x + j * 40 * hit.age + 12 * hit.age;
      const y = hit.y - (95 - Math.abs(j) * 18) * hit.age + 230 * hit.age * hit.age;
      c.beginPath(); c.moveTo(x, y); c.lineTo(x + j * 0.5, y + 2.5); c.stroke();
    }
  }
  c.restore();
}

export class Weather {
  readonly cap: Surface;
  readonly rock: Surface;
  private readonly far = drops(260, 800);
  private readonly near = drops(130, 1100);
  constructor(mushroom: HTMLImageElement, rock: HTMLImageElement) {
    // Upper 37% contains the cap; excluding the collar/stem lets the rim drip.
    this.cap = new Surface(mushroom, mushroomPlace, 0.37);
    this.rock = new Surface(rock, rockPlace, 1);
  }

  frame(seconds: number): RainFrame { return rainFrame(this.near, this.cap.roof(mushroomAngle(seconds), rainSlant), seconds, 34); }

  background(c: CanvasRenderingContext2D, seconds: number): void {
    drawRain(c, rainFrame(this.far, new Map(), seconds, 22), 1.4, 0.48);
  }

  runoff(c: CanvasRenderingContext2D, seconds: number): void {
    const floor = this.rock.roof(0, 0);
    c.save(); c.fillStyle = "#829aaab0"; c.strokeStyle = "#657d90a8"; c.lineWidth = 2;
    const rimIndices = [0.025, 0.06, 0.12, 0.23, 0.8, 0.9, 0.975].map(fraction => Math.floor(fraction * (this.cap.rim.length - 1)));
    for (const [i, sample] of this.cap.rim.filter((_, index) => rimIndices.includes(index)).entries()) {
      const origin = this.cap.point(sample, mushroomAngle(seconds));
      const landing = floor.get(Math.round(origin.x));
      const bottom = landing === undefined ? 1400 : landing.y;
      const fall = Math.sqrt(2 * (bottom - origin.y) / 1700);
      const phase = (seconds + i * 0.37) % (fall + 0.9);
      const age = Math.max(0, phase - 0.65);
      const y = Math.min(bottom, origin.y + 850 * age * age);
      c.beginPath(); c.ellipse(origin.x, y, 2.4, age === 0 ? 1 + phase * 5 : 5, 0, 0, Math.PI * 2); c.fill();
      if (age >= fall) drawSplashes(c, [{ x: origin.x, y: bottom, age: age - fall }]);
      // Two thin, broken streams drain the low left rim, as in Reels v6/v7.
      if (i < 2) {
        c.beginPath();
        for (let offset = 0; offset < 125; offset += 9) {
          const y0 = origin.y + (offset + seconds * 180) % 125;
          c.moveTo(origin.x, y0); c.lineTo(origin.x + 0.8, y0 + 5);
        }
        c.stroke();
      }
    }
    c.restore();
  }

  foreground(c: CanvasRenderingContext2D, seconds: number): void {
    const frame = this.frame(seconds);
    drawRain(c, frame, 2.2, 0.68); drawSplashes(c, frame.hits);
  }
}
