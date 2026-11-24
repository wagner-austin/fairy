import { expect, it } from "vitest";
import { Quaternion, QuaternionKeyframeTrack, Vector3 } from "three";
import { createWorld } from "../../src/trial/world.js";
import { bindControls } from "../../src/trial/input.js";
import { MotionPhase, Pace } from "../../src/character/movement.js";
import { Activity } from "../../src/character/behavior.js";
import { requireBone, wear } from "../../src/character/rig.js";
import { expressive } from "../../src/character/expression.js";
import { Gait } from "../../src/character/gait.js";
import { perform } from "../../src/character/performance.js";

it("accelerates into a step and brakes before reaching the floor target", async () => {
  const world = await createWorld(document.createElement("canvas"));
  const { performance, character } = world;
  performance.move(new Vector3(0, 0, 160));
  performance.step(1 / 120);
  const firstSpeed = character.root.position.z * 120;
  performance.step(0.5);
  const before = character.root.position.z;
  performance.step(1 / 120);
  const cruiseSpeed = (character.root.position.z - before) * 120;
  // A start must build speed; the old direct clip switch jumped to full speed.
  expect(firstSpeed).toBeLessThan(cruiseSpeed / 4);
  let brakingSpeed = cruiseSpeed;
  for (let frame = 0; frame < 300; frame += 1) {
    const previous = character.root.position.z;
    performance.step(1 / 120);
    if (previous > 150 && previous < 155) brakingSpeed = Math.min(brakingSpeed, (character.root.position.z - previous) * 120);
  }
  expect(brakingSpeed).toBeLessThan(cruiseSpeed * 0.85);
  expect(character.root.position.distanceTo(new Vector3(0, 0, 160))).toBeLessThan(0.51);
  world.dispose();
}, 30000);

it("keeps running, retargeting and outfit changes continuous while exposing movement phases", async () => {
  const world = await createWorld(document.createElement("canvas"));
  const { performance, character } = world;
  const joints = ["thigh_l", "thigh_r", "calf_l", "calf_r"].map((name) => requireBone(character.skeleton, name));
  const lengths = joints.map((joint) => joint.position.length());
  let previous = joints.map((joint) => joint.quaternion.clone());
  const seen = new Set<MotionPhase>();
  let largest = 0;
  let worst = 0;
  performance.move(new Vector3(390, 0, 0), Pace.Run);
  for (let frame = 0; frame < 1200; frame += 1) {
    if (frame === 80) performance.move(new Vector3(390, 0, 0));
    if (frame === 110) performance.move(new Vector3(390, 0, 0), Pace.Run);
    if (frame === 180) performance.move(new Vector3(-350, 0, 60), Pace.Run);
    if (frame === 200) wear(character, 1);
    performance.step(1 / 120);
    seen.add(performance.movement.phase);
    const current = joints.map((joint) => joint.quaternion.clone());
    current.forEach((rotation, index) => {
      const last = previous[index];
      if (last === undefined) throw new Error("Expected preceding joint rotation.");
      const angle = last.angleTo(rotation);
      if (angle > largest) { largest = angle; worst = frame; }
    });
    expect(joints.map((joint) => joint.position.length())).toEqual(lengths);
    previous = current;
  }
  expect(largest, `Largest joint step at frame ${String(worst)}`).toBeLessThan(Math.PI / 20);
  expect(seen).toEqual(new Set(Object.values(MotionPhase)));
  expect(character.root.position.distanceTo(new Vector3(-350, 0, 60))).toBeLessThan(0.51);
  expect(performance.movement.pace).toBe(Pace.Walk);
  expect(character.outfits.map((outfit) => outfit.visible)).toEqual([false, true]);
  world.dispose();
}, 30000);

