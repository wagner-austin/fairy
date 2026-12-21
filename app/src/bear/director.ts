/**
 * What the bear does next.
 *
 * He is stop-motion: a queue of rendered pictures, shown one per tick. The
 * director fills the queue one action at a time (a standing idle, a two-way
 * look round, a wave, a crisp 1-frame turn, half a walk cycle, sitting down
 * or standing back up, or a seated idle) and decides the next action only when
 * the last picture of this one has been shown, so an action is never cut in
 * the middle. An idle or a look gives way to a tap at once; a wave, a turn, a
 * step and a sit transition finish first. He walks in half cycles so he always
 * stops with his legs together, and each walk picture carries the distance the
 * studio measured for it, so his planted foot stays where it is on the ground.
 *
 * Left alone he alternates looks and greetings, rests seated with small fidgets,
 * and occasionally gets up for a short outing. A tap can ask him to sit or stand
 * directly; tapping the ground or greeting him while seated stands him back up
 * first.
 */
import { CARRY_CLIPS, Clip, walkAdvance } from "./manifest.js";
import type { Manifest } from "./manifest.js";

/** Which way he stands. */
export enum Facing { Front = "front", Right = "right", Left = "left" }

/** Whether he is standing or sitting on the ground. */
export enum Posture { Standing = "standing", Sitting = "sitting" }

/** One picture of him, and how far he moves as it is shown. */
export interface Shot {
  readonly clip: Clip;
  /** The picture's place in its clip. */
  readonly picture: number;
  /** Stage pixels he moves along the ground as it is shown; positive is screen right. */
  readonly travel: number;
}

/** The strip of ground he stands and walks on, in stage pixels. */
export interface Ground {
  /** Where he starts. */
  readonly start: number;
  /** The farthest left he walks. */
  readonly left: number;
  /** The farthest right he walks. */
  readonly right: number;
  /** His height. */
  readonly bearHeight: number;
}

/** Named activity cadence for autonomous behavior and focus-change reactions. */
export type DirectorCadence = "calm" | "lively";

/** Optional declared tuning for the bear Director; defaults preserve fairy's calm cadence. */
export interface DirectorOptions { readonly cadence?: DirectorCadence; }

const CADENCE_PRESETS = {
  calm: {
    mode: "calm", firstLook: 4, lookGap: [5, 9], firstSit: 16, sitGap: [18, 28], sitFidgetGap: [12, 24],
    firstExplore: 38, exploreGap: [38, 55], afterActionExplore: 30, afterPostureExplore: 24, afterGoalExplore: 38, reactOnFocus: false,
  },
  lively: {
    mode: "lively", firstLook: 0.5, lookGap: [0.25, 1], firstSit: 9, sitGap: [8, 12], sitFidgetGap: [0, 3],
    firstExplore: 12, exploreGap: [11, 16], afterActionExplore: 10, afterPostureExplore: 9, afterGoalExplore: 11, reactOnFocus: true,
  },
} as const;
type CadenceSpec = (typeof CADENCE_PRESETS)[DirectorCadence];

const TURN: Readonly<Record<Facing.Right | Facing.Left, Clip>> = { right: Clip.TurnRight, left: Clip.TurnLeft };
const STOP: Readonly<Record<Facing.Right | Facing.Left, Clip>> = { right: Clip.StopRight, left: Clip.StopLeft };
const WALK: Readonly<Record<Facing.Right | Facing.Left, Clip>> = { right: Clip.WalkRight, left: Clip.WalkLeft };
const CARRY_TURN: Readonly<Record<Facing.Right | Facing.Left, Clip>> = { right: Clip.CarryTurnRight, left: Clip.CarryTurnLeft };
const CARRY_STOP: Readonly<Record<Facing.Right | Facing.Left, Clip>> = { right: Clip.CarryStopRight, left: Clip.CarryStopLeft };
const CARRY_WALK: Readonly<Record<Facing.Right | Facing.Left, Clip>> = { right: Clip.CarryWalkRight, left: Clip.CarryWalkLeft };
const GRAB: Readonly<Record<Facing.Right | Facing.Left, Clip>> = { right: Clip.GrabRight, left: Clip.GrabLeft };
const BARE_TO_CARRY: ReadonlyMap<Clip, Clip> = new Map([
  [Clip.TurnRight, Clip.CarryTurnRight], [Clip.TurnLeft, Clip.CarryTurnLeft],
  [Clip.WalkRight, Clip.CarryWalkRight], [Clip.WalkLeft, Clip.CarryWalkLeft],
  [Clip.StopRight, Clip.CarryStopRight], [Clip.StopLeft, Clip.CarryStopLeft],
]);
const SIT_CLIPS: readonly Clip[] = [Clip.SitDown, Clip.StandUp, Clip.SitIdle];
const SIT_FIDGETS: readonly Clip[] = [Clip.SitLookLeft, Clip.SitLookRight, Clip.SitFeet, Clip.SitPat, Clip.SitWave];

