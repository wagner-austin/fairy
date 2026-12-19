/** Deterministic two-layer winter snowfield rendered via GPU-fast-path per-flake circles. */

/** Depth plane of a snowflake relative to the bear sprite. */
export type SnowLayer = "back" | "front";

/** Alpha bucket index grouping flakes that share one fill style. */
export type SnowAlphaBucket = 0 | 1 | 2;

/** Mutable snowflake state updated once per animation frame with zero per-frame allocations. */
export interface Snowflake {
  x: number;
  y: number;
  readonly radius: number;
  readonly vy: number;
  readonly driftAmp: number;
  readonly driftFreq: number;
  readonly phase: number;
  readonly layer: SnowLayer;
  readonly bucket: SnowAlphaBucket;
}

/** Minimal 2D canvas drawing surface required by `drawSnowLayer`. */
export interface SnowCanvasContext {
  get fillStyle(): string | CanvasGradient | CanvasPattern;
  set fillStyle(value: string);
  beginPath(): void;
  arc(x: number, y: number, radius: number, startAngle: number, endAngle: number): void;
  fill(): void;
}

const BUCKET_STYLES: Readonly<Record<SnowAlphaBucket, string>> = Object.freeze({
  0: "rgba(241, 248, 255, 0.42)",
  1: "rgba(245, 250, 255, 0.64)",
  2: "rgba(255, 255, 255, 0.84)",
});

const TWO_PI = Math.PI * 2;
const BUCKETS: readonly SnowAlphaBucket[] = Object.freeze([0, 1, 2]);

function wrapCoordinate(value: number, limit: number): number {
  const safeLimit = Math.max(1, limit);
  return ((value % safeLimit) + safeLimit) % safeLimit;
}

/** Create a deterministic quasi-random snowfield split across `back` and `front` depth layers. */
export function createSnowfield(count = 72, width = 1920, height = 1080): Snowflake[] {
  const safeCount = Math.max(0, Math.floor(count));
  const safeWidth = Math.max(1, width);
  const safeHeight = Math.max(1, height);
  const flakes: Snowflake[] = [];

  for (let i = 0; i < safeCount; i += 1) {
    const isFront = i % 3 === 0;
    const layer: SnowLayer = isFront ? "front" : "back";
    const bucket: SnowAlphaBucket = isFront ? 2 : i % 2 === 0 ? 1 : 0;
    const u = (i * 0.7548776662) % 1;
    const v = (i * 0.569840291) % 1;
    const radius = isFront ? 2.4 + (i % 3) * 0.85 : 1.25 + (i % 3) * 0.55;
    const vy = isFront ? 44 + (i % 5) * 9 : 22 + (i % 4) * 6;
    const driftAmp = isFront ? 18 + (i % 4) * 5 : 10 + (i % 3) * 4;
    const driftFreq = 0.35 + (i % 5) * 0.11;

    flakes.push({
      x: u * safeWidth,
      y: v * safeHeight,
      radius,
      vy,
      driftAmp,
      driftFreq,
      phase: i * 1.37,
      layer,
      bucket,
    });
  }

  return flakes;
}

/** Advance all snowflakes in place for one frame delta in seconds. */
export function stepSnowfield(
  flakes: readonly Snowflake[],
  deltaSeconds: number,
  elapsedSeconds: number,
  width: number,
  height: number,
): void {
  if (deltaSeconds <= 0) {
    return;
  }
  const safeWidth = Math.max(1, width);
  const safeHeight = Math.max(1, height);

  for (const flake of flakes) {
    const vx = Math.sin(elapsedSeconds * flake.driftFreq + flake.phase) * flake.driftAmp;
    flake.x = wrapCoordinate(flake.x + vx * deltaSeconds, safeWidth);
    flake.y = wrapCoordinate(flake.y + flake.vy * deltaSeconds, safeHeight);
  }
}

/** Render one snow depth plane using individual small circles so Skia stays on its GPU circle fast path. */
export function drawSnowLayer(
  ctx: SnowCanvasContext,
  flakes: readonly Snowflake[],
  layer: SnowLayer,
): void {
  for (const bucket of BUCKETS) {
    let styleApplied = false;
    for (const flake of flakes) {
      if (flake.layer !== layer || flake.bucket !== bucket) {
        continue;
      }
      if (!styleApplied) {
        ctx.fillStyle = BUCKET_STYLES[bucket];
        styleApplied = true;
      }
      ctx.beginPath();
      ctx.arc(flake.x, flake.y, flake.radius, 0, TWO_PI);
      ctx.fill();
    }
  }
}
