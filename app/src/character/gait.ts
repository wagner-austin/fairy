import { Quaternion, Vector3 } from "three";
import type { Bone } from "three";
import { requireBone } from "./rig.js";
import type { Character } from "./rig.js";

/** Shared by root travel and foot placement: shortening a stride must change both. */
export const strideScale = 0.68;
export const runStrideScale = 0.45;

function aim(bone: Bone, from: Vector3, to: Vector3): void {
  const world = bone.getWorldQuaternion(new Quaternion());
  const parent = world.clone().multiply(bone.quaternion.clone().invert());
  bone.quaternion.copy(parent.invert().multiply(new Quaternion().setFromUnitVectors(from.normalize(), to.normalize())).multiply(world));
  bone.updateWorldMatrix(false, true);
}

/** Two-bone IK keeps the source foot orientation and limb lengths while narrowing each step. */
export class Gait {
  private readonly legs: readonly { readonly hip: Bone; readonly knee: Bone; readonly foot: Bone }[];

  constructor(private readonly character: Character) {
    this.legs = ["l", "r"].map((side) => ({
      hip: requireBone(character.skeleton, `thigh_${side}`),
      knee: requireBone(character.skeleton, `calf_${side}`),
      foot: requireBone(character.skeleton, `foot_${side}`),
    }));
  }

  step(weight: number, reach = strideScale): void {
    if (weight === 0) return;
    const root = this.character.root;
    root.updateMatrixWorld(true);
    for (const { hip, knee, foot } of this.legs) {
      const a = hip.getWorldPosition(new Vector3());
      const b = knee.getWorldPosition(new Vector3());
      const c = foot.getWorldPosition(new Vector3());
      const footRotation = foot.getWorldQuaternion(new Quaternion());
      const target = root.worldToLocal(c.clone());
      target.x *= 1 - 0.16 * weight;
      target.z *= 1 - (1 - reach) * weight;
      root.localToWorld(target);
      const upper = a.distanceTo(b);
      const lower = b.distanceTo(c);
      const axis = target.clone().sub(a).normalize();
      const distance = Math.min(upper + lower - 0.0001, Math.max(Math.abs(upper - lower) + 0.0001, a.distanceTo(target)));
      const along = (upper * upper - lower * lower + distance * distance) / (2 * distance);
      // Measure the source bend against its ORIGINAL foot, never the shortened target.
      // Keep that anatomical bend plane as the foot target and clip weight change.
      const sourceAxis = c.clone().sub(a).normalize();
      const pole = b.clone().sub(a);
      pole.addScaledVector(sourceAxis, -pole.dot(sourceAxis));
      const bend = pole.addScaledVector(axis, -pole.dot(axis)).normalize();
      const nextKnee = a.clone().addScaledVector(axis, along).addScaledVector(bend, Math.sqrt(Math.max(0, upper * upper - along * along)));
      aim(hip, b.clone().sub(a), nextKnee.clone().sub(a));
      const movedKnee = knee.getWorldPosition(new Vector3());
      aim(knee, foot.getWorldPosition(new Vector3()).sub(movedKnee), target.clone().sub(movedKnee));
      const footParent = foot.getWorldQuaternion(new Quaternion()).multiply(foot.quaternion.clone().invert());
      foot.quaternion.copy(footParent.invert().multiply(footRotation));
    }
  }
}
