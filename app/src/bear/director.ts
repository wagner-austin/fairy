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
 * Left alone while standing he looks round every few seconds and eventually
 * sits down on the clearing floor. A tap can also ask him to sit or stand
 * directly; tapping the ground or greeting him while seated stands him back up
 * first.
 */
import { Clip, walkAdvance } from "./manifest.js";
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

/** Seconds he stands before his first look round. */
const FIRST_LOOK = 4;
/** The shortest and the longest wait between later looks, in seconds. */
const LOOK_GAP = { least: 5, most: 9 } as const;
/** Seconds of idle standing before he sits down on the ground by himself. */
const FIRST_SIT = 16;
/** The shortest and the longest wait before sitting down again after standing up, in seconds. */
const SIT_GAP = { least: 18, most: 28 } as const;

const TURN: Readonly<Record<Facing.Right | Facing.Left, Clip>> = { right: Clip.TurnRight, left: Clip.TurnLeft };
const WALK: Readonly<Record<Facing.Right | Facing.Left, Clip>> = { right: Clip.WalkRight, left: Clip.WalkLeft };
const SIT_CLIPS: readonly Clip[] = [Clip.SitDown, Clip.StandUp, Clip.SitIdle];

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
  private wantsSit = false;
  private ticks = 0;
  private lookAt: number;
  private sitAt: number;
  /** The clips a kept tap is waiting for; none when nothing he was asked is held up. */
  private wanting: readonly Clip[] = [];
  /** Closer to his target than this, another half cycle would carry him past it. */
  private readonly reach: number;

  /**
   * @param manifest - How his pictures are played.
   * @param ground - Where he stands and how far he may walk.
   * @param has - Whether every picture of a clip has arrived; his idle must have.
   * @param random - A source of numbers in [0, 1), for when he next looks round or sits.
   */
  constructor(private readonly manifest: Manifest, private readonly ground: Ground, private readonly has: (clip: Clip) => boolean, private readonly random: () => number = Math.random) {
    this.at = ground.start;
    this.lookAt = FIRST_LOOK * manifest.fps;
    this.sitAt = FIRST_SIT * manifest.fps;
    let half = 0;
    for (let picture = 0; picture < manifest.frames.walkR / 2; picture += 1) half += walkAdvance(manifest, picture) * ground.bearHeight;
    this.reach = half / 2;
  }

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

  /** He was tapped: he stands and turns to the viewer if he must, and waves. */
  greet(): void {
    this.greeting = true;
    this.target = null;
    this.wantsSit = false;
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
    this.target = Math.min(this.ground.right, Math.max(this.ground.left, x));
    this.wantsSit = false;
    this.giveWay();
  }

  /** Ask him to sit down on the ground where he is. */
  sit(): void {
    this.wantsSit = true;
    this.target = null;
    this.greeting = false;
    if (this.seated !== Posture.Sitting) this.giveWay();
  }

  /** Ask him to stand back up where he is. */
  stand(): void {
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

  /**
   * Show the next picture: one stop-motion tick.
   *
   * @throws Error `FAIRY_BEAR_PLAN` when the manifest gives his next action no pictures.
   * @throws Error `FAIRY_BEAR_RANDOM` when the random source leaves [0, 1).
   */
  step(): void {
    // The pictures a kept tap waited for are here: the idle he filled the wait with gives way.
    if (this.waits && this.wanting.every(this.has)) this.queue = [];
    if (this.queue.length === 0) this.plan();
    const next = this.queue.shift();
    if (next === undefined) throw new Error("FAIRY_BEAR_PLAN: The manifest gives his next action no pictures.");
    this.showing = next;
    this.at += next.travel;
    this.ticks += 1;
  }

  private giveWay(): void {
    if (this.yielding) this.queue = [];
  }

  private pictures(clip: Clip, backwards = false): Shot[] {
    const count = this.manifest.frames[clip];
    return Array.from({ length: count }, (_, index) => ({ clip, picture: backwards ? count - 1 - index : index, travel: 0 }));
  }

  private sample(least: number, most: number): number {
    const random = this.random();
    if (!(random >= 0 && random < 1)) throw new Error("FAIRY_BEAR_RANDOM: The random source must return a number in [0, 1).");
    return Math.round((least + (most - least) * random) * this.manifest.fps);
  }

  /** Decide his next action. Called only when every planned picture has been shown. */
  private plan(): void {
    this.yielding = false;
    this.wanting = [];
    if (this.seated === Posture.Sitting) {
      if (this.wantsSit) {
        this.yielding = true;
        this.queue = this.pictures(Clip.SitIdle);
      } else {
        this.queue = this.pictures(Clip.StandUp);
        this.seated = Posture.Standing;
        this.sitAt = this.ticks + this.sample(SIT_GAP.least, SIT_GAP.most);
      }
      return;
    }
    if (this.target !== null && Math.abs(this.target - this.at) < this.reach) this.target = null;
    const wanted = this.target === null ? Facing.Front : this.target > this.at ? Facing.Right : Facing.Left;
    if (this.stands !== Facing.Front && (this.greeting || this.wantsSit || wanted !== this.stands)) {
      // Back round to the viewer in one turn beat, with no extra standing pause before the next action.
      this.queue = this.pictures(TURN[this.stands], true);
      this.stands = Facing.Front;
      this.stride = 0;
      return;
    }
    const needs = this.greeting ? [Clip.Wave] : wanted !== Facing.Front ? [TURN[wanted], WALK[wanted]] : this.wantsSit ? SIT_CLIPS : [];
    if (!needs.every(this.has)) {
      this.wanting = needs;
      this.breathe();
    } else if (this.greeting) {
      this.greeting = false;
      this.queue = this.pictures(Clip.Wave);
      this.lookAt = Math.max(this.lookAt, this.ticks + FIRST_LOOK * this.manifest.fps);
      this.sitAt = Math.max(this.sitAt, this.ticks + FIRST_SIT * this.manifest.fps);
    } else if (wanted !== Facing.Front) {
      const steps = this.manifest.frames.walkR;
      const sign = wanted === Facing.Right ? 1 : -1;
      this.queue = this.stands === Facing.Front ? this.pictures(TURN[wanted]) : [];
      this.stands = wanted;
      for (let step = 1; step <= steps / 2; step += 1) {
        this.queue.push({ clip: WALK[wanted], picture: (this.stride + step) % steps, travel: sign * walkAdvance(this.manifest, (this.stride + step - 1) % steps) * this.ground.bearHeight });
      }
      this.stride = (this.stride + steps / 2) % steps;
      this.lookAt = Math.max(this.lookAt, this.ticks + FIRST_LOOK * this.manifest.fps);
      this.sitAt = Math.max(this.sitAt, this.ticks + FIRST_SIT * this.manifest.fps);
    } else if (this.wantsSit || (this.ticks >= this.sitAt && SIT_CLIPS.every(this.has))) {
      this.wantsSit = true;
      this.seated = Posture.Sitting;
      this.queue = this.pictures(Clip.SitDown);
    } else {
      this.breathe();
    }
  }

  /** One standing idle where he stands, or a two-way look round when one is due and its pictures are here. Either gives way to a tap. */
  private breathe(): void {
    this.yielding = true;
    const looks = this.ticks >= this.lookAt && this.has(Clip.Look);
    this.queue = this.pictures(looks ? Clip.Look : Clip.Idle);
    if (looks) this.lookAt = this.ticks + this.sample(LOOK_GAP.least, LOOK_GAP.most);
  }
}
