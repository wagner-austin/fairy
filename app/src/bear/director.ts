/**
 * What the bear does next.
 *
 * He is stop-motion: a queue of rendered pictures, shown one per tick. The
 * director fills the queue one action at a time (a breath, a look round, a
 * wave, a turn, half a walk cycle) and decides the next action only when the
 * last picture of this one has been shown, so an action is never cut in the
 * middle. A breath or a look gives way to a tap at once; a wave, a turn and a
 * step finish first. He walks in half cycles so he always stops with his legs
 * together, and each walk picture carries the distance the studio measured
 * for it, so his planted foot stays where it is on the ground.
 *
 * His pictures arrive over the network a clip at a time, so an action is
 * planned only once every picture of it is here. A tap for one still on its
 * way is kept: he breathes until it arrives, and then does it at once.
 */
import { Clip, walkAdvance } from "./manifest.js";
import type { Manifest } from "./manifest.js";

/** Which way he stands. */
export enum Facing { Front = "front", Right = "right", Left = "left" }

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
const FIRST_LOOK = 7;
/** The shortest and the longest wait between later looks, in seconds. */
const LOOK_GAP = { least: 9, most: 15 } as const;

const TURN: Readonly<Record<Facing.Right | Facing.Left, Clip>> = { right: Clip.TurnRight, left: Clip.TurnLeft };
const WALK: Readonly<Record<Facing.Right | Facing.Left, Clip>> = { right: Clip.WalkRight, left: Clip.WalkLeft };

export class Director {
  private at: number;
  private stands = Facing.Front;
  private showing: Shot = { clip: Clip.Idle, picture: 0, travel: 0 };
  private queue: Shot[] = [];
  /** Whether the queued pictures give way to a tap at once. */
  private yielding = true;
  /** The walk picture last shown; only ever a legs-together one between actions. */
  private stride = 0;
  private target: number | null = null;
  private greeting = false;
  private ticks = 0;
  private lookAt: number;
  /** The clips a kept tap is waiting for; none when nothing he was asked is held up. */
  private wanting: readonly Clip[] = [];
  /** Closer to his target than this, another half cycle would carry him past it. */
  private readonly reach: number;

  /**
   * @param manifest - How his pictures are played.
   * @param ground - Where he stands and how far he may walk.
   * @param has - Whether every picture of a clip has arrived; his breathing must have.
   * @param random - A source of numbers in [0, 1), for when he next looks round.
   */
  constructor(private readonly manifest: Manifest, private readonly ground: Ground, private readonly has: (clip: Clip) => boolean, private readonly random: () => number = Math.random) {
    this.at = ground.start;
    this.lookAt = FIRST_LOOK * manifest.fps;
    let half = 0;
    for (let picture = 0; picture < manifest.frames.walkR / 2; picture += 1) half += walkAdvance(manifest, picture) * ground.bearHeight;
    this.reach = half / 2;
  }

  /** Where he stands along the ground, in stage pixels. */
  get x(): number { return this.at; }

  /** Which way he stands. */
  get facing(): Facing { return this.stands; }

  /** The picture of him to draw now. */
  get shot(): Shot { return this.showing; }

  /** Whether a tap is kept for pictures that have not arrived yet. */
  get waits(): boolean { return this.wanting.length > 0; }

  /** He was tapped: he turns to the viewer if he must, and waves. */
  greet(): void {
    this.greeting = true;
    this.target = null;
    this.giveWay();
  }

  /**
   * The ground was tapped: he walks until he stands under the tap.
   *
   * @param x - The tap along the ground, in stage pixels; held inside the strip he walks.
   * @throws Error `FAIRY_BEAR_TARGET` when x is not a finite number.
   */
  walkTo(x: number): void {
    if (!Number.isFinite(x)) throw new Error("FAIRY_BEAR_TARGET: A place to walk to must be a finite number.");
    this.target = Math.min(this.ground.right, Math.max(this.ground.left, x));
    this.giveWay();
  }

  /**
   * Show the next picture: one stop-motion tick.
   *
   * @throws Error `FAIRY_BEAR_PLAN` when the manifest gives his next action no pictures.
   * @throws Error `FAIRY_BEAR_RANDOM` when the random source leaves [0, 1).
   */
  step(): void {
    // The pictures a kept tap waited for are here: the breath he filled the wait with gives way.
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

  /** Decide his next action. Called only when every planned picture has been shown. */
  private plan(): void {
    if (this.target !== null && Math.abs(this.target - this.at) < this.reach) this.target = null;
    const wanted = this.target === null ? Facing.Front : this.target > this.at ? Facing.Right : Facing.Left;
    this.yielding = false;
    this.wanting = [];
    if (this.stands !== Facing.Front && (this.greeting || wanted !== this.stands)) {
      // Back round to the viewer: the turn played backwards, then his standing pose. He turned with these pictures, so they are here.
      this.queue = [...this.pictures(TURN[this.stands], true), { clip: Clip.Idle, picture: 0, travel: 0 }];
      this.stands = Facing.Front;
      this.stride = 0;
      return;
    }
    const needs = this.greeting ? [Clip.Wave] : wanted === Facing.Front ? [] : [TURN[wanted], WALK[wanted]];
    if (!needs.every(this.has)) {
      this.wanting = needs;
      this.breathe();
    } else if (this.greeting) {
      this.greeting = false;
      this.queue = this.pictures(Clip.Wave);
    } else if (wanted !== Facing.Front) {
      const steps = this.manifest.frames.walkR;
      const sign = wanted === Facing.Right ? 1 : -1;
      this.queue = this.stands === Facing.Front ? this.pictures(TURN[wanted]) : [];
      this.stands = wanted;
      for (let step = 1; step <= steps / 2; step += 1) {
        this.queue.push({ clip: WALK[wanted], picture: (this.stride + step) % steps, travel: sign * walkAdvance(this.manifest, (this.stride + step - 1) % steps) * this.ground.bearHeight });
      }
      this.stride = (this.stride + steps / 2) % steps;
    } else {
      this.breathe();
    }
  }

  /** One breath where he stands, or a look round when one is due and its pictures are here. Either gives way to a tap. */
  private breathe(): void {
    this.yielding = true;
    const looks = this.ticks >= this.lookAt && this.has(Clip.Look);
    this.queue = this.pictures(looks ? Clip.Look : Clip.Idle);
    if (looks) {
      const random = this.random();
      if (!(random >= 0 && random < 1)) throw new Error("FAIRY_BEAR_RANDOM: The random source must return a number in [0, 1).");
      this.lookAt = this.ticks + Math.round((LOOK_GAP.least + (LOOK_GAP.most - LOOK_GAP.least) * random) * this.manifest.fps);
    }
  }
}
