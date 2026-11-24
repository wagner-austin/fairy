import {
  AdditiveBlending, CanvasTexture, DoubleSide, Group, Mesh, MeshBasicMaterial,
  OrthographicCamera, PlaneGeometry, SphereGeometry, Sprite, SpriteMaterial, Texture,
} from "three";
import { requireBone } from "../character/rig.js";
import type { Character } from "../character/rig.js";

export interface Decor {
  readonly wings: readonly Mesh[];
  readonly light: Sprite;
  readonly foliage: Mesh;
  animate: (time: number, lift: number) => void;
}

/** Attach painted wings to the torso bone and a small botanical crown to the head. */
export function dressFairy(character: Character, atlas: Texture, camera: OrthographicCamera, canvas: HTMLCanvasElement, leaves: Texture): Decor {
  const context = canvas.getContext("2d");
  if (context === null) throw new Error("FAIRY_GLOW_CONTEXT: Painted light needs a 2D texture canvas.");
  const wings: Mesh[] = [];
  for (const direction of [-1, 1]) {
    const texture = atlas.clone();
    texture.repeat.set(1 / 3, 1 / 2);
    texture.offset.set(direction === -1 ? 0 : 1 / 3, 0);
    const geometry = new PlaneGeometry(0.9, 0.9);
    geometry.translate(direction * 0.36, 0.1, 0);
    const material = new MeshBasicMaterial({ map: texture, transparent: true, side: DoubleSide, alphaTest: 0.02, depthWrite: false, color: 0xe4c9bb });
    const wing = new Group();
    wing.position.set(0, 1.35, -0.15);
    const mesh = new Mesh(geometry, material);
    wing.add(mesh);
    character.root.add(wing);
    character.root.updateMatrixWorld(true);
    requireBone(character.skeleton, "spine_03").attach(wing);
    wings.push(mesh);
  }
  const crown = new Group();
  for (let index = 0; index < 9; index += 1) {
    const flower = new Mesh(new SphereGeometry(0.025, 8, 6), new MeshBasicMaterial({ color: index % 2 === 0 ? 0xedbc9e : 0x927c45 }));
    const angle = index * Math.PI / 8;
    flower.position.set(Math.cos(angle) * 0.12, 1.77 + Math.sin(angle) * 0.035, 0.08 + Math.sin(angle) * 0.10);
    crown.add(flower);
  }
  character.root.add(crown);
  character.root.updateMatrixWorld(true);
  requireBone(character.skeleton, "Head").attach(crown);
  canvas.width = 128;
  canvas.height = 128;
  const gradient = context.createRadialGradient(64, 64, 0, 64, 64, 64);
  gradient.addColorStop(0, "rgba(255,182,80,0.7)");
  gradient.addColorStop(0.4, "rgba(255,150,60,0.25)");
  gradient.addColorStop(1, "rgba(255,130,50,0)");
  context.fillStyle = gradient;
  context.fillRect(0, 0, 128, 128);
  const light = new Sprite(new SpriteMaterial({ map: new CanvasTexture(canvas), transparent: true, blending: AdditiveBlending, depthTest: false, depthWrite: false }));
  // Camera-local pixels: the lamp shade is at (245, 235) in the painted plate.
  light.position.set(-555, 125, -1000);
  light.scale.set(500, 420, 1);
  light.renderOrder = 20;
  camera.add(light);
  const foliage = new Mesh(new PlaneGeometry(400, 400).translate(200, 200, 0), new MeshBasicMaterial({ map: leaves, transparent: true, depthWrite: false, depthTest: false }));
  foliage.position.set(-810, -375, -900);
  foliage.renderOrder = 30;
  camera.add(foliage);
  let wingPhase = 0;
  let previous = 0;
  return { wings, light, foliage, animate(time, lift): void {
    wingPhase += Math.max(0, time - previous) * (5.5 + lift * 27);
    previous = time;
    wings.forEach((wing, index) => {
      wing.rotation.set(0, (index === 0 ? -1 : 1) * (0.25 + Math.sin(wingPhase) * (0.16 + lift * 0.65)), 0);
    });
    light.material.opacity = 0.35 + 0.22 * Math.sin(time * 1.7) + 0.06 * Math.sin(time * 4.1);
    foliage.rotation.z = Math.sin(time * 0.8) * 0.025;
  } };
}