export class Director {
  private at: number;
  private stands = Facing.Front;
  private seated = Posture.Standing;
  private showing: Shot = { clip: Clip.Idle, picture: 0, travel: 0 };
  private queue: Shot[] = [];
  /** Whether the queued pictures give way to a tap at once. */
  private yielding = true;
  /** The walk picture last shown; only ever a legs-together one between actions. */
  private stride = 0;
  private target: number | null = null;
  private greeting = false;
  private reaction: Clip | null = null;
  private wantsSit = false;
  private holding = false;
  private grabActive = false;
  private releaseQueued = false;
  private stopFrom = 0;
  private ticks = 0;
  private seconds = 0;
  private exploreAt: number;
  private lastStandingAction = Clip.Idle;
  private lookAt: number;
  private sitAt: number;
  private sitFidgetAt = 0;
  private lastSitFidget: Clip | null = null;
  private readonly timing: CadenceSpec;
  /** The clips a kept tap is waiting for; none when nothing he was asked is held up. */
  private wanting: readonly Clip[] = [];
  /** Closer to his target than this, another half cycle would carry him past it. */
  private readonly reach: number;
  /** Horizontal distance covered during a curved start-turn clip, in stage pixels. */
  private readonly turnDist: number;
  /** Horizontal distance covered during a curved stop-turn clip, in stage pixels. */
  private readonly stopDist: number;

  /**
   * @param manifest - How his pictures are played.
   * @param ground - Where he stands and how far he may walk.
   * @param has - Whether every picture of a clip has arrived; his idle must have.
   * @param random - A source of numbers in [0, 1), for when he next looks round or sits.
   * @param options - Declared activity cadence; omitted defaults to `"calm"`.
   */
  constructor(private readonly manifest: Manifest, private readonly ground: Ground, private readonly has: (clip: Clip) => boolean, private readonly random: () => number = Math.random, options: DirectorOptions = {}) {
    this.timing = CADENCE_PRESETS[options.cadence ?? "calm"];
    this.at = ground.start;
    this.lookAt = this.timing.firstLook;
    this.sitAt = this.timing.firstSit;
    this.exploreAt = this.timing.firstExplore;
    let half = 0;
    for (let picture = 0; picture < manifest.frames.walkR / 2; picture += 1) half += walkAdvance(manifest, picture) * ground.bearHeight;
    this.reach = half / 2;
    this.turnDist = manifest.turnAdvance.reduce((sum, step) => sum + step, 0) * ground.bearHeight;
    this.stopDist = manifest.stopAdvance.reduce((sum, step) => sum + step, 0) * ground.bearHeight;
  }

  /** The declared activity cadence this Director runs under. */
  get cadence(): DirectorCadence { return this.timing.mode; }

  /** Where he stands or sits along the ground, in stage pixels. */
  get x(): number { return this.at; }

  /** Which way he faces. */
  get facing(): Facing { return this.stands; }

  /** Whether he is standing or sitting on the ground. */
  get posture(): Posture { return this.seated; }

  /** The picture of him to draw now. */
  get shot(): Shot { return this.showing; }

  /** Whether a tap is kept for pictures that have not arrived yet. */
  get waits(): boolean { return this.wanting.length > 0; }

  /** Whether every grab and carry clip has arrived so he may catch a balloon string. */
  get canCarry(): boolean { return CARRY_CLIPS.every(this.has); }

  /** Whether he is currently holding the balloon string in his right paw. */
  get carrying(): boolean { return this.holding; }

