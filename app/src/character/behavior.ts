import { Vector3 } from "three";

export enum Activity {
  Rest = "rest", Look = "look", Turn = "turn", Walk = "walk",
  Takeoff = "takeoff", Fly = "fly", Land = "land", React = "react",
}

const smooth = (value: number): number => value * value * (3 - 2 * value);

/** Deterministic locomotion/idle state machine. Touch preempts autonomy; air exits through landing. */
export class Behavior {
  state = Activity.Rest;
  age = 0;
  clock = 0;
  bank = 0;
  yaw: number;
  viewerYaw = 0;
  turning = false;
  readonly position: Vector3;
  readonly destination: Vector3;
  private readonly origin = new Vector3();
  private quietUntil = 0;
  private nextIdle = 3;
  private choice = 0;
  private turnSpeed = 0;
  private reaction = 0;
  private landingHeight = 0;

  constructor(position: Vector3, yaw: number, private readonly speed: number) {
    this.position = position.clone();
    this.destination = position.clone().setY(0);
    this.yaw = yaw;
  }

  get airborne(): boolean {
    return this.state === Activity.Takeoff || this.state === Activity.Fly || this.state === Activity.Land;
  }

  private enter(state: Activity): void {
    this.state = state;
    this.age = 0;
    this.turnSpeed = 0;
  }

  move(point: Vector3): void {
    if (![point.x, point.y, point.z].every(Number.isFinite)) throw new Error("FAIRY_TARGET_INVALID: Destination must be finite.");
    this.destination.set(Math.max(-390, Math.min(390, point.x)), 0, Math.max(-100, Math.min(160, point.z)));
    this.quietUntil = this.clock + 25;
    if (this.airborne) this.land();
    else if (this.state !== Activity.React) this.enter(Activity.Turn);
  }

  react(duration: number): boolean {
    if (this.reaction > 0) return false;
    this.reaction = duration;
    this.quietUntil = this.clock + 25;
    if (this.airborne) this.land();
    else this.enter(Activity.React);
    return true;
  }

  private land(): void {
    if (this.state === Activity.Land) return;
    this.landingHeight = this.position.y;
    this.enter(Activity.Land);
  }

  private rest(): void {
    this.enter(Activity.Rest);
    this.nextIdle = this.clock + 4 + (this.choice % 3);
  }

  /** Exact acceleration integral gives a quick eased pivot, independent of frame rate. */
  private turn(target: number, seconds: number): number {
    const difference = Math.atan2(Math.sin(target - this.yaw), Math.cos(target - this.yaw));
    this.turning = Math.abs(difference) > 0.01;
    const ramp = Math.min(seconds, (9 - this.turnSpeed) / 90);
    const travel = this.turnSpeed * ramp + 45 * ramp * ramp + 9 * (seconds - ramp);
    this.turnSpeed = Math.min(9, this.turnSpeed + seconds * 90);
    this.yaw += Math.sign(difference) * Math.min(Math.abs(difference), travel);
    return difference;
  }

  step(seconds: number, groundSpeed = this.speed): void {
    this.turning = false;
    this.clock += seconds;
    this.age += seconds;
    this.bank *= Math.exp(-seconds * 8);
    switch (this.state) {
      case Activity.Rest:
        // Let her eyes/head acknowledge the viewer before her feet follow.
        if (this.age > 1.2) this.turn(this.viewerYaw, seconds);
        if (this.destination.distanceTo(this.position) > 0.5) this.enter(Activity.Turn);
        else if (this.clock >= Math.max(this.quietUntil, this.nextIdle)) {
          this.choice += 1;
          if (this.choice % 4 === 2) {
            this.origin.copy(this.position);
            this.enter(Activity.Takeoff);
          } else if (this.choice % 4 === 0) {
            this.destination.set(Math.sin(this.choice * 2.4) * 240, 0, 35 + Math.cos(this.choice) * 65);
            this.enter(Activity.Turn);
          } else this.enter(Activity.Look);
        }
        break;
      case Activity.Look:
        this.turn(this.viewerYaw, seconds);
        if (this.age >= 2.8) this.rest();
        break;
      case Activity.Turn:
      case Activity.Walk: {
        const delta = this.destination.clone().sub(this.position);
        const distance = delta.length();
        if (distance <= 0.5) { this.position.copy(this.destination); this.rest(); break; }
        const difference = this.turn(Math.atan2(delta.x, delta.z), seconds);
        if (Math.abs(difference) < 0.3) {
          this.state = Activity.Walk;
          this.position.addScaledVector(delta, Math.min(distance, groundSpeed * seconds) / distance);
        }
        break;
      }
      case Activity.Takeoff:
        // First crouch on the floor, then push off into a small wing-assisted lift.
        this.position.y = 65 * smooth(Math.min(1, Math.max(0, (this.age - 0.45) / 0.65)));
        if (this.age >= 1.1) this.enter(Activity.Fly);
        break;
      case Activity.Fly: {
        const phase = Math.min(1, this.age / 4.5);
        const arc = Math.sin(phase * Math.PI);
        const direction = this.origin.x > 0 ? -1 : 1;
        this.position.set(this.origin.x + direction * 65 * arc, 65 + 35 * arc + 3 * Math.sin(this.age * 5), this.origin.z - 22 * arc);
        this.bank = direction * Math.sin(phase * Math.PI * 2) * -0.16;
        this.turn(Math.sin(phase * Math.PI * 2) * direction * 0.65, seconds);
        if (phase >= 1) { this.destination.copy(this.origin); this.land(); }
        break;
      }
      case Activity.Land:
        this.position.y = this.landingHeight * (1 - smooth(Math.min(1, this.age / 0.8)));
        if (this.age >= 1.25) {
          if (this.reaction > 0) this.enter(Activity.React);
          else this.rest();
        }
        break;
      case Activity.React:
        this.reaction = Math.max(0, this.reaction - seconds);
        if (this.reaction === 0) this.rest();
        break;
    }
  }
}
