/** The puppet's motion, at moments worked by hand and as properties over generated times. */

import { describe, expect, it } from "vitest";

import {
  BLINK_LENGTH,
  BLINK_PERIOD,
  HOVER_PERIOD,
  HOVER_RISE,
  UNTOUCHED,
  WAVE_HEAD_TILT,
  WAVE_HOP,
  WAVE_LENGTH,
  WAVE_WING_BOOST,
  WING_HZ,
  WING_SWING,
  pose,
  waveProgress,
} from "../src/puppet/motion.js";

/** A seeded stream of times in [0, 600) seconds. */
function times(count: number): number[] {
  let seed = 11;
  return Array.from({ length: count }, () => {
    seed = (seed * 48271) % 2147483647;
    return (seed % 600000) / 1000;
  });
}

describe("her motion", () => {
  it("is slow and faint, as the operator's reels are", () => {
    expect([WING_HZ, WING_SWING, HOVER_PERIOD, HOVER_RISE]).toEqual([3, 0.25, 2.5, 10]);
    expect([BLINK_PERIOD, BLINK_LENGTH]).toEqual([4, 0.15]);
    expect([WAVE_LENGTH, WAVE_HOP, WAVE_HEAD_TILT, WAVE_WING_BOOST]).toEqual([1.2, 20, 0.2, 0.8]);
  });

  it("starts level, wings centred and eyes open", () => {
    expect(pose(0, UNTOUCHED)).toEqual({ hoverY: 0, wingAngle: 0, blink: 0, armRaise: 0, headTilt: 0 });
  });

  it("swings her wings their whole way a quarter beat in", () => {
    // A beat at 3 Hz is 1/3 s, so a quarter of it is 1/12 s: sin(pi/2) = 1.
    expect(pose(1 / 12, UNTOUCHED).wingAngle).toBeCloseTo(0.25, 12);
    expect(pose(3 / 12, UNTOUCHED).wingAngle).toBeCloseTo(-0.25, 12);
  });

  it("rises 10 px a quarter of a breath in and sinks 10 px three quarters in", () => {
    // A breath is 2.5 s: a quarter is 0.625 s, three quarters 1.875 s.
    expect(pose(0.625, UNTOUCHED).hoverY).toBeCloseTo(10, 12);
    expect(pose(1.875, UNTOUCHED).hoverY).toBeCloseTo(-10, 12);
  });

  it("shuts her eyes halfway through a blink, every 4 s, and nowhere else", () => {
    // Half of 0.15 s is 0.075 s: sin(pi/2) = 1.
    expect(pose(0.075, UNTOUCHED).blink).toBeCloseTo(1, 12);
    expect(pose(4.075, UNTOUCHED).blink).toBeCloseTo(1, 12);
    expect(pose(0.15, UNTOUCHED).blink).toBe(0);
    expect(pose(2, UNTOUCHED).blink).toBe(0);
  });

  it("waves with her arm all the way up halfway through a tap's 1.2 s", () => {
    // Tapped at 10 s, so 10.6 s is halfway: sin(pi/2) = 1.
    const waving = pose(10.6, { lastTapAt: 10 });
    const idle = pose(10.6, UNTOUCHED);
    expect(waving.armRaise).toBeCloseTo(1, 12);
    expect(waving.headTilt).toBeCloseTo(0.2, 12);
    expect(waving.hoverY).toBeCloseTo(idle.hoverY - 20, 12);
    expect(waving.wingAngle).toBeCloseTo(idle.wingAngle * 1.8, 12);
    expect(waving.blink).toBe(idle.blink);
  });

  it("measures a wave from the tap, and only while it lasts", () => {
    expect(waveProgress(5, UNTOUCHED)).toBeNull();
    expect(waveProgress(10, { lastTapAt: 10 })).toBe(0);
    expect(waveProgress(10.3, { lastTapAt: 10 })).toBeCloseTo(0.25, 12);
    // The end is tested from a tap at 0, where 1.2 - 0 is exactly the wave's length;
    // 11.2 - 10 is 1.1999999999999993 in floating point, still inside it.
    expect(waveProgress(1.2, { lastTapAt: 0 })).toBeNull();
    expect(waveProgress(1.1999, { lastTapAt: 0 })).toBeCloseTo(0.99992, 5);
    expect(waveProgress(9.9, { lastTapAt: 10 })).toBeNull();
  });

  it("is exactly her idle motion once a wave has ended or before it starts", () => {
    for (const time of times(400)) {
      const tap = time - WAVE_LENGTH - (time % 7);
      expect(pose(time, { lastTapAt: tap })).toEqual(pose(time, UNTOUCHED));
      expect(pose(time, { lastTapAt: time + 1 })).toEqual(pose(time, UNTOUCHED));
    }
  });

  it("never leaves its bounds, waving or not", () => {
    for (const time of times(400)) {
      for (const input of [UNTOUCHED, { lastTapAt: time - (time % 1.2) }]) {
        const at = pose(time, input);
        expect(Math.abs(at.wingAngle)).toBeLessThanOrEqual(WING_SWING * (1 + WAVE_WING_BOOST) + 1e-12);
        expect(at.hoverY).toBeGreaterThanOrEqual(-HOVER_RISE - WAVE_HOP - 1e-12);
        expect(at.hoverY).toBeLessThanOrEqual(HOVER_RISE + 1e-12);
        for (const unit of [at.blink, at.armRaise]) {
          expect(unit).toBeGreaterThanOrEqual(0);
          expect(unit).toBeLessThanOrEqual(1);
        }
        expect(at.headTilt).toBeCloseTo(WAVE_HEAD_TILT * at.armRaise, 12);
      }
    }
  });

  it("repeats every 20 s when nobody touches her", () => {
    // 20 s is a whole number of wing beats (60), breaths (8) and blinks (5).
    for (const time of times(200)) {
      const now = pose(time, UNTOUCHED);
      const later = pose(time + 20, UNTOUCHED);
      expect(later.hoverY).toBeCloseTo(now.hoverY, 6);
      expect(later.wingAngle).toBeCloseTo(now.wingAngle, 6);
      expect(later.blink).toBeCloseTo(now.blink, 6);
    }
  });
});
