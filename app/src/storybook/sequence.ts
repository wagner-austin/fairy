/** Painted poses, with timed bridges and non-restarting touch interruptions. */
export enum Moment { Away = "away", Turn = "turn", Face = "face", Blink = "blink", Glance = "glance", Smile = "smile", Hello = "hello", Return = "return" }

interface Pose { readonly frame: number; readonly ms: number }
interface Clip { readonly poses: readonly Pose[] }
const clips: Readonly<Record<Moment, Clip>> = {
  away: { poses: [{ frame: 0, ms: 3600 }] },
  turn: { poses: [0, 1, 2, 3, 4, 5, 6].map(frame => ({ frame, ms: 120 })) },
  face: { poses: [{ frame: 6, ms: 2600 }] },
  blink: { poses: [{ frame: 8, ms: 70 }, { frame: 7, ms: 110 }, { frame: 8, ms: 70 }, { frame: 6, ms: 1100 }] },
  glance: { poses: [{ frame: 9, ms: 650 }, { frame: 6, ms: 650 }, { frame: 11, ms: 650 }, { frame: 6, ms: 1100 }] },
  smile: { poses: [{ frame: 10, ms: 400 }, { frame: 6, ms: 1100 }] },
  hello: { poses: [{ frame: 6, ms: 160 }, { frame: 9, ms: 460 }, { frame: 10, ms: 240 }, { frame: 9, ms: 420 }, { frame: 6, ms: 900 }] },
  return: { poses: [6, 5, 4, 3, 2, 1, 0].map(frame => ({ frame, ms: 120 })) },
};
const variations = [{ moment: Moment.Blink, weight: 65 }, { moment: Moment.Glance, weight: 20 }, { moment: Moment.Smile, weight: 15 }];

export class Sequence {
  moment = Moment.Away;
  private index = 0;
  private elapsed = 0;
  private pending = false;
  private previous = Moment.Away;
  constructor(private readonly random: () => number = Math.random) {}

  get pose(): Pose {
    const pose = clips[this.moment].poses[this.index];
    if (pose === undefined) throw new Error("FAIRY_STUDY_POSE: Clip cursor is outside its painted poses.");
    return pose;
  }

  private enter(moment: Moment): void {
    this.moment = moment;
    this.index = 0;
    this.elapsed = 0;
  }

  tap(): void {
    if (this.moment === Moment.Hello || this.pending) return;
    if ([Moment.Away, Moment.Turn, Moment.Return].includes(this.moment)) {
      this.pending = true;
      if (this.moment === Moment.Away) this.enter(Moment.Turn);
    } else this.enter(Moment.Hello);
  }

  private next(): Moment {
    if (this.moment === Moment.Away) return Moment.Turn;
    if (this.moment === Moment.Return) return this.pending ? Moment.Turn : Moment.Away;
    if (this.moment === Moment.Turn) {
      if (this.pending) { this.pending = false; return Moment.Hello; }
      return Moment.Face;
    }
    if (this.moment === Moment.Hello) return Moment.Face;
    if (this.moment !== Moment.Face) return Moment.Return;
    const available = variations.filter(v => v.moment !== this.previous);
    let pick = this.random() * available.reduce((sum, v) => sum + v.weight, 0);
    for (const variation of available) {
      pick -= variation.weight;
      if (pick < 0) { this.previous = variation.moment; return variation.moment; }
    }
    throw new Error("FAIRY_STUDY_RANDOM: Variation source must return a number in [0, 1).");
  }

  step(ms: number): void {
    if (!Number.isFinite(ms) || ms < 0 || ms > 60000) throw new Error("FAIRY_STUDY_TIME: Step must be between zero and 60000 milliseconds.");
    let remaining = ms;
    while (remaining >= this.pose.ms - this.elapsed) {
      remaining -= this.pose.ms - this.elapsed;
      this.elapsed = 0;
      this.index += 1;
      if (this.index === clips[this.moment].poses.length) this.enter(this.next());
    }
    this.elapsed += remaining;
  }
}
