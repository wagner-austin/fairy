import { afterAll, beforeAll, expect, it } from "vitest";
import { AnimationClip, Group, Matrix4, Mesh, MeshBasicMaterial, MeshStandardMaterial, MeshToonMaterial, PlaneGeometry, Quaternion, QuaternionKeyframeTrack, Skeleton, SkinnedMesh, Texture, Vector3 } from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { createWorld } from "../../src/trial/world.js";
import type { World } from "../../src/trial/world.js";
import { attachPart, paintMaterials, requireBone, requireSkin, retargetClips, wear } from "../../src/character/rig.js";
import { perform } from "../../src/character/performance.js";
import { bindControls, interact } from "../../src/trial/input.js";
import { dressFairy } from "../../src/trial/decor.js";
import { startTrial } from "../../src/trial/entry.js";

let world: World;
function required<T>(value: T | undefined): T {
  if (value === undefined) throw new Error("Test asset is missing its required element.");
  return value;
}
const canvas = document.createElement("canvas");
beforeAll(async () => {
  canvas.style.cssText = "position:fixed;left:0;top:0;width:824px;height:370.8px";
  document.body.append(canvas);
  world = await createWorld(canvas);
}, 30000);
afterAll(() => { world.dispose(); canvas.remove(); });

it("draws the shipped skinned character rather than merely loading invisible meshes", () => {
  world.render(0);
  // Actual skin submissions must exceed the tiny light/shadow/particle geometry.
  expect(world.renderer.info.render.triangles).toBeGreaterThan(10000);
  expect(world.character.skeleton.bones).toHaveLength(65);
  const skin = requireSkin(world.character.root);
  expect(skin.geometry.getAttribute("skinWeight").count).toBeGreaterThan(500);
  expect(world.character.clips.map((clip) => clip.name)).toContain("Walk_Loop");
  expect(world.character.clips.map((clip) => clip.name)).toContain("Sitting_Enter");
  expect(world.character.walkStride).toBeGreaterThan(1);
  expect(world.character.walkStride).toBeLessThan(1.5);
  world.character.outfits.forEach((outfit) => {
    outfit.traverse((mesh) => {
      if (mesh instanceof SkinnedMesh) {
        mesh.skeleton.bones.forEach((bone) => expect(bone).toBe(requireBone(world.character.skeleton, bone.name)));
      }
    });
  });
});

it("preserves limb lengths and texture surfaces while animating both outfits", () => {
  const knee = requireBone(world.character.skeleton, "calf_l");
  const rest = knee.position.clone();
  const hand = requireBone(world.character.skeleton, "hand_l");
  const before = hand.quaternion.clone();
  world.performance.react();
  world.render(0.4);
  expect(knee.position.toArray()).toEqual(rest.toArray());
  expect(hand.quaternion.equals(before)).toBe(false);
  wear(world.character, 1);
  expect(world.character.outfits.map((outfit) => outfit.visible)).toEqual([false, true]);
  world.render(0.6);
  expect(world.renderer.info.render.triangles).toBeGreaterThan(10000);
  wear(world.character, 0);
  expect(world.character.outfits.map((outfit) => outfit.visible)).toEqual([true, false]);
  expect(() => wear(world.character, 2)).toThrow("FAIRY_OUTFIT_UNKNOWN");
});

it("turns before walking, reaches bounded floor targets and resumes after a whole-body reaction", () => {
  const character = world.character;
  world.performance.mixer.stopAllAction();
  character.root.position.set(0, 0, 0);
  character.root.rotation.y = 0;
  const performance = perform(character);
  performance.move(new Vector3(800, 45, -300));
  expect(performance.destination.toArray()).toEqual([390, 0, -100]);
  performance.step(0.1);
  expect(character.root.position.toArray()).toEqual([0, 0, 0]);
  expect(character.root.rotation.y).toBeCloseTo(0.45);
  for (let frame = 0; frame < 240; frame += 1) performance.step(1 / 30);
  expect(character.root.position.distanceTo(performance.destination)).toBeLessThan(0.51);
  performance.react();
  performance.step(0.2);
  const playing = performance.mixer.existingAction(required(character.clips.find((clip) => clip.name === "Interact")));
  expect(playing?.time).toBeCloseTo(0.2);
  performance.react();
  performance.step(0.2);
  expect(playing?.time).toBeCloseTo(0.4);
  expect(playing?.getEffectiveWeight()).toBeCloseTo(1);
  performance.move(new Vector3(-800, 0, 900));
  const paused = character.root.position.clone();
  performance.step(0.1);
  expect(character.root.position.toArray()).toEqual(paused.toArray());
  for (let frame = 0; frame < 360; frame += 1) performance.step(1 / 30);
  expect(character.root.position.distanceTo(new Vector3(-390, 0, 160))).toBeLessThan(0.51);
  performance.react();
  performance.step(0.4);
  expect(performance.mixer.time).toBeGreaterThan(20);
  expect(() => performance.step(-1)).toThrow("FAIRY_TIME_INVALID");
  expect(() => performance.step(NaN)).toThrow("FAIRY_TIME_INVALID");
  expect(() => perform({ ...character, clips: [] })).toThrow("FAIRY_CLIP_MISSING");
  performance.mixer.stopAllAction();
});

