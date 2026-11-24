import { expect, it } from "vitest";
import { Vector3 } from "three";
import { Activity, Behavior } from "../src/character/behavior.js";

function advance(behavior: Behavior, duration: number): void {
  for (let index = 0; index < Math.round(duration * 60); index += 1) behavior.step(1 / 60);
}
function until(behavior: Behavior, state: Activity): void {
  for (let frame = 0; frame < 6000 && behavior.state !== state; frame += 1) behavior.step(1 / 60);
  expect(behavior.state).toBe(state);
}

it("repeats a varied mostly-grounded routine reproducibly for a simulated hour", () => {
  const first = new Behavior(new Vector3(), 0, 160);
  const second = new Behavior(new Vector3(), 0, 160);
  const seen = new Set<Activity>();
  let air = 0;
  for (let frame = 0; frame < 3600 * 60; frame += 1) {
    first.step(1 / 60);
    second.step(1 / 60);
    seen.add(first.state);
    if (first.position.y > 1) air += 1;
    expect(first.position.toArray()).toEqual(second.position.toArray());
    expect(first.position.y).toBeGreaterThanOrEqual(0);
    expect(Math.abs(first.position.x)).toBeLessThan(390);
    expect(first.position.z).toBeGreaterThanOrEqual(-100);
    expect(first.position.z).toBeLessThanOrEqual(160);
  }
  expect(seen).toEqual(new Set([Activity.Rest, Activity.Look, Activity.Turn, Activity.Walk, Activity.Takeoff, Activity.Fly, Activity.Land]));
  expect(air / (3600 * 60)).toBeGreaterThan(0.05);
  expect(air / (3600 * 60)).toBeLessThan(0.25);
}, 30000);

it("lands continuously before obeying the newest touch, including repeated taps during descent", () => {
  for (const state of [Activity.Takeoff, Activity.Fly, Activity.Land]) {
    const behavior = new Behavior(new Vector3(150, 0, 0), 0, 160);
    until(behavior, state);
    advance(behavior, 0.5);
    const before = behavior.position.clone();
    behavior.move(new Vector3(300, 0, 120));
    expect(behavior.state).toBe(Activity.Land);
    expect(behavior.position.toArray()).toEqual(before.toArray());
    advance(behavior, 0.3);
    const height = behavior.position.y;
    behavior.move(new Vector3(-300, 0, -80));
    expect(behavior.age).toBeCloseTo(0.3 + (state === Activity.Land ? 0.5 : 0));
    advance(behavior, 0.1);
    expect(behavior.position.y).toBeLessThanOrEqual(height);
    advance(behavior, 10);
    expect(behavior.position.distanceTo(new Vector3(-300, 0, -80))).toBeLessThan(0.01);
    expect(behavior.state).toBe(Activity.Rest);
  }
});

it("queues one reaction through landing, then resumes the interrupted destination", () => {
  const behavior = new Behavior(new Vector3(-150, 0, 0), 0, 160);
  until(behavior, Activity.Fly);
  advance(behavior, 1);
  expect(behavior.react(2)).toBe(true);
  expect(behavior.react(2)).toBe(false);
  expect(behavior.state).toBe(Activity.Land);
  behavior.move(new Vector3(280, 0, 130));
  until(behavior, Activity.React);
  const before = behavior.position.clone();
  advance(behavior, 1);
  expect(behavior.position.toArray()).toEqual(before.toArray());
  advance(behavior, 8);
  expect(behavior.position.distanceTo(new Vector3(280, 0, 130))).toBeLessThan(0.01);
  expect(behavior.state).toBe(Activity.Rest);
});

it("rejects invalid touch coordinates without losing the current destination", () => {
  const behavior = new Behavior(new Vector3(), 0, 160);
  expect(() => behavior.move(new Vector3(NaN, 0, 0))).toThrow("FAIRY_TARGET_INVALID");
  expect(behavior.destination.toArray()).toEqual([0, 0, 0]);
});
