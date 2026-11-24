import { AnimationAction, AnimationMixer, LoopOnce, Vector3 } from "three";
import type { Character } from "./rig.js";

export interface Performance {
  readonly mixer: AnimationMixer;
  readonly destination: Vector3;
  move: (point: Vector3) => void;
  react: () => void;
  step: (seconds: number) => void;
}

/** One mixer owns the entire body, including every currently worn garment. */
export function perform(character: Character): Performance {
  const mixer = new AnimationMixer(character.root);
  function action(name: string): AnimationAction {
    const clip = character.clips.find((candidate) => candidate.name === name);
    if (clip === undefined) throw new Error(`FAIRY_CLIP_MISSING: Required performance ${name} is absent.`);
    return mixer.clipAction(clip);
  }
  const idle = action("Idle_Loop");
  const walk = action("Walk_Loop");
  const greeting = action("Interact");
  const dance = action("Dance_Loop");
  let active = idle;
  let remaining = 0;
  let danced = true;
  const destination = character.root.position.clone();
  idle.play();
  function transition(next: AnimationAction): void {
    if (active === next) return;
    next.reset().setEffectiveTimeScale(1).setEffectiveWeight(1).play();
    active.crossFadeTo(next, 0.22, false);
    active = next;
  }
  return {
    mixer, destination,
    move(point): void {
      destination.set(Math.max(-390, Math.min(390, point.x)), 0, Math.max(-100, Math.min(160, point.z)));
    },
    react(): void {
      if (remaining > 0) return;
      const next = danced ? greeting : dance;
      danced = !danced;
      next.setLoop(LoopOnce, 1);
      next.clampWhenFinished = true;
      remaining = next.getClip().duration;
      transition(next);
    },
    step(seconds): void {
      if (!Number.isFinite(seconds) || seconds < 0) throw new Error("FAIRY_TIME_INVALID: Frame duration must be finite and nonnegative.");
      if (remaining > 0) {
        remaining = Math.max(0, remaining - seconds);
      } else {
        const delta = destination.clone().sub(character.root.position);
        const distance = delta.length();
        if (distance > 0.5) {
          const target = Math.atan2(delta.x, delta.z);
          const difference = Math.atan2(Math.sin(target - character.root.rotation.y), Math.cos(target - character.root.rotation.y));
          character.root.rotation.y += Math.sign(difference) * Math.min(Math.abs(difference), seconds * 4.5);
          if (Math.abs(difference) < 0.3) {
            transition(walk);
            const advance = Math.min(distance, seconds * character.walkStride * character.root.scale.x / walk.getClip().duration);
            character.root.position.addScaledVector(delta, advance / distance);
          } else transition(idle);
        } else transition(idle);
      }
      mixer.update(seconds);
    },
  };
}