it("refuses unrigged parts, missing bones and unsupported materials by name", () => {
  expect(() => requireSkin(new Group())).toThrow("FAIRY_SKIN_MISSING");
  expect(() => requireBone(world.character.skeleton, "absent")).toThrow("FAIRY_BONE_MISSING");
  expect(() => attachPart(new Group(), new Group(), world.character.skeleton)).toThrow("FAIRY_PART_UNRIGGED");
  expect(() => paintMaterials(new Mesh(new PlaneGeometry(), new MeshBasicMaterial()))).toThrow("FAIRY_MATERIAL_UNSUPPORTED");
  expect(() => paintMaterials(new Mesh(new PlaneGeometry(), []))).toThrow("FAIRY_MATERIAL_MISSING");
  const grouped = new Mesh(new PlaneGeometry(), [new MeshStandardMaterial(), new MeshStandardMaterial()]);
  paintMaterials(grouped);
  expect(grouped.material.every((material) => material instanceof MeshToonMaterial)).toBe(true);
  const unavailable = document.createElement("canvas");
  expect(unavailable.getContext("webgl2")).not.toBeNull();
  const background = world.scene.background;
  if (!(background instanceof Texture)) throw new Error("Expected the actual painted background texture.");
  expect(() => dressFairy(world.character, background, world.camera, unavailable, background)).toThrow("FAIRY_GLOW_CONTEXT");
});

it("moves visible light and wing joints while the character stands still", () => {
  world.character.root.position.set(0, 0, 0);
  world.render(12);
  const light = world.decor.light.material.opacity;
  const lamp = world.lamp.intensity;
  const foliage = world.decor.foliage.rotation.z;
  const wing = required(world.decor.wings[0]).rotation.y;
  const mote = required(world.motes.children[0]).position.clone();
  world.render(13);
  expect(world.decor.light.material.opacity).not.toBeCloseTo(light, 2);
  expect(world.lamp.intensity).not.toBeCloseTo(lamp, 2);
  expect(world.lamp.intensity).toBeGreaterThan(1);
  expect(world.decor.foliage.rotation.z).not.toBeCloseTo(foliage, 4);
  expect(required(world.decor.wings[0]).rotation.y).not.toBeCloseTo(wing, 2);
  expect(required(world.motes.children[0]).position.equals(mote)).toBe(false);
  expect(world.shadow.position.x).toBe(world.character.root.position.x);
});

it("projects touch through the renderer camera and removes input listeners on disposal", () => {
  world.character.root.position.set(0, 0, 0);
  world.character.root.rotation.y = 0;
  world.render(14);
  interact(world, 550, 330);
  expect(world.performance.destination.x).toBeGreaterThan(100);
  expect(world.performance.destination.y).toBe(0);
  const button = document.createElement("button");
  document.body.append(button);
  const unbind = bindControls(world, button);
  button.click();
  expect(world.character.outfits.map((outfit) => outfit.visible)).toEqual([false, true]);
  button.click();
  expect(world.character.outfits.map((outfit) => outfit.visible)).toEqual([true, false]);
  canvas.dispatchEvent(new PointerEvent("pointerup", { clientX: 250, clientY: 330 }));
  expect(world.performance.destination.x).toBeLessThan(-100);
  unbind();
  const before = world.performance.destination.clone();
  canvas.dispatchEvent(new PointerEvent("pointerup", { clientX: 550, clientY: 330 }));
  button.click();
  expect(world.performance.destination.toArray()).toEqual(before.toArray());
  expect(world.character.outfits.map((outfit) => outfit.visible)).toEqual([true, false]);
  button.remove();
});

it("hits the visible body without treating hidden outfits as targets, and ignores a ray parallel to the floor", () => {
  world.character.root.position.set(0, 0, 0);
  world.performance.move(new Vector3());
  world.render(20);
  const torso = requireBone(world.character.skeleton, "spine_03").getWorldPosition(new Vector3());
  torso.project(world.camera);
  const before = world.performance.destination.clone();
  interact(world, (torso.x + 1) * 412, (1 - torso.y) * 185.4);
  expect(world.performance.destination.toArray()).toEqual(before.toArray());
  const clip = required(world.character.clips.find((entry) => entry.name === "Dance_Loop"));
  expect(world.performance.mixer.existingAction(clip)?.isRunning()).toBe(true);
  const rotation = world.camera.quaternion.clone();
  world.camera.lookAt(world.camera.position.clone().add(new Vector3(1, 0, 0)));
  interact(world, 412, 185.4);
  expect(world.performance.destination.toArray()).toEqual(before.toArray());
  world.camera.quaternion.copy(rotation);
});