  /** Whether he is currently reaching for the balloon string. */
  get grabbing(): boolean { return this.grabActive; }

  private grabFacing(): Facing.Right | Facing.Left | null {
    if (this.stands !== Facing.Front) return this.stands;
    if (this.showing.clip === Clip.StopRight) return Facing.Right;
    if (this.showing.clip === Clip.StopLeft) return Facing.Left;
    return null;
  }

  /** Pause a walking, turning, or stopping bear to reach for a dangling balloon string, resuming his route or remaining stop after grip. */
  grabBalloon(): boolean {
    const side = this.grabFacing();
    if (this.seated !== Posture.Standing || this.holding || this.grabActive || side === null || !this.canCarry) return false;
    this.stopFrom = this.stands === Facing.Front ? this.showing.picture + 1 : 0;
    this.stands = side;
    this.exploreAt = this.seconds + this.timing.afterActionExplore;
    this.reaction = null;
    this.greeting = false;
    this.wantsSit = false;
    this.releaseQueued = false;
    this.grabActive = true;
    this.yielding = false;
    this.stride = 0;
    this.queue = this.pictures(GRAB[side]);
    return true;
  }

  /** Attach a user-dragged balloon string to the bear across standing, walking, stopping, or seated postures. */
  attachBalloon(): boolean {
    if (!this.canCarry) return false;
    if (this.holding) return true;
    this.holding = true;
    this.grabActive = false;
    this.releaseQueued = false;
    this.greeting = false;
    this.reaction = null;
    this.exploreAt = this.seconds + this.timing.afterActionExplore;
    if (this.seated === Posture.Sitting) {
      this.wantsSit = false;
      this.target = null;
      this.giveWay();
      return true;
    }
    if (this.stands !== Facing.Front || BARE_TO_CARRY.has(this.showing.clip) || this.showing.clip === Clip.StandUp) {
      const carryShot = (shot: Shot): Shot => ({ ...shot, clip: BARE_TO_CARRY.get(shot.clip) ?? shot.clip });
      this.showing = carryShot(this.showing);
      this.queue = this.queue.map(carryShot);
      return true;
    }
    this.yielding = true;
    this.showing = { clip: Clip.CarryIdle, picture: 0, travel: 0 };
    this.queue = this.pictures(Clip.CarryIdle).slice(1);
    return true;
  }

  /** Let go of a carried or acquiring balloon; plays a release gesture when facing front. */
  releaseBalloon(): void {
    if (!this.holding && !this.grabActive) return;
    const wasHolding = this.holding;
    this.holding = false;
    this.grabActive = false;
    if (wasHolding && this.stands === Facing.Front) {
      this.releaseQueued = true;
      this.giveWay();
    }
  }

  /** He was tapped: he waves right where he sits if seated and able, or stands and turns to wave. */
  greet(): void {
    this.exploreAt = this.seconds + this.timing.afterActionExplore;
    this.holding = false;
    this.grabActive = false;
    this.releaseQueued = false;
    this.reaction = null;
    this.greeting = true;
    this.target = null;
    if (this.seated !== Posture.Sitting) this.wantsSit = false;
    this.giveWay();
  }

  /**
   * The ground was tapped: he stands if seated and walks until he stands under the tap.
   *
   * @param x - The tap along the ground, in stage pixels; held inside the strip he walks.
   * @throws Error `FAIRY_BEAR_TARGET` when x is not a finite number.
   */
  walkTo(x: number): void {
    if (!Number.isFinite(x)) throw new Error("FAIRY_BEAR_TARGET: A place to walk to must be a finite number.");
    this.exploreAt = this.seconds + this.timing.afterActionExplore;
    this.reaction = null;
    this.greeting = false;
    this.target = Math.min(this.ground.right, Math.max(this.ground.left, x));
    this.wantsSit = false;
    this.giveWay();
  }

  /** Ask him to sit down on the ground where he is. */
  sit(): void {
    this.exploreAt = this.seconds + this.timing.afterPostureExplore;
    this.holding = false;
    this.grabActive = false;
    this.releaseQueued = false;
    this.reaction = null;
    this.wantsSit = true;
    this.target = null;
    this.greeting = false;
    if (this.seated !== Posture.Sitting) this.giveWay();
  }

