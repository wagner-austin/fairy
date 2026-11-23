/** Travel invariants, including retargeting mid-flight and taps beyond the room. */
import { expect, it } from "vitest";
import { destination, position, travel, type Flight } from "../src/navigation.js";

const flight: Flight = { from: { x: 800, y: 500 }, to: { x: 980, y: 600 }, start: 10, duration: 2 };

it("eases a two-second flight and holds each endpoint outside its time interval", () => {
  expect(position(flight, 9)).toEqual(flight.from);
  // smoothstep(1/4)=5/32; midpoint is 1/2, independent of distance.
  expect(position(flight, 10.5)).toEqual({ x: 828.125, y: 515.625 });
  expect(position(flight, 11)).toEqual({ x: 890, y: 550 });
  expect(position(flight, 13)).toEqual(flight.to);
  const newFlight = travel(flight, { x: 1070, y: 550 }, 11);
  expect(newFlight).toEqual({ from: { x: 890, y: 550 }, to: { x: 1070, y: 550 }, start: 11, duration: 1 });
  const stationary = travel(flight, flight.from, 10);
  expect(stationary.duration).toBe(0.1);
  expect(position(stationary, 10)).toEqual(flight.from);
});

it("keeps generated destinations in the visible room and preserves position on retarget", () => {
  expect(destination({ x: -1, y: -1 })).toEqual({ x: 150, y: 330 });
  expect(destination({ x: 1601, y: 721 })).toEqual({ x: 1450, y: 640 });
  let seed = 17;
  const draw = (): number => {
    seed = seed * 48271 % 2147483647;
    return seed / 2147483647;
  };
  for (let index = 0; index < 400; index += 1) {
    const target = { x: draw() * 2400 - 400, y: draw() * 1200 - 200 };
    const time = 10 + draw() * 2;
    const next = travel(flight, target, time);
    expect(position(next, time)).toEqual(position(flight, time));
    expect(next.to.x).toBeGreaterThanOrEqual(150);
    expect(next.to.x).toBeLessThanOrEqual(1450);
    expect(next.to.y).toBeGreaterThanOrEqual(330);
    expect(next.to.y).toBeLessThanOrEqual(640);
    expect(position(next, time + next.duration + 1)).toEqual(next.to);
    const middle = position(next, time + next.duration / 2);
    expect(middle.x).toBeCloseTo((next.from.x + next.to.x) / 2, 9);
    expect(middle.y).toBeCloseTo((next.from.y + next.to.y) / 2, 9);
  }
});
