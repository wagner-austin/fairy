import { expect, it } from "vitest";
import { Moment, Sequence } from "../src/storybook/sequence.js";

it("plays every turn pose in order, holds eye contact and returns through the reverse bridge", () => {
  const sequence = new Sequence(() => 0);
  sequence.step(3599); expect(sequence.moment).toBe(Moment.Away);
  sequence.step(1);
  const forward: number[] = [];
  for (let i = 0; i < 7; i += 1) { forward.push(sequence.pose.frame); sequence.step(120); }
  expect(forward).toEqual([0, 1, 2, 3, 4, 5, 6]);
  expect(sequence.moment).toBe(Moment.Face);
  sequence.step(2599); expect(sequence.pose.frame).toBe(6);
  sequence.step(1); expect(sequence.moment).toBe(Moment.Blink);
  sequence.step(70); expect(sequence.pose.frame).toBe(7);
  sequence.step(110); expect(sequence.pose.frame).toBe(8);
  sequence.step(1170); expect(sequence.moment).toBe(Moment.Return);
  const reverse: number[] = [];
  for (let i = 0; i < 7; i += 1) { reverse.push(sequence.pose.frame); sequence.step(120); }
  expect(reverse).toEqual([6, 5, 4, 3, 2, 1, 0]);
  expect(sequence.moment).toBe(Moment.Away);
});

it("queues attention during bridges, ignores repeated taps during hello, and keeps eye contact afterwards", () => {
  for (const offset of [0, 3900, 8600]) {
    const sequence = new Sequence(() => 0);
    sequence.step(offset); sequence.tap(); sequence.tap();
    for (let elapsed = 0; elapsed < 1700 && sequence.moment !== Moment.Hello; elapsed += 10) sequence.step(10);
    expect(sequence.moment).toBe(Moment.Hello);
    for (let i = 0; i < 21; i += 1) { sequence.tap(); sequence.step(100); }
    expect(sequence.moment).toBe(Moment.Hello);
    sequence.step(80); expect(sequence.moment).toBe(Moment.Face);
  }
  const face = new Sequence();
  face.step(4440); face.tap(); face.step(620);
  expect(face.pose.frame).toBe(10);
});

it("selects weighted idle variations without repeating the previous one", () => {
  for (const [random, expected] of [[0, Moment.Blink], [0.7, Moment.Glance], [0.95, Moment.Smile]]) {
    if (typeof random !== "number" || typeof expected !== "string") throw new Error("Malformed variation case");
    const sequence = new Sequence(() => random);
    sequence.step(7040); expect(sequence.moment).toBe(expected);
    while (sequence.moment !== Moment.Away) sequence.step(10);
    sequence.step(7040); expect(sequence.moment).not.toBe(expected);
  }
});

it("preserves the timeline across frame rates and rejects invalid clocks or random sources", () => {
  const expected = new Sequence(() => 0.7); expected.step(30000);
  for (const hz of [24, 30, 60, 120]) {
    const sequence = new Sequence(() => 0.7);
    for (let i = 0; i < hz * 30; i += 1) sequence.step(1000 / hz);
    expect(sequence.moment).toBe(expected.moment);
    expect(sequence.pose.frame).toBe(expected.pose.frame);
  }
  for (const ms of [-1, Infinity, NaN, 60001]) expect(() => expected.step(ms)).toThrow("FAIRY_STUDY_TIME");
  const invalidRandom = new Sequence(() => 1);
  expect(() => invalidRandom.step(7040)).toThrow("FAIRY_STUDY_RANDOM");
  // A public state change with a cursor from a longer clip must be rejected explicitly.
  const corrupt = new Sequence(); corrupt.step(4200); corrupt.moment = Moment.Away;
  expect(() => corrupt.pose).toThrow("FAIRY_STUDY_POSE");
});