  /** Ask him to stand back up where he is. */
  stand(): void {
    this.exploreAt = this.seconds + this.timing.afterPostureExplore;
    this.reaction = null;
    this.wantsSit = false;
    this.greeting = false;
    if (this.seated === Posture.Sitting || this.waits) {
      this.wanting = [];
      this.giveWay();
    }
  }

  /** Sit down if standing, or stand back up if sitting or about to sit. */
  toggleSit(): void {
    if (this.seated === Posture.Sitting || this.wantsSit) this.stand();
    else this.sit();
  }

  /** React to an app-focus move when enabled by cadence, keeping non-yielding actions whole. */
  notifyFocusChange(direction?: Facing.Left | Facing.Right): void {
    if (!this.timing.reactOnFocus || this.holding || this.grabActive) return;
    this.exploreAt = this.seconds + this.timing.afterPostureExplore;
    this.greeting = false;
    this.target = null;
    this.wantsSit = this.seated === Posture.Sitting;
    if (this.wantsSit) {
      const side = direction ?? (this.nextRandom() < 0.5 ? Facing.Left : Facing.Right);
      const lookClip = side === Facing.Left ? Clip.SitLookLeft : Clip.SitLookRight;
      this.reaction = this.showing.clip === lookClip ? Clip.SitWave : lookClip;
    } else this.reaction = this.lastStandingAction === Clip.Look ? Clip.Wave : Clip.Look;
    this.giveWay();
  }

  /** Interrupt any active walk or autonomous action at the nearest no-slide boundary and notice the user. */
  poke(): void {
    this.exploreAt = this.seconds + this.timing.afterPostureExplore;
    this.greeting = false;
    this.target = null;
    this.releaseQueued = false;
    this.wanting = [];
    this.trimQueuedWalk();
    if (this.holding || this.grabActive) {
      this.reaction = null;
      this.wantsSit = false;
      this.giveWay();
      return;
    }
    const seated = this.seated === Posture.Sitting;
    this.wantsSit = seated;
    if (seated) {
      const look = this.nextRandom() < 0.5 ? Clip.SitLookLeft : Clip.SitLookRight;
      this.reaction = this.lastSitFidget === Clip.SitWave ? look : Clip.SitWave;
    } else {
      this.reaction = this.lastStandingAction === Clip.Wave ? Clip.Look : Clip.Wave;
    }
    this.giveWay();
  }

  /**
   * Show the next picture after the previous picture's actual playback duration.
   * Omitting seconds advances one nominal studio frame; the page supplies its
   * per-clip duration so slow breathing never stretches behavior deadlines.
   *
   * @throws Error `FAIRY_BEAR_PLAN` when the manifest gives his next action no pictures.
   * @throws Error `FAIRY_BEAR_RANDOM` when the random source leaves [0, 1).
   */
  step(seconds = 1 / this.manifest.fps): void {
    // The pictures a kept tap waited for are here: the idle he filled the wait with gives way.
    if (this.waits && this.wanting.every(this.has)) this.queue = [];
    if (this.queue.length === 0) this.plan();
    const next = this.queue.shift();
    if (next === undefined) throw new Error("FAIRY_BEAR_PLAN: The manifest gives his next action no pictures.");
    this.showing = next;
    if (this.grabActive) {
      if (next.picture === this.manifest.gripEvents.grabContactFrame) this.holding = true;
      if (this.queue.length === 0) this.grabActive = false;
    }
    this.at += next.travel;
    this.ticks += 1;
    this.seconds += seconds;
  }

  private giveWay(): void {
    if (this.yielding) this.queue = [];
  }

  /** Drop any unstarted walk half-step queued behind an in-progress turn so taps stop at the nearest no-slide boundary. */
  private trimQueuedWalk(): void {
    const nextClip = this.queue.findIndex(shot => shot.clip !== this.showing.clip);
    if (nextClip === -1) return;
    this.queue.length = nextClip;
    this.stride = 0;
  }

  private pictures(clip: Clip): Shot[] {
    const count = this.manifest.frames[clip];
    return Array.from({ length: count }, (_, picture) => ({ clip, picture, travel: 0 }));
  }

  private turnShots(clip: Clip, advances: readonly number[], sign: number): Shot[] {
    return advances.map((step, picture) => ({ clip, picture, travel: sign * step * this.ground.bearHeight }));
  }

