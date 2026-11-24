import { expect, it } from "vitest";
import { Moment, Sequence } from "../src/storybook/sequence.js";

it("plays every turn pose in order, holds eye contact and returns through the reverse bridge", () => {
  let draws = 0;
  const sequence = new Sequence(() => draws++ === 0 ? 0.7 : 0);
  sequence.step(3599); expect(sequence.moment).toBe(Moment.Away);
  sequence.step(1);
  const forward: number[] = [];
  for (let i = 0; i < 7; i += 1) { forward.push(sequence.pose.frame); sequence.step(120); }
  expect(forward).toEqual([0, 1, 2, 3, 4, 5, 6]);
  expect(sequence.moment).toBe(Moment.Face);
  sequence.step(649); expect(sequence.pose.frame).toBe(6);
  sequence.step(1); expect(sequence.moment).toBe(Moment.Blink);
  sequence.step(70); expect(sequence.pose.frame).toBe(7);
  sequence.step(110); expect(sequence.pose.frame).toBe(8);
  sequence.step(180); expect(sequence.moment).toBe(Moment.Return);
  const reverse: number[] = [];
  for (let i = 0; i < 7; i += 1) { reverse.push(sequence.pose.frame); sequence.step(120); }
  expect(reverse).toEqual([6, 5, 4, 3, 2, 1, 0]);
  expect(sequence.moment).toBe(Moment.Away);
});

it("queues attention during bridges, ignores repeated taps during hello, and looks away afterwards", () => {
  for (const offset of [0, 3900, 6300]) {
    const sequence = new Sequence(() => 0.7);
    sequence.step(offset); sequence.tap(); sequence.tap();
    for (let elapsed = 0; elapsed < 1700 && sequence.moment !== Moment.Hello; elapsed += 10) sequence.step(10);
    expect(sequence.moment).toBe(Moment.Hello);
    for (let i = 0; i < 7; i += 1) { sequence.tap(); sequence.step(100); }
    expect(sequence.moment).toBe(Moment.Hello);
    sequence.step(100); expect(sequence.moment).toBe(Moment.Return);
    sequence.step(840); expect(sequence.moment).toBe(Moment.Away);
  }
  const face = new Sequence(() => 0.7);
  face.step(4440); face.tap(); face.step(330);
  expect(face.pose.frame).toBe(7);
});

it("selects weighted idle variations without repeating the previous one", () => {
  for (const [random, expected] of [[0, Moment.Watch], [0.7, Moment.Face], [0.95, Moment.Doze]]) {
    if (typeof random !== "number" || typeof expected !== "string") throw new Error("Malformed variation case");
    const sequence = new Sequence(() => random);
    sequence.step(3600);
    if (String(sequence.moment) === Moment.Turn) sequence.step(840);
    expect(sequence.moment).toBe(expected);
    while (String(sequence.moment) !== Moment.Away) sequence.step(10);
    sequence.step(3600);
    if (String(sequence.moment) === Moment.Turn) sequence.step(840);
    expect(sequence.moment).not.toBe(expected);
  }
  for (const random of [0, 0.99]) {
    const sequence = new Sequence(() => random); sequence.moment = Moment.Face;
    sequence.step(650); const first = sequence.moment;
    expect(first).toBe(random === 0 ? Moment.Blink : Moment.Glance);
    while (String(sequence.moment) !== Moment.Away) sequence.step(10);
    sequence.moment = Moment.Face; sequence.step(650);
    expect(sequence.moment).not.toBe(first);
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
  for (const random of [-0.1, 1, NaN, Infinity]) {
    const invalidRandom = new Sequence(() => random);
    expect(() => invalidRandom.step(3600)).toThrow("FAIRY_STUDY_RANDOM");
  }
  // A public state change with a cursor from a longer clip must be rejected explicitly.
  const corrupt = new Sequence(); corrupt.step(4200); corrupt.moment = Moment.Away;
  expect(() => corrupt.pose).toThrow("FAIRY_STUDY_POSE");
});
