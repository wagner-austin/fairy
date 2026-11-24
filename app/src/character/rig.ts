import {
  AnimationClip, Bone, DataTexture, Group, Mesh, MeshStandardMaterial, MeshToonMaterial,
  NearestFilter, Object3D, Quaternion, QuaternionKeyframeTrack, RedFormat, Skeleton, SkinnedMesh, VectorKeyframeTrack,
} from "three";

export interface Character {
  readonly root: Group;
  readonly skeleton: Skeleton;
  readonly outfits: readonly Group[];
  readonly clips: readonly AnimationClip[];
  readonly walkStride: number;
  readonly runStride: number;
}

/** Require an actual skin; an unrigged illustration cannot satisfy this contract. */
export function requireSkin(root: Object3D): SkinnedMesh {
  let skin: SkinnedMesh | undefined;
  root.traverse((node) => { if (node instanceof SkinnedMesh) skin = node; });
  if (skin === undefined) throw new Error("FAIRY_SKIN_MISSING: Character must contain a skinned mesh.");
  return skin;
}

export function requireBone(skeleton: Skeleton, name: string): Bone {
  const bone = skeleton.bones.find((candidate) => candidate.name === name);
  if (bone === undefined) throw new Error(`FAIRY_BONE_MISSING: Required joint ${name} is absent.`);
  return bone;
}

/** Bind fitted garments to the same live bones, preserving each mesh's inverse bind. */
export function attachPart(root: Group, part: Group, skeleton: Skeleton): void {
  part.updateMatrixWorld(true);
  const meshes: SkinnedMesh[] = [];
  part.traverse((node) => { if (node instanceof SkinnedMesh) meshes.push(node); });
  if (meshes.length === 0) throw new Error("FAIRY_PART_UNRIGGED: Garments and hair must be weighted.");
  for (const mesh of meshes) {
    const bones = mesh.skeleton.bones.map((bone) => requireBone(skeleton, bone.name));
    mesh.skeleton.boneInverses.forEach((inverse, index) => {
      const bone = bones[index];
      if (bone === undefined) throw new Error("FAIRY_BIND_COUNT: Skin joint and inverse counts differ.");
      const canonical = skeleton.boneInverses[skeleton.bones.indexOf(bone)];
      if (canonical === undefined || inverse.elements.some((value, element) => {
        const expected = canonical.elements[element];
        return expected === undefined || Math.abs(value - expected) > 0.0001;
      })) {
        throw new Error(`FAIRY_BIND_POSE: Garment rest pose differs at ${bone.name}.`);
      }
    });
    const bound = new Skeleton(bones, mesh.skeleton.boneInverses.map((inverse) => inverse.clone()));
    root.attach(mesh);
    mesh.bind(bound, mesh.bindMatrix);
  }
}

/** Painted color remains the source; specular and normal-map gloss are deliberately absent. */
export function paintMaterials(root: Object3D): void {
  const ramp = new DataTexture(new Uint8Array([110, 145, 175, 205, 230, 250]), 6, 1, RedFormat);
  ramp.minFilter = NearestFilter;
  ramp.magFilter = NearestFilter;
  ramp.needsUpdate = true;
  root.traverse((node) => {
    if (!(node instanceof Mesh)) return;
    const materials = Array.isArray(node.material) ? node.material : [node.material];
    const painted = materials.map((material) => {
      if (!(material instanceof MeshStandardMaterial)) {
        throw new Error("FAIRY_MATERIAL_UNSUPPORTED: Expected exported glTF standard materials.");
      }
      const painted = new MeshToonMaterial({
        map: material.map, color: material.color, side: material.side,
        transparent: material.transparent, opacity: material.opacity,
        alphaTest: material.alphaTest, gradientMap: ramp,
      });
      if (material.name === "MI_Hair_2") painted.color.set(0x6b351e);
      return painted;
    });
    const first = painted[0];
    if (first === undefined) throw new Error("FAIRY_MATERIAL_MISSING: Mesh has no surface material.");
    node.material = Array.isArray(node.material) ? painted : first;
    node.castShadow = true;
    node.frustumCulled = false;
  });
}

/** Keep target limb lengths; only pelvis translation carries the source body's bob. */
export function retargetClips(clips: readonly AnimationClip[], source: Skeleton, target: Skeleton): AnimationClip[] {
  const sourcePelvis = requireBone(source, "pelvis");
  const targetPelvis = requireBone(target, "pelvis");
  const ratio = targetPelvis.position.length() / sourcePelvis.position.length();
  return clips.map((clip) => {
    const tracks = clip.tracks.filter((track) => !track.name.endsWith(".position") || track.name === "pelvis.position")
      .map((track) => {
        const copy = track.clone();
        if (copy instanceof VectorKeyframeTrack && copy.name === "pelvis.position") {
          copy.values = copy.values.map((value) => value * ratio);
        }
        if (copy instanceof QuaternionKeyframeTrack) {
          const name = copy.name.slice(0, copy.name.lastIndexOf("."));
          const offset = requireBone(target, name).quaternion.clone()
            .multiply(requireBone(source, name).quaternion.clone().invert());
          const value = new Quaternion();
          for (let index = 0; index < copy.values.length; index += 4) {
            value.fromArray(copy.values, index).premultiply(offset).normalize().toArray(copy.values, index);
          }
        }
        return copy;
      });
    return new AnimationClip(clip.name, clip.duration, tracks);
  });
}

export function assembleCharacter(head: Group, hair: Group, outfits: readonly Group[], motion: Group, clips: readonly AnimationClip[]): Character {
  const skeleton = requireSkin(head).skeleton;
  const root = new Group();
  root.add(head);
  root.updateMatrixWorld(true);
  attachPart(root, hair, skeleton);
  const fitted = outfits.map((outfit) => {
    const group = new Group();
    root.add(group);
    attachPart(group, outfit, skeleton);
    return group;
  });
  paintMaterials(root);
  const source = requireSkin(motion).skeleton;
  const legLength = (rig: Skeleton): number => requireBone(rig, "calf_l").position.length() + requireBone(rig, "foot_l").position.length();
  // UAL1 Walk_Loop root-motion export travels 1.30 metres in 1.333333 seconds.
  const ratio = legLength(skeleton) / legLength(source);
  // The same root-motion archive's Jog_Fwd_Loop travels 5.0 metres in 0.933333 seconds.
  return { root, skeleton, outfits: fitted, clips: retargetClips(clips, source, skeleton), walkStride: 1.3 * ratio, runStride: 5 * ratio };
}

export function wear(character: Character, index: number): void {
  if (character.outfits[index] === undefined) throw new Error("FAIRY_OUTFIT_UNKNOWN: Outfit index is not loaded.");
  character.outfits.forEach((outfit, candidate) => { outfit.visible = candidate === index; });
}
