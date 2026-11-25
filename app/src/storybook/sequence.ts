/** Painted poses, with timed bridges and non-restarting touch interruptions. */
export enum Moment { Away = "away", Watch = "watch", Doze = "doze", Wake = "wake", Turn = "turn", Face = "face", Blink = "blink", Glance = "glance", Hello = "hello", Return = "return" }

interface Pose { readonly frame: number; readonly ms: number }
interface Clip { readonly poses: readonly Pose[] }
export interface HeadTransition { readonly from: number; readonly to: number; readonly weight: number }
const clips: Readonly<Record<Moment, Clip>> = {
  away: { poses: [{ frame: 0, ms: 3600 }] },
  watch: { poses: [{ frame: 0, ms: 120 }, { frame: 1, ms: 160 }, { frame: 2, ms: 1700 }, { frame: 1, ms: 160 }, { frame: 0, ms: 120 }] },
  doze: { poses: [{ frame: 6, ms: 120 }, { frame: 8, ms: 100 }, { frame: 7, ms: 1800 }, { frame: 8, ms: 100 }, { frame: 6, ms: 180 }] },
  wake: { poses: [{ frame: 7, ms: 60 }, { frame: 8, ms: 90 }, { frame: 6, ms: 90 }] },
  turn: { poses: [0, 1, 2, 3, 4, 5, 6].map(frame => ({ frame, ms: 120 })) },
  face: { poses: [{ frame: 6, ms: 650 }] },
  blink: { poses: [{ frame: 8, ms: 70 }, { frame: 7, ms: 110 }, { frame: 8, ms: 70 }, { frame: 6, ms: 110 }] },
  glance: { poses: [{ frame: 9, ms: 220 }, { frame: 6, ms: 100 }, { frame: 11, ms: 220 }, { frame: 6, ms: 100 }] },
  hello: { poses: [{ frame: 6, ms: 260 }, { frame: 8, ms: 70 }, { frame: 7, ms: 100 }, { frame: 8, ms: 70 }, { frame: 6, ms: 300 }] },
  return: { poses: [6, 5, 4, 3, 2, 1, 0].map(frame => ({ frame, ms: 120 })) },
};
const activities = [{ moment: Moment.Watch, weight: 55 }, { moment: Moment.Turn, weight: 30 }, { moment: Moment.Doze, weight: 15 }];
const expressions = [{ moment: Moment.Blink, weight: 65 }, { moment: Moment.Glance, weight: 35 }];

function choose(choices: readonly { readonly moment: Moment; readonly weight: number }[], previous: Moment, random: number): Moment {
  const available = choices.filter(v => v.moment !== previous);
  let pick = random * available.reduce((sum, v) => sum + v.weight, 0);
  if (random >= 0) {
    for (const variation of available) {
      pick -= variation.weight;
      if (pick < 0) return variation.moment;
    }
  }
  throw new Error("FAIRY_STUDY_RANDOM: Variation source must return a number in [0, 1).");
}

export class Sequence {
  moment = Moment.Away;
  private index = 0;
  private elapsed = 0;
  private pending = false;
  private previousActivity = Moment.Away;
  private previousExpression = Moment.Away;
  private resting = false;
  constructor(private readonly random: () => number = Math.random) {}

  get pose(): Pose {
    const pose = clips[this.moment].poses[this.index];
    if (pose === undefined) throw new Error("FAIRY_STUDY_POSE: Clip cursor is outside its painted poses.");
    return pose;
  }

  get headTransition(): HeadTransition | null {
    if (this.moment !== Moment.Turn && this.moment !== Moment.Return) return null;
    const next = clips[this.moment].poses[this.index + 1];
    if (next === undefined || next.frame < 3 || this.pose.frame < 3) return null;
    const progress = this.elapsed / this.pose.ms;
    return { from: this.pose.frame, to: next.frame, weight: progress * progress * (3 - 2 * progress) };
  }

  private enter(moment: Moment): void {
    this.moment = moment;
    this.index = 0;
    this.elapsed = 0;
  }

  tap(): void {
    if (this.moment === Moment.Hello || this.pending) return;
    if (this.moment === Moment.Watch) {
      const frame = this.pose.frame;
      this.pending = true; this.enter(Moment.Turn); this.index = frame;
      return;
    }
    if (this.moment === Moment.Doze) {
      const frame = this.pose.frame;
      this.pending = true; this.enter(Moment.Wake); this.index = frame === 7 ? 0 : frame === 8 ? 1 : 2;
      return;
    }
    if ([Moment.Away, Moment.Turn, Moment.Return].includes(this.moment)) {
      this.pending = true;
      if (this.moment === Moment.Away) this.enter(Moment.Turn);
    } else this.enter(Moment.Hello);
  }

  private next(): Moment {
    if (this.moment === Moment.Away) {
      const activity = choose(activities, this.previousActivity, this.random());
      this.previousActivity = activity; this.resting = activity === Moment.Doze;
      return this.resting ? Moment.Turn : activity;
    }
    if (this.moment === Moment.Watch) return Moment.Away;
    if (this.moment === Moment.Return) return this.pending ? Moment.Turn : Moment.Away;
    if (this.moment === Moment.Wake) { this.pending = false; return Moment.Hello; }
    if (this.moment === Moment.Turn) {
      if (this.pending) { this.pending = false; return Moment.Hello; }
      return this.resting ? Moment.Doze : Moment.Face;
    }
    if (this.moment === Moment.Hello) return Moment.Return;
    if (this.moment !== Moment.Face) return Moment.Return;
    this.previousExpression = choose(expressions, this.previousExpression, this.random());
    return this.previousExpression;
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