it("lands before a queued run and preserves that request through a greeting", async () => {
  const world = await createWorld(document.createElement("canvas"));
  const { performance, character } = world;
  performance.step(12);
  expect(performance.behavior.airborne).toBe(true);
  performance.move(new Vector3(390, 0, 0), Pace.Run);
  performance.react();
  performance.step(0.2);
  expect(performance.behavior.state).toBe(Activity.Land);
  expect(performance.movement.speed).toBe(0);
  expect(performance.movement.pace).toBe(Pace.Run);
  let ran = false;
  for (let frame = 0; frame < 600; frame += 1) {
    performance.step(1 / 60);
    if (performance.movement.speed > 180) {
      ran = true;
      expect(character.root.position.y).toBe(0);
    }
  }
  expect(ran).toBe(true);
  expect(character.root.position.distanceTo(new Vector3(390, 0, 0))).toBeLessThan(0.51);
  world.dispose();
}, 30000);

it("a double floor tap requests a distinct faster gait through the real input binding", async () => {
  const canvas = document.createElement("canvas");
  canvas.style.cssText = "position:fixed;left:0;top:0;width:824px;height:370.8px";
  document.body.append(canvas);
  const world = await createWorld(canvas);
  const unbind = bindControls(world, document.createElement("button"));
  for (let tap = 0; tap < 2; tap += 1) canvas.dispatchEvent(new PointerEvent("pointerup", {clientX: 700, clientY: 330}));
  world.performance.step(0.7);
  const before = world.character.root.position.clone();
  world.performance.step(0.2);
  // Run must exceed the walking contract (<120 scene units/s), with its own clip.
  expect(world.character.root.position.distanceTo(before) / 0.2).toBeGreaterThan(180);
  unbind();
  world.dispose();
  canvas.remove();
}, 30000);

it("keeps the adapted run upright with softer arms and separately shortened feet", async () => {
  const world = await createWorld(document.createElement("canvas"));
  const { character, performance } = world;
  const source = character.clips.find((clip) => clip.name === "Jog_Fwd_Loop");
  const rest = character.clips.find((clip) => clip.name === "Idle_Loop");
  if (source === undefined || rest === undefined) throw new Error("Expected exported motion assets.");
  const run = expressive(source, "test-run", "run", rest);
  // Export inspection: spine_01 is fixed; spine_02 carries 0.323 radians of jog lean.
  for (const name of ["spine_02", "upperarm_l", "lowerarm_r"]) {
    const before = source.tracks.find((track) => track.name === `${name}.quaternion`);
    const after = run.tracks.find((track) => track.name === `${name}.quaternion`);
    const resting = rest.tracks.find((track) => track.name === `${name}.quaternion`);
    if (!(before instanceof QuaternionKeyframeTrack) || !(after instanceof QuaternionKeyframeTrack) || !(resting instanceof QuaternionKeyframeTrack)) throw new Error("Expected exported rotations.");
    const neutral = new Quaternion().fromArray(resting.values).normalize();
    let original = 0;
    let adapted = 0;
    for (let index = 0; index < before.values.length; index += 4) {
      original = Math.max(original, neutral.angleTo(new Quaternion().fromArray(before.values, index).normalize()));
      adapted = Math.max(adapted, neutral.angleTo(new Quaternion().fromArray(after.values, index).normalize()));
    }
    expect(adapted).toBeLessThan(original * 0.5);
    expect(adapted).toBeGreaterThan(0.001);
  }
  // UAL's independent root-motion exports measure 5.0m jog and 1.30m walk.
  expect(character.runStride / character.walkStride).toBeCloseTo(5 / 1.3);
  performance.mixer.stopAllAction();
  performance.mixer.clipAction(run).play();
  const gait = new Gait(character);
  for (let sample = 0; sample < 32; sample += 1) {
    performance.mixer.setTime(sample * run.duration / 32);
    const feet = ["foot_l", "foot_r"].map((name) => requireBone(character.skeleton, name));
    const before = feet.map((foot) => character.root.worldToLocal(foot.getWorldPosition(new Vector3())));
    gait.step(1, 0.45);
    feet.forEach((foot, index) => {
      const original = before[index];
      if (original === undefined) throw new Error("Expected source foot position.");
      const position = character.root.worldToLocal(foot.getWorldPosition(new Vector3()));
      expect(position.z).toBeCloseTo(original.z * 0.45, 3);
      expect(position.y).toBeCloseTo(original.y, 3);
    });
  }
  world.dispose();
}, 30000);

