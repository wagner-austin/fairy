import { Euler, Quaternion, Vector3 } from "three";
import type { Bone } from "three";
import { Activity } from "./behavior.js";
import { requireBone } from "./rig.js";
import type { Character } from "./rig.js";

/** Camera-independent attention, layered after clips in the shared skeleton. */
export class Attention {
  readonly direction = new Vector3(0, 0, 1);
  private readonly head: Bone;
  private readonly neck: Bone;
  private readonly face: Vector3;
  private yaw = 0;
  private pitch = 0;

  constructor(private readonly character: Character) {
    this.head = requireBone(character.skeleton, "Head");
    this.neck = requireBone(character.skeleton, "neck_01");
    const inverse = character.skeleton.boneInverses[character.skeleton.bones.indexOf(this.head)];
    if (inverse === undefined) throw new Error("FAIRY_HEAD_BIND: Head requires its exported inverse bind matrix.");
    // The face points along model +Z in the exported rest pose, not head-local +Z.
    this.face = new Vector3(0, 0, 1).transformDirection(inverse);
  }

  step(state: Activity, clock: number, seconds: number): void {
    const root = this.character.root;
    root.updateMatrixWorld(true);
    const orientation = root.getWorldQuaternion(new Quaternion());
    const local = this.direction.clone().applyQuaternion(orientation.clone().invert());
    const engaged = state === Activity.Rest || state === Activity.Look || state === Activity.React;
    const scan = state === Activity.React ? 0 : 0.1 * Math.sin(clock * 0.73) + 0.045 * Math.sin(clock * 1.43);
    const yaw = engaged ? Math.atan2(local.x, local.z) + scan : scan;
    const pitch = engaged ? Math.atan2(local.y, Math.hypot(local.x, local.z)) + 0.14 + 0.025 * Math.sin(clock * 1.1) : 0.08;
    const easing = 1 - Math.exp(-seconds * 7);
    this.yaw += (Math.max(-0.9, Math.min(0.9, yaw)) - this.yaw) * easing;
    this.pitch += (Math.max(-0.25, Math.min(0.6, pitch)) - this.pitch) * easing;
    const desired = new Vector3(0, 0, 1).applyEuler(new Euler(-this.pitch, this.yaw, 0, "YXZ")).applyQuaternion(orientation);
    const current = this.face.clone().applyQuaternion(this.head.getWorldQuaternion(new Quaternion()));
    const correction = new Quaternion().setFromUnitVectors(current, desired);
    const neckWorld = this.neck.getWorldQuaternion(new Quaternion());
    const neckParent = neckWorld.clone().multiply(this.neck.quaternion.clone().invert());
    this.neck.quaternion.copy(neckParent.invert().multiply(new Quaternion().slerp(correction, 0.28)).multiply(neckWorld));
    root.updateMatrixWorld(true);
    const headWorld = this.head.getWorldQuaternion(new Quaternion());
    const headParent = headWorld.clone().multiply(this.head.quaternion.clone().invert());
    const remaining = new Quaternion().setFromUnitVectors(this.face.clone().applyQuaternion(headWorld), desired);
    this.head.quaternion.copy(headParent.invert().multiply(remaining).multiply(headWorld)).normalize();
  }
}