  private nextRandom(): number {
    const random = this.random();
    if (!(random >= 0 && random < 1)) throw new Error("FAIRY_BEAR_RANDOM: The random source must return a number in [0, 1).");
    return random;
  }

  private sample([least, most]: readonly [number, number]): number {
    return least + (most - least) * this.nextRandom();
  }

  private sampleTicks([least, most]: readonly [number, number]): number {
    return Math.round(least + (most - least) * this.nextRandom());
  }

  /** Decide his next action. Called only when every planned picture has been shown. */
  private plan(): void {
    this.yielding = false;
    this.explore();
    this.wanting = [];
    if (this.seated === Posture.Sitting) {
      if (this.greeting && this.has(Clip.SitWave)) {
        this.greeting = false;
        this.queue = this.pictures(Clip.SitWave);
        this.lastSitFidget = Clip.SitWave;
        this.sitFidgetAt = this.ticks + this.manifest.frames.sitWave + this.sampleTicks(this.timing.sitFidgetGap);
        return;
      }
      if (this.wantsSit && !this.greeting) {
        if (this.reaction !== null) {
          this.answerPoke(this.reaction);
          return;
        }
        this.yielding = true;
        this.sitRest();
        return;
      }
      this.wantsSit = false;
      this.queue = this.pictures(Clip.StandUp);
      this.seated = Posture.Standing;
      this.sitAt = this.seconds + this.sample(this.timing.sitGap);
      return;
    }
    const sameWay = this.target !== null && ((this.stands === Facing.Right && this.target > this.at) || (this.stands === Facing.Left && this.target < this.at));
    const margin = sameWay ? this.stopDist + this.reach : this.reach;
    const goal = this.target !== null && Math.abs(this.target - this.at) >= margin ? this.target : null;
    this.target = goal;
    const wanted = goal === null ? Facing.Front : goal > this.at ? Facing.Right : Facing.Left;
    if (this.stands !== Facing.Front && (this.greeting || this.wantsSit || wanted !== this.stands)) {
      const sign = this.stands === Facing.Right ? 1 : -1;
      const start = this.stopFrom;
      this.stopFrom = 0;
      const stopClip = this.holding ? CARRY_STOP[this.stands] : STOP[this.stands];
      const shots = this.turnShots(stopClip, this.manifest.stopAdvance, sign).slice(start);
      this.stands = Facing.Front;
      this.stride = 0;
      if (shots.length > 0) {
        this.queue = shots;
        return;
      }
    }
    const turnMap = this.holding ? CARRY_TURN : TURN;
    const walkMap = this.holding ? CARRY_WALK : WALK;
    const stopMap = this.holding ? CARRY_STOP : STOP;
    const needs = this.greeting ? [Clip.Wave] : wanted !== Facing.Front ? [turnMap[wanted], walkMap[wanted], stopMap[wanted]] : this.wantsSit ? SIT_CLIPS : [];
    if (!needs.every(this.has)) {
      this.wanting = needs;
      this.breathe();
    } else if (this.releaseQueued) {
      this.releaseQueued = false;
      this.queue = this.pictures(Clip.CarryRelease);
    } else if (this.reaction !== null) {
      this.answerPoke(this.reaction);
    } else if (this.greeting) {
      this.greeting = false;
      this.lastStandingAction = Clip.Wave;
      this.queue = this.pictures(Clip.Wave);
      this.lookAt = Math.max(this.lookAt, this.seconds + this.timing.firstLook);
      this.sitAt = Math.max(this.sitAt, this.seconds + this.timing.firstSit);
    } else if (goal !== null) {
      this.stopFrom = 0;
      this.exploreAt = Math.max(this.exploreAt, this.seconds + this.timing.afterGoalExplore);
      const direction = goal > this.at ? Facing.Right : Facing.Left;
      const steps = this.manifest.frames.walkR;
      const sign = direction === Facing.Right ? 1 : -1;
      const turning = this.stands === Facing.Front;
      this.queue = turning ? this.turnShots(turnMap[direction], this.manifest.turnAdvance, sign) : [];
      this.stands = direction;
      const afterTurn = this.at + (turning ? sign * this.turnDist : 0);
      if (!turning || Math.abs(goal - afterTurn) >= this.stopDist + this.reach) {
        for (let step = 1; step <= steps / 2; step += 1) {
          this.queue.push({ clip: walkMap[direction], picture: (this.stride + step) % steps, travel: sign * walkAdvance(this.manifest, (this.stride + step - 1) % steps) * this.ground.bearHeight });
        }
        this.stride = (this.stride + steps / 2) % steps;
      }
      this.lookAt = Math.max(this.lookAt, this.seconds + this.timing.firstLook);
      this.sitAt = Math.max(this.sitAt, this.seconds + this.timing.firstSit);
    } else if (this.wantsSit || (!this.holding && this.seconds + 1e-9 >= this.sitAt && SIT_CLIPS.every(this.has))) {
      this.wantsSit = true;
      this.seated = Posture.Sitting;
      this.lastSitFidget = null;
      this.sitFidgetAt = this.ticks + this.manifest.frames.sitDown + this.timing.sitFidgetGap[0];
      this.queue = this.pictures(Clip.SitDown);
    } else {
      this.breathe();
    }
  }

