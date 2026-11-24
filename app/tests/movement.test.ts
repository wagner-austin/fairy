import { expect, it } from "vitest";
import { Vector3 } from "three";
import { Behavior } from "../src/character/behavior.js";
import { MotionPhase, Movement, Pace } from "../src/character/movement.js";

it("uses an acceleration envelope and the stopping-distance equation in scene units", () => {
  const behavior = new Behavior(new Vector3(), 0, 100);
  const motion = new Movement(100, 250);
  behavior.move(new Vector3(0, 0, 160));
  expect(motion.step(behavior, 0.1)).toBe(65);
  expect(motion.phase).toBe(MotionPhase.Start);
  expect(motion.step(behavior, 0.1)).toBe(100);
  expect(motion.phase).toBe(MotionPhase.Travel);
  motion.pace = Pace.Run;
  expect(motion.step(behavior, 1)).toBe(250);
  behavior.position.z = 159;
  expect(motion.step(behavior, 0.1)).toBeCloseTo(Math.sqrt(600));
  expect(motion.phase).toBe(MotionPhase.Stop);
  behavior.move(new Vector3(0, 0, -100));
  expect(motion.step(behavior, 0.1)).toBe(0);
  expect(motion.phase).toBe(MotionPhase.Turn);
  behavior.react(1);
  expect(motion.step(behavior, 0.1)).toBe(0);
  expect(motion.phase).toBe(MotionPhase.Still);
  expect(motion.pace).toBe(Pace.Run);
});

it("arrives without overshoot across headings, frame rates and both paces", () => {
  for (const fps of [30, 60, 120]) for (const pace of Object.values(Pace)) for (const heading of [-3, -1, 0, 1, 3]) {
    const behavior = new Behavior(new Vector3(), heading, 100);
    const motion = new Movement(100, 250);
    motion.pace = pace;
    const target = new Vector3(200 * Math.sin(heading), 0, 120 * Math.cos(heading));
    behavior.move(target);
    for (let frame = 0; frame < fps * 6; frame += 1) {
      const distance = behavior.destination.distanceTo(behavior.position);
      behavior.step(1 / fps, motion.step(behavior, 1 / fps));
      expect(behavior.destination.distanceTo(behavior.position)).toBeLessThanOrEqual(distance + 0.000001);
      expect(behavior.position.y).toBe(0);
    }
    expect(behavior.position.distanceTo(behavior.destination)).toBeLessThan(0.51);
    expect(motion.phase).toBe(MotionPhase.Still);
    expect(motion.pace).toBe(Pace.Walk);
    expect(motion.speed).toBe(0);
  }
});
