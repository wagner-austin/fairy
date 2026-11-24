import { expect, it } from "vitest";
import { Quaternion, Vector3 } from "three";
import { createWorld } from "../../src/trial/world.js";
import { requireBone, wear } from "../../src/character/rig.js";
import { Gait } from "../../src/character/gait.js";

it("keeps the knees continuous through the entire shortened stride under different headings", async () => {
  const world = await createWorld(document.createElement("canvas"));
  const { character, performance } = world;
  performance.mixer.stopAllAction();
  const clip = character.clips.find((entry) => entry.name === "Walk_Loop");
  if (clip === undefined) throw new Error("Expected the shipped walk cycle.");
  performance.mixer.clipAction(clip).play();
  const gait = new Gait(character);
  const knees = ["calf_l", "calf_r"].map((name) => requireBone(character.skeleton, name));
  let largestStep = 0;
  for (const heading of [0, 0.7, -2, Math.PI]) {
    character.root.rotation.y = heading;
    let previous: Vector3[] = [];
    for (let frame = 0; frame <= 480; frame += 1) {
      performance.mixer.setTime(frame / 120);
      gait.step(1);
      const positions = knees.map((knee) => character.root.worldToLocal(knee.getWorldPosition(new Vector3())));
      for (const side of ["l", "r"]) {
        const local = (name: string): Vector3 => character.root.worldToLocal(requireBone(character.skeleton, `${name}_${side}`).getWorldPosition(new Vector3()));
        const hip = local("thigh");
        const axis = local("foot").sub(hip).normalize();
        const bend = local("calf").sub(hip);
        bend.addScaledVector(axis, -bend.dot(axis));
        // Knees bend toward model +Z regardless of the character's world heading.
        expect(bend.z).toBeGreaterThan(0);
      }
      positions.forEach((position, index) => {
        const last = previous[index];
        if (last !== undefined) largestStep = Math.max(largestStep, last.distanceTo(position));
      });
      previous = positions;
    }
  }
  // At 120 Hz, 3 cm per sample permits 3.6 m/s joint motion but rejects knee snaps.
  expect(largestStep).toBeLessThan(0.03);
  world.dispose();
}, 30000);

it("keeps both fitted outfits stable through walking, reversed taps and settling", async () => {
  const world = await createWorld(document.createElement("canvas"));
  const { character, performance } = world;
  const joints = ["thigh_l", "thigh_r", "calf_l", "calf_r"].map((name) => requireBone(character.skeleton, name));
  let previous = joints.map((bone) => bone.quaternion.clone());
  let largestAngle = 0;
  let worstFrame = 0;
  performance.move(new Vector3(390, 0, 0));
  for (let frame = 0; frame < 1200; frame += 1) {
    if (frame === 180) performance.move(new Vector3(-150, 0, 60));
    if (frame === 300) wear(character, 1);
    performance.step(1 / 120);
    const current = joints.map((bone) => bone.quaternion.clone());
    current.forEach((rotation, index) => {
      const last = previous[index];
      if (last === undefined) throw new Error("Expected the preceding joint sample.");
      const angle = last.angleTo(rotation);
      if (angle > largestAngle) { largestAngle = angle; worstFrame = frame; }
    });
    previous = current;
  }
  // Nine degrees at 120 Hz already permits a very fast articulated step.
  expect(largestAngle, `Largest jump at frame ${String(worstFrame)}`).toBeLessThan(Math.PI / 20);
  expect(character.root.position.distanceTo(new Vector3(-150, 0, 60))).toBeLessThan(0.51);
  world.dispose();
}, 30000);

it("leaves a zero-weight source pose untouched", async () => {
  const world = await createWorld(document.createElement("canvas"));
  world.performance.mixer.setTime(0.5);
  const before = world.character.skeleton.bones.map((bone) => bone.quaternion.toArray());
  new Gait(world.character).step(0);
  expect(world.character.skeleton.bones.map((bone) => bone.quaternion.toArray())).toEqual(before);
  world.dispose();
}, 30000);

it("raises the resting chin visibly above the camera aim while retaining eye contact", async () => {
  const world = await createWorld(document.createElement("canvas"));
  world.renderer.setSize(160, 72, false);
  const head = requireBone(world.character.skeleton, "Head");
  const inverse = world.character.skeleton.boneInverses[world.character.skeleton.bones.indexOf(head)];
  if (inverse === undefined) throw new Error("Expected head calibration.");
  const face = new Vector3(0, 0, 1).transformDirection(inverse);
  for (const time of [1, 2, 3]) {
    world.render(time);
    const forward = face.clone().applyQuaternion(head.getWorldQuaternion(new Quaternion()));
    const view = world.camera.getWorldDirection(new Vector3()).negate();
    const elevation = Math.asin(forward.y) - Math.asin(view.y);
    // Art direction requests a discernible chin lift: 6–12 degrees above camera aim.
    expect(elevation).toBeGreaterThan(Math.PI / 30);
    expect(elevation).toBeLessThan(Math.PI / 15);
    expect(forward.dot(view)).toBeGreaterThan(0.97);
  }
  world.dispose();
}, 30000);
