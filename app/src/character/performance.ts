import { AnimationAction, AnimationMixer, LoopOnce } from "three";
import type { AnimationClip, Vector3 } from "three";
import type { Character } from "./rig.js";
import { Activity, Behavior } from "./behavior.js";
import { expressive } from "./expression.js";
import { Attention } from "./attention.js";
import { Gait, strideScale } from "./gait.js";

export interface Performance {
  readonly mixer: AnimationMixer;
  readonly destination: Vector3;
  readonly behavior: Behavior;
  readonly attention: Attention;
  readonly lift: number;
  move: (point: Vector3) => void;
  react: () => void;
  step: (seconds: number) => void;
}

/** Behavior owns intent and transitions; this single mixer owns body and every garment. */
export function perform(character: Character): Performance {
  const mixer = new AnimationMixer(character.root);
  function clip(name: string): AnimationClip {
    const found = character.clips.find((candidate) => candidate.name === name);
    if (found === undefined) throw new Error(`FAIRY_CLIP_MISSING: Required performance ${name} is absent.`);
    return found;
  }
  const relaxed = clip("Idle_Loop");
  const idle = mixer.clipAction(expressive(relaxed, "Fairy_Rest", "rest", relaxed));
  const look = mixer.clipAction(expressive(relaxed, "Fairy_Look", "look", relaxed));
  const walk = mixer.clipAction(expressive(clip("Walk_Loop"), "Fairy_Walk", "walk", relaxed));
  const fly = mixer.clipAction(expressive(clip("Jump_Loop"), "Fairy_Flight", "fly", relaxed));
  const takeoff = mixer.clipAction(expressive(clip("Jump_Start"), "Fairy_Takeoff", "launch", relaxed));
  const landing = mixer.clipAction(clip("Jump_Land"));
  const greeting = mixer.clipAction(clip("Interact"));
  const dance = mixer.clipAction(clip("Dance_Loop"));
  for (const action of [takeoff, landing, greeting, dance]) {
    action.setLoop(LoopOnce, 1);
    action.clampWhenFinished = true;
  }
  const behavior = new Behavior(character.root.position, character.root.rotation.y, character.walkStride * strideScale * character.root.scale.x / walk.getClip().duration);
  const attention = new Attention(character);
  const gait = new Gait(character);
  let active = idle;
  let reaction = greeting;
  let danced = true;
  let lift = 0;
  idle.play();
  // Establish the first visible pose before input can start a crossfade from rest.
  mixer.update(0);
  function transition(next: AnimationAction): void {
    if (active === next) return;
    next.reset().setEffectiveTimeScale(1).setEffectiveWeight(1).play();
    active.crossFadeTo(next, 0.22, false);
    active = next;
  }
  function animate(seconds: number): void {
    const actions: Record<Activity, AnimationAction> = {
      [Activity.Rest]: idle, [Activity.Look]: look, [Activity.Turn]: walk,
      [Activity.Walk]: walk, [Activity.Takeoff]: takeoff, [Activity.Fly]: fly,
      [Activity.Land]: landing, [Activity.React]: reaction,
    };
    const descending = behavior.state === Activity.Land && behavior.age < 0.65;
    const settling = (behavior.state === Activity.Rest || behavior.state === Activity.Look) && behavior.turning;
    transition(descending ? fly : settling ? walk : actions[behavior.state]);
    walk.setEffectiveTimeScale(behavior.state === Activity.Turn ? 1.4 : 1);
    takeoff.setEffectiveTimeScale(takeoff.getClip().duration / 1.1);
    // Descend in a tucked aerial pose; play the contact/recovery clip near the floor.
    mixer.update(seconds);
    character.root.position.copy(behavior.position);
    character.root.rotation.y = behavior.yaw;
    character.root.rotation.z = behavior.bank;
    gait.step(walk.getEffectiveWeight() * Number(walk.isRunning()));
    attention.step(behavior.state, behavior.clock, seconds);
    const target = behavior.airborne && (behavior.state !== Activity.Land || behavior.age < 0.8) ? 1 : 0;
    lift += (target - lift) * (1 - Math.exp(-seconds * 8));
  }
  return {
    mixer, destination: behavior.destination, behavior, attention,
    get lift(): number { return lift; },
    move(point): void { behavior.move(point); },
    react(): void {
      const next = danced ? greeting : dance;
      if (!behavior.react(next.getClip().duration)) return;
      reaction = next;
      danced = !danced;
      if (behavior.state === Activity.React) transition(next);
    },
    step(seconds): void {
      if (!Number.isFinite(seconds) || seconds < 0) throw new Error("FAIRY_TIME_INVALID: Frame duration must be finite and nonnegative.");
      // Resume a suspended browser without replaying hours of animation on one frame.
      let remaining = Math.min(seconds, 60);
      while (remaining > 0) {
        const delta = Math.min(1 / 60, remaining);
        behavior.viewerYaw = Math.atan2(attention.direction.x, attention.direction.z);
        behavior.step(delta);
        animate(delta);
        remaining = Math.max(0, remaining - delta);
      }
    },
  };
}
