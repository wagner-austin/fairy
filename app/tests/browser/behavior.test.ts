import { afterAll, beforeAll, expect, it } from "vitest";
import { AnimationClip, MeshBasicMaterial, Quaternion, QuaternionKeyframeTrack, SkinnedMesh, Vector3 } from "three";
import type { KeyframeTrack } from "three";
import { createWorld } from "../../src/trial/world.js";
import type { World } from "../../src/trial/world.js";
import { Activity } from "../../src/character/behavior.js";
import { requireBone, wear } from "../../src/character/rig.js";
import { perform } from "../../src/character/performance.js";
import { expressive } from "../../src/character/expression.js";

let world: World;
beforeAll(async () => {
  world = await createWorld(document.createElement("canvas"));
  // Long motion simulation still draws real skins; delivery captures use the full panel size.
  world.renderer.setSize(160, 72, false);
}, 30000);
afterAll(() => { world.dispose(); });

it("takes an occasional articulated idle flight and returns to the floor without a tap", () => {
  let high = 0;
  let grounded = 0;
  for (let frame = 0; frame < 1800; frame += 1) {
    world.render(frame / 30);
    high = Math.max(high, world.character.root.position.y);
    if (world.character.root.position.y < 1) grounded += 1;
  }
  expect(high).toBeGreaterThan(50);
  expect(grounded / 1800).toBeGreaterThan(0.7);
}, 30000);

it("turns toward a tapped spot in under half a second without sliding backwards", () => {
  world.performance.mixer.stopAllAction();
  world.character.root.position.set(0, 0, 0);
  world.character.root.rotation.y = 0;
  const performance = perform(world.character);
  performance.move(new Vector3(0, 0, -90));
  for (let frame = 0; frame < 14; frame += 1) performance.step(1 / 30);
  expect(Math.abs(world.character.root.rotation.y)).toBeGreaterThan(3);
  expect(world.character.root.position.z).toBeLessThan(0);
  performance.mixer.stopAllAction();
});

it("articulates the real airborne rig, keeps garments attached and lands before greeting", async () => {
  const own = await createWorld(document.createElement("canvas"));
  own.renderer.setSize(160, 72, false);
  own.render(0.1);
  const knee = requireBone(own.character.skeleton, "calf_l");
  const resting = knee.quaternion.clone();
  const length = knee.position.length();
  let time = 0.1;
  while (own.performance.behavior.state !== Activity.Fly && time < 20) { time += 1 / 30; own.render(time); }
  time += 0.5;
  own.render(time);
  expect(own.performance.behavior.state).toBe(Activity.Fly);
  expect(knee.quaternion.angleTo(resting)).toBeGreaterThan(0.2);
  expect(knee.position.length()).toBeCloseTo(length);
  expect(own.performance.lift).toBeGreaterThan(0.9);
  expect(own.shadow.scale.x).toBeGreaterThan(65);
  if (!(own.shadow.material instanceof MeshBasicMaterial)) throw new Error("Expected the real contact shadow.");
  expect(own.shadow.material.opacity).toBeLessThan(0.2);
  let wingSpan = 0;
  for (let frame = 0; frame < 15; frame += 1) {
    time += 1 / 30;
    own.render(time);
    for (const wing of own.decor.wings) wingSpan = Math.max(wingSpan, Math.abs(wing.rotation.y));
  }
  expect(wingSpan).toBeGreaterThan(0.7);
  wear(own.character, 1);
  own.character.outfits.forEach((outfit) => outfit.traverse((node) => {
    if (node instanceof SkinnedMesh) expect(node.skeleton.bones).toContain(knee);
  }));
  own.performance.react();
  expect(own.performance.behavior.state).toBe(Activity.Land);
  for (let frame = 0; frame < 42; frame += 1) { time += 1 / 30; own.render(time); }
  expect(own.performance.behavior.state).toBe(Activity.React);
  expect(own.character.root.position.y).toBe(0);
  expect(own.renderer.info.render.triangles).toBeGreaterThan(10000);
  own.dispose();
}, 30000);

it("softens the source marching arms while retaining articulated walking", () => {
  const source = world.character.clips.find((clip) => clip.name === "Walk_Loop");
  if (source === undefined) throw new Error("Expected the shipped walk clip.");
  const relaxed = world.character.clips.find((clip) => clip.name === "Idle_Loop");
  if (relaxed === undefined) throw new Error("Expected the shipped resting clip.");
  expect(() => expressive(source, "missing rest", "fly", new AnimationClip("empty", 1, []))).toThrow("FAIRY_POSE_TRACK");
  const softened = expressive(source, "test walk", "walk", relaxed);
  function range(tracks: readonly KeyframeTrack[], joint: string): number {
    const track = tracks.find((entry) => entry.name === `${joint}.quaternion`);
    if (!(track instanceof QuaternionKeyframeTrack)) throw new Error("Expected a real arm rotation track.");
    const first = new Quaternion().fromArray(track.values);
    let span = 0;
    for (let index = 0; index < track.values.length; index += 4) span = Math.max(span, first.angleTo(new Quaternion().fromArray(track.values, index)));
    return span;
  }
  for (const joint of ["upperarm_l", "upperarm_r"]) {
    expect(range(softened.tracks, joint)).toBeGreaterThan(0.05);
    expect(range(softened.tracks, joint)).toBeLessThan(range(source.tracks, joint) * 0.7);
  }
});

it("bounds catch-up after a long browser suspension without invalidating the pose", () => {
  const performance = perform(world.character);
  performance.step(Number.MAX_VALUE);
  expect(performance.behavior.clock).toBeCloseTo(60);
  expect(world.character.root.position.toArray().every(Number.isFinite)).toBe(true);
  performance.mixer.stopAllAction();
});