it("rejects garment bind matrices that would detach the shoulder or stretch a limb", async () => {
  const canonical = world.character.skeleton;
  const outfit = (await new GLTFLoader().loadAsync("/rose3d/hair.glb")).scene;
  const skin = requireSkin(outfit);
  const original = required(skin.skeleton.boneInverses[0]).clone();
  required(skin.skeleton.boneInverses[0]).elements[12] = 1;
  expect(() => attachPart(new Group(), outfit, canonical)).toThrow("FAIRY_BIND_POSE");
  required(skin.skeleton.boneInverses[0]).copy(original);
  skin.skeleton.boneInverses.push(new Matrix4());
  expect(() => attachPart(new Group(), outfit, canonical)).toThrow("FAIRY_BIND_COUNT");
  skin.skeleton.boneInverses.pop();
  const missing = new Skeleton(canonical.bones, canonical.boneInverses.map((matrix) => matrix.clone()));
  missing.boneInverses.pop();
  expect(() => attachPart(new Group(), outfit, missing)).toThrow("FAIRY_BIND_POSE");
  required(missing.boneInverses[0]).elements.splice(0);
  expect(() => attachPart(new Group(), outfit, missing)).toThrow("FAIRY_BIND_POSE");
});

it("releases real geometry and material arrays when the renderer is disposed", async () => {
  const own = await createWorld(document.createElement("canvas"));
  const geometry = new PlaneGeometry();
  const first = new MeshStandardMaterial();
  const second = new MeshStandardMaterial();
  let released = 0;
  geometry.addEventListener("dispose", () => { released += 1; });
  first.addEventListener("dispose", () => { released += 1; });
  second.addEventListener("dispose", () => { released += 1; });
  own.scene.add(new Mesh(geometry, [first, second]));
  own.dispose();
  expect(released).toBe(3);
}, 30000);

it("rejects incomplete trial markup and starts the real page lifecycle", async () => {
  const empty = document.implementation.createHTMLDocument();
  await expect(startTrial(empty)).rejects.toThrow("FAIRY_TRIAL_MARKUP");
  empty.body.innerHTML = "<canvas></canvas><button></button><output></output>";
  const stop = await startTrial(empty);
  await new Promise<void>((resolve) => requestAnimationFrame(() => resolve()));
  expect(empty.querySelector("output")?.textContent).toContain("Tap the floor");
  const button = empty.querySelector("button");
  if (button === null) throw new Error("Expected the outfit button.");
  button.click();
  expect(button.textContent).toBe("Home outfit");
  stop();
  button.click();
  expect(button.textContent).toBe("Home outfit");
}, 30000);

it("keeps generated walking destinations on the floor and within the clear central lane", () => {
  const character = world.character;
  let seed = 76231;
  for (let sample = 0; sample < 24; sample += 1) {
    seed = (seed * 1664525 + 1013904223) >>> 0;
    const x = seed % 2401 - 1200;
    seed = (seed * 1664525 + 1013904223) >>> 0;
    const z = seed % 1601 - 800;
    character.root.position.set(0, 0, 0);
    const performance = perform(character);
    performance.move(new Vector3(x, 80, z));
    for (let frame = 0; frame < 100; frame += 1) {
      performance.step(0.1);
      expect(character.root.position.y).toBe(0);
      expect(Math.abs(character.root.position.x)).toBeLessThanOrEqual(390.000001);
      expect(character.root.position.z).toBeGreaterThanOrEqual(-100.000001);
      expect(character.root.position.z).toBeLessThanOrEqual(160.000001);
    }
    expect(character.root.position.distanceTo(performance.destination)).toBeLessThan(0.51);
    performance.mixer.stopAllAction();
  }
});

it("maps the source rest rotations to the character rest rotations instead of tipping her head and feet", async () => {
  const loader = new GLTFLoader();
  const [sourceAsset, targetAsset] = await Promise.all([loader.loadAsync("/rose3d/motions.glb"), loader.loadAsync("/rose3d/head.glb")]);
  const source = requireSkin(sourceAsset.scene).skeleton;
  const target = requireSkin(targetAsset.scene).skeleton;
  const names = ["Head", "neck_01", "spine_03", "foot_l", "foot_r"];
  const tracks = names.map((name) => {
    const q = requireBone(source, name).quaternion.toArray();
    return new QuaternionKeyframeTrack(`${name}.quaternion`, [0, 1], [...q, ...q]);
  });
  const result = required(retargetClips([new AnimationClip("rest", 1, tracks)], source, target)[0]);
  for (const [index, name] of names.entries()) {
    const actual = new Quaternion().fromArray(required(result.tracks[index]).values);
    expect(actual.angleTo(requireBone(target, name).quaternion)).toBeLessThan(0.001);
  }
});
