/** Unit tests for the deterministic two-layer winter snowfield moved from corvis-tv. */
import { describe, expect, it } from "vitest";

import { createSnowfield, drawSnowLayer, stepSnowfield } from "../src/winter/snow.js";
import type { SnowCanvasContext } from "../src/winter/snow.js";

function makeFakeContext(): {
  readonly ctx: SnowCanvasContext;
  readonly fillStyles: string[];
  readonly arcs: (readonly [number, number, number])[];
  readonly stats: { fills: number; paths: number };
} {
  const fillStyles: string[] = [];
  const arcs: (readonly [number, number, number])[] = [];
  const stats = { fills: 0, paths: 0 };
  const ctx: SnowCanvasContext = {
    set fillStyle(value: string) {
      fillStyles.push(value);
    },
    get fillStyle(): string {
      return fillStyles.at(-1) ?? "";
    },
    beginPath(): void {
      stats.paths += 1;
    },
    arc(x: number, y: number, radius: number): void {
      arcs.push([x, y, radius]);
    },
    fill(): void {
      stats.fills += 1;
    },
  };
  return { ctx, fillStyles, arcs, stats };
}

describe("deterministic two-layer snowfield", () => {
  it("creates, advances, wraps, and draws back and front snow layers in batched alpha buckets", () => {
    const flakes = createSnowfield();
    expect(flakes).toHaveLength(72);
    expect(flakes.filter(f => f.layer === "back")).toHaveLength(48);
    expect(flakes.filter(f => f.layer === "front")).toHaveLength(24);
    const first = flakes[0];
    if (first === undefined) throw new Error("Expected flake 0");
    const startY = first.y;

    stepSnowfield(flakes, 0, 0, 1600, 720);
    expect(first.y).toBe(startY);
    stepSnowfield(flakes, -0.5, 0, 1600, 720);
    expect(first.y).toBe(startY);

    // Advance far enough to wrap both vertically and horizontally (including negative drift).
    stepSnowfield(flakes, 40, 2.0, 1600, 720);
    expect(first.y).not.toBe(startY);
    for (const flake of flakes) {
      expect(flake.x).toBeGreaterThanOrEqual(0);
      expect(flake.x).toBeLessThan(1600);
      expect(flake.y).toBeGreaterThanOrEqual(0);
      expect(flake.y).toBeLessThan(720);
    }

    const { ctx, fillStyles, arcs, stats } = makeFakeContext();
    drawSnowLayer(ctx, flakes, "back");
    expect(stats.fills).toBe(48);
    expect(stats.paths).toBe(48);
    expect(fillStyles).toHaveLength(2);

    drawSnowLayer(ctx, flakes, "front");
    expect(stats.fills).toBe(72);
    expect(arcs).toHaveLength(72);
    expect(fillStyles).toHaveLength(3);

    expect(createSnowfield(0, 100, 100)).toEqual([]);
    const clamped = createSnowfield(3, 0, 0);
    expect(clamped).toHaveLength(3);
    stepSnowfield(clamped, 1, 1, 0, 0);
    for (const flake of clamped) {
      expect(flake.x).toBeGreaterThanOrEqual(0);
      expect(flake.x).toBeLessThan(1);
      expect(flake.y).toBeGreaterThanOrEqual(0);
      expect(flake.y).toBeLessThan(1);
    }
  });
});