  /** Keep a requested head/toe response until its pictures arrive. */
  private answerPoke(clip: Clip): void {
    if (!this.has(clip)) {
      this.wanting = [clip];
      this.yielding = true;
      this.queue = this.pictures(this.seated === Posture.Sitting ? Clip.SitIdle : Clip.Idle);
      return;
    }
    this.queue = this.pictures(clip);
    this.reaction = null;
    if (clip === Clip.Look || clip === Clip.Wave) this.lastStandingAction = clip;
    if (this.seated === Posture.Sitting) this.lastSitFidget = clip;
    else this.sitAt = Math.max(this.sitAt, this.seconds + this.timing.firstSit);
    this.lookAt = this.seconds + this.timing.firstLook;
    this.sitFidgetAt = this.ticks + this.manifest.frames[clip] + this.timing.sitFidgetGap[0];
  }

  /** Rest calmly in sitIdle, and after a randomized quiet pause play one independent seated fidget without back-to-back repeats. */
  private sitRest(): void {
    const ready = SIT_FIDGETS.filter(this.has);
    const pool = ready.length > 1 ? ready.filter(clip => clip !== this.lastSitFidget) : ready;
    const picked = this.ticks >= this.sitFidgetAt ? pool[Math.floor(this.nextRandom() * pool.length)] : undefined;
    if (picked !== undefined) {
      this.lastSitFidget = picked;
      this.queue = this.pictures(picked);
      this.sitFidgetAt = this.ticks + this.manifest.frames[picked] + this.sampleTicks(this.timing.sitFidgetGap);
      return;
    }
    this.queue = this.pictures(Clip.SitIdle);
  }

  /** One standing idle where he stands, or a two-way look round when one is due and its pictures are here. Either gives way to a tap. */
  private breathe(): void {
    this.yielding = true;
    if (this.holding) {
      this.queue = this.pictures(Clip.CarryIdle);
      return;
    }
    const looks = this.seconds + 1e-9 >= this.lookAt && this.has(Clip.Look);
    const clip = looks ? !this.waits && this.lastStandingAction === Clip.Look && this.has(Clip.Wave) ? Clip.Wave : Clip.Look : Clip.Idle;
    this.yielding = clip !== Clip.Wave;
    this.queue = this.pictures(clip);
    if (looks) {
      this.lastStandingAction = clip;
      this.lookAt = this.seconds + this.manifest.frames[clip] / this.manifest.fps + this.sample(this.timing.lookGap);
    }
  }

  /** A short outing after a long rest; explicit touches and unfinished actions win. */
  private explore(): void {
    if (this.seconds < this.exploreAt || this.waits) return;
    const direction = this.at < (this.ground.left + this.ground.right) / 2 ? Facing.Right : Facing.Left;
    if (![TURN[direction], WALK[direction], STOP[direction], Clip.StandUp].every(this.has)) return;
    const sign = direction === Facing.Right ? 1 : -1;
    this.walkTo(this.at + sign * this.ground.bearHeight * (0.5 + this.nextRandom() * 0.6));
    this.exploreAt = this.seconds + this.sample(this.timing.exploreGap);
  }
}
