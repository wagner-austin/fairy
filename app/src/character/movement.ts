import { Activity } from "./behavior.js";
import type { Behavior } from "./behavior.js";

export enum Pace { Walk = "walk", Run = "run" }
export enum MotionPhase { Still = "still", Turn = "turn", Start = "start", Travel = "travel", Stop = "stop" }

/** Ground animation below behavior intent: distance and heading govern the speed envelope. */
export class Movement {
  pace = Pace.Walk;
  phase = MotionPhase.Still;
  speed = 0;

  constructor(readonly walkSpeed: number, readonly runSpeed: number) {}

  step(behavior: Behavior, seconds: number): number {
    if (behavior.state !== Activity.Turn && behavior.state !== Activity.Walk) {
      this.speed = 0;
      this.phase = MotionPhase.Still;
      if (behavior.state === Activity.Rest && behavior.destination.distanceTo(behavior.position) <= 0.5) this.pace = Pace.Walk;
      return 0;
    }
    const delta = behavior.destination.clone().sub(behavior.position);
    const difference = Math.atan2(Math.sin(Math.atan2(delta.x, delta.z) - behavior.yaw), Math.cos(Math.atan2(delta.x, delta.z) - behavior.yaw));
    if (Math.abs(difference) >= 0.3) {
      this.speed = 0;
      this.phase = MotionPhase.Turn;
      return 0;
    }
    const cruise = this.pace === Pace.Run ? this.runSpeed : this.walkSpeed;
    // v² = 2ad: begin braking while there is still room to put the final foot down.
    const limit = Math.min(cruise, Math.sqrt(2 * 300 * delta.length()));
    this.speed = Math.min(limit, this.speed + 650 * seconds);
    this.phase = limit < cruise ? MotionPhase.Stop : this.speed < cruise ? MotionPhase.Start : MotionPhase.Travel;
    return this.speed;
  }
}
