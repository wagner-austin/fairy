import { expect, it } from "vitest";
import { Quaternion, Vector3 } from "three";
import { createWorld } from "../../src/trial/world.js";
import { requireBone } from "../../src/character/rig.js";
import { Attention } from "../../src/character/attention.js";
import { Gait } from "../../src/character/gait.js";
import { Activity } from "../../src/character/behavior.js";

it("looks toward the actual viewing direction instead of below the screen", async () => {
  const world = await createWorld(document.createElement("canvas"));
  world.renderer.setSize(160, 72, false);
  const head = requireBone(world.character.skeleton, "Head");
  const inverse = world.character.skeleton.boneInverses[world.character.skeleton.bones.indexOf(head)];
  if (inverse === undefined) throw new Error("Expected the shipped head bind matrix.");
  const face = new Vector3(0, 0, 1).transformDirection(inverse);
  for (const time of [1, 2, 3]) {
    world.render(time);
    const forward = face.clone().applyQuaternion(head.getWorldQuaternion(new Quaternion()));
    const viewer = world.camera.getWorldDirection(new Vector3()).negate();
    // 0.97 = less than fourteen degrees from eye contact, measured in world space.
    expect(forward.dot(viewer)).toBeGreaterThan(0.97);
  }
  world.camera.position.set(0, 1400, 2000);
  world.camera.lookAt(0, 220, 0);
  world.render(4);
  expect(face.clone().applyQuaternion(head.getWorldQuaternion(new Quaternion()))
    .dot(world.camera.getWorldDirection(new Vector3()).negate())).toBeGreaterThan(0.97);
  world.dispose();
}, 30000);

it("shortens real foot trajectories without changing floor height, foot orientation or leg lengths", async () => {
  const world = await createWorld(document.createElement("canvas"));
  const character = world.character;
  const mixer = world.performance.mixer;
  mixer.stopAllAction();
  const clip = character.clips.find((entry) => entry.name === "Walk_Loop");
  if (clip === undefined) throw new Error("Expected the actual walk asset.");
  mixer.clipAction(clip).play();
  const gait = new Gait(character);
  for (let sample = 0; sample < 32; sample += 1) {
    character.root.scale.setScalar(90 + sample * 3);
    character.root.rotation.y = sample * 0.73;
    character.root.position.set(sample * 2, 0, -sample);
    mixer.setTime(sample * clip.duration / 32);
    character.root.updateMatrixWorld(true);
    const before = ["l", "r"].map((side) => {
      const foot = requireBone(character.skeleton, `foot_${side}`);
      const knee = requireBone(character.skeleton, `calf_${side}`);
      const hip = requireBone(character.skeleton, `thigh_${side}`);
      return { foot, knee, hip, position: character.root.worldToLocal(foot.getWorldPosition(new Vector3())), rotation: foot.getWorldQuaternion(new Quaternion()), upper: knee.position.length(), lower: foot.position.length() };
    });
    gait.step(1);
    for (const entry of before) {
      const actual = character.root.worldToLocal(entry.foot.getWorldPosition(new Vector3()));
      // Authored gait targets: 68% forward reach and 84% stance width, in model metres.
      expect(actual.x).toBeCloseTo(entry.position.x * 0.84, 3);
      expect(actual.z).toBeCloseTo(entry.position.z * 0.68, 3);
      expect(actual.y).toBeCloseTo(entry.position.y, 3);
      expect(entry.foot.getWorldQuaternion(new Quaternion()).angleTo(entry.rotation)).toBeLessThan(0.001);
      expect(entry.knee.position.length()).toBe(entry.upper);
      expect(entry.foot.position.length()).toBe(entry.lower);
    }
  }
  world.dispose();
}, 30000);

it("keeps attention bounded while moving and refuses a head without its bind calibration", async () => {
  const world = await createWorld(document.createElement("canvas"));
  const head = requireBone(world.character.skeleton, "Head");
  const index = world.character.skeleton.bones.indexOf(head);
  const inverse = world.character.skeleton.boneInverses[index];
  if (inverse === undefined) throw new Error("Expected the head inverse.");
  const face = new Vector3(0, 0, 1).transformDirection(inverse);
  world.performance.attention.direction.set(0, -10, -1).normalize();
  world.performance.step(1);
  let forward = face.clone().applyQuaternion(head.getWorldQuaternion(new Quaternion()));
  expect(forward.z).toBeGreaterThan(0.5);
  expect(forward.y).toBeGreaterThan(-0.26);
  world.performance.move(new Vector3(390, 0, 0));
  world.performance.step(1);
  expect(world.performance.behavior.state).toBe(Activity.Walk);
  forward = face.clone().applyQuaternion(head.getWorldQuaternion(new Quaternion()));
  expect(forward.dot(new Vector3(1, 0, 0))).toBeGreaterThan(0.95);
  world.performance.react();
  world.performance.step(0.5);
  expect(head.quaternion.toArray().every(Number.isFinite)).toBe(true);
  world.character.skeleton.boneInverses.splice(index);
  expect(() => new Attention(world.character)).toThrow("FAIRY_HEAD_BIND");
  world.dispose();
}, 30000);

it("takes smaller steps and turns back to acknowledge the viewer after arriving", async () => {
  const world = await createWorld(document.createElement("canvas"));
  world.renderer.setSize(160, 72, false);
  world.performance.move(new Vector3(390, 0, 0));
  world.render(1);
  const first = world.character.root.position.clone();
  world.render(2);
  // Existing 1.3m source stride at 170 scene units/metre is too long for this character.
  expect(world.character.root.position.distanceTo(first)).toBeLessThan(120);
  expect(world.character.root.position.distanceTo(first)).toBeGreaterThan(60);
  world.render(8);
  expect(world.character.root.position.distanceTo(new Vector3(390, 0, 0))).toBeLessThan(0.51);
  expect(Math.abs(world.character.root.rotation.y)).toBeLessThan(0.2);
  world.dispose();
}, 30000);

it("shares the lifted gaze with the neck and makes small glances without moving her feet", async () => {
  const world = await createWorld(document.createElement("canvas"));
  const { character, performance } = world;
  const neck = requireBone(character.skeleton, "neck_01");
  const head = requireBone(character.skeleton, "Head");
  const inverse = character.skeleton.boneInverses[character.skeleton.bones.indexOf(head)];
  if (inverse === undefined) throw new Error("Expected the head inverse.");
  const face = new Vector3(0, 0, 1).transformDirection(inverse);
  world.camera.getWorldDirection(performance.attention.direction).negate();
  performance.mixer.setTime(0.5);
  const before = neck.getWorldQuaternion(new Quaternion());
  performance.attention.step(Activity.Rest, 1, 1);
  expect(neck.getWorldQuaternion(new Quaternion()).angleTo(before)).toBeGreaterThan(0.05);
  const glance = face.clone().applyQuaternion(head.getWorldQuaternion(new Quaternion()));
  performance.mixer.setTime(0.8);
  performance.attention.step(Activity.Look, 3, 1);
  expect(glance.distanceTo(face.clone().applyQuaternion(head.getWorldQuaternion(new Quaternion())))).toBeGreaterThan(0.04);
  expect(character.root.position.toArray()).toEqual([0, 0, 0]);
  world.dispose();
}, 30000);