it("requires nearby consecutive floor taps and leaves delayed or distant taps walking", async () => {
  const canvas = document.createElement("canvas");
  canvas.style.cssText = "position:fixed;left:0;top:0;width:824px;height:370.8px";
  document.body.append(canvas);
  const world = await createWorld(canvas);
  const unbind = bindControls(world, document.createElement("button"));
  const tap = (x: number, y: number): void => { canvas.dispatchEvent(new PointerEvent("pointerup", {clientX: x, clientY: y})); };
  tap(700, 330);
  tap(200, 330);
  expect(world.performance.movement.pace).toBe(Pace.Walk);
  await new Promise<void>((resolve) => setTimeout(resolve, 350));
  tap(200, 330);
  expect(world.performance.movement.pace).toBe(Pace.Walk);
  tap(200, 330);
  expect(world.performance.movement.pace).toBe(Pace.Run);
  tap(200, 330);
  expect(world.performance.movement.pace).toBe(Pace.Walk);
  const torso = requireBone(world.character.skeleton, "spine_03").getWorldPosition(new Vector3()).project(world.camera);
  tap((torso.x + 1) * 412, (1 - torso.y) * 185.4);
  expect(world.performance.behavior.state).toBe(Activity.React);
  unbind();
  world.dispose();
  canvas.remove();
}, 30000);

it("plays the run clip from the continuing stride phase when changing pace", async () => {
  const world = await createWorld(document.createElement("canvas"));
  world.performance.mixer.stopAllAction();
  world.character.root.position.x = -390;
  world.character.root.rotation.y = Math.PI / 2;
  const performance = perform(world.character);
  const loops: string[] = [];
  performance.mixer.addEventListener("loop", (event) => { loops.push(event.action.getClip().name); });
  performance.move(new Vector3(390, 0, 0));
  performance.step(2.4);
  expect(loops).toContain("Fairy_Walk");
  loops.length = 0;
  performance.move(new Vector3(390, 0, 0), Pace.Run);
  // About 70% of a walk cycle is complete here. Even accelerating into the run,
  // its remaining fraction completes in 0.7s; a reset 0.933s clip at <=0.8x cannot.
  performance.step(0.7);
  expect(loops).toContain("Fairy_Run");
  performance.mixer.stopAllAction();
  world.dispose();
}, 30000);

it("advances one calibrated ground stride per completed running cycle", async () => {
  const world = await createWorld(document.createElement("canvas"));
  world.performance.mixer.stopAllAction();
  world.character.root.position.x = -390;
  world.character.root.rotation.y = Math.PI / 2;
  const performance = perform(world.character);
  const contacts: number[] = [];
  performance.mixer.addEventListener("loop", (event) => {
    if (event.action.getClip().name === "Fairy_Run") contacts.push(performance.behavior.position.x);
  });
  performance.move(new Vector3(390, 0, 0));
  performance.step(2.6);
  performance.move(new Vector3(390, 0, 0), Pace.Run);
  performance.step(4);
  const first = contacts[0];
  const second = contacts[1];
  expect(contacts.length).toBeGreaterThanOrEqual(2);
  if (first === undefined || second === undefined) throw new Error("Expected two actual run loop events.");
  const stride = world.character.runStride * 0.45 * world.character.root.scale.x;
  // Loop events are quantized to 60Hz: one sample of the <=350 units/s run is <6 units.
  expect(Math.abs(second - first - stride)).toBeLessThan(6);
  performance.mixer.stopAllAction();
  world.dispose();
}, 30000);
