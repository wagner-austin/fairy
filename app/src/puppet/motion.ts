/**
 * The cut-out puppet's motion: where every joint is, as a pure function of
 * time and the last tap.
 *
 * Nothing here keeps state or reads a clock. The renderer asks for a pose
 * each frame with the time it is and the time she was last tapped, so the
 * same inputs always give the same pose and a whole minute of her motion
 * can be checked in a test without waiting for it.
 *
 * The motion follows the operator's taste from the reels: slow, faint and
 * calm. Her wings flutter softly at 3 Hz, she rises and sinks 10 px over a
 * 2.5 s breath, and she blinks for 0.15 s every 4 s. A tap makes her wave:
 * for 1.2 s her arm rises and falls once, her head tilts, she hops up and her
 * wings beat wider, and then she is exactly back in her idle motion.
 */

/** Every joint's position, in stage pixels and radians. */
export interface Pose {
  /** How far she is lifted above her resting height; negative is up. */
  readonly hoverY: number;
  /** Each wing's swing about its root. */
  readonly wingAngle: number;
  /** How closed her eyes are, from 0 (open) to 1 (shut). */
  readonly blink: number;
  /** How far her waving arm is raised, from 0 (down) to 1 (up). */
  readonly armRaise: number;
  /** Her head's tilt about her neck. */
  readonly headTilt: number;
}

/** What she has been asked to react to. */
export interface PuppetInput {
  /** When she was last tapped, in seconds on the motion's clock; null if never. */
  readonly lastTapAt: number | null;
}

/** Wing beats a second. */
export const WING_HZ = 3;

/** A wing's swing at rest, in radians. */
export const WING_SWING = 0.25;

/** How much wider her wings beat at the height of a wave. */
export const WAVE_WING_BOOST = 0.8;

/** Seconds for one rise and fall of her hover. */
export const HOVER_PERIOD = 2.5;

/** How far she rises and sinks, in stage pixels. */
export const HOVER_RISE = 10;

/** Seconds between the starts of two blinks. */
export const BLINK_PERIOD = 4;

/** Seconds her eyes take to close and open again. */
export const BLINK_LENGTH = 0.15;

/** Seconds a wave lasts. */
export const WAVE_LENGTH = 1.2;

/** How far a wave lifts her, in stage pixels. */
export const WAVE_HOP = 20;

/** Her head's tilt at the height of a wave, in radians. */
export const WAVE_HEAD_TILT = 0.2;

/** Never tapped. */
export const UNTOUCHED: PuppetInput = { lastTapAt: null };

/**
 * How far into a wave she is, from 0 at its start to 1 at its end.
 *
 * @param time - The motion clock, in seconds.
 * @param input - When she was last tapped.
 * @returns The wave's progress, or null when no wave is running: never
 *   tapped, tapped in what is still the future, or tapped a whole wave ago.
 */
export function waveProgress(time: number, input: PuppetInput): number | null {
  if (input.lastTapAt === null) {
    return null;
  }
  const since = time - input.lastTapAt;
  if (since < 0 || since >= WAVE_LENGTH) {
    return null;
  }
  return since / WAVE_LENGTH;
}

/**
 * Her pose at one moment.
 *
 * @param time - The motion clock, in seconds.
 * @param input - When she was last tapped.
 * @returns Every joint's position.
 */
export function pose(time: number, input: PuppetInput): Pose {
  const wave = waveProgress(time, input);
  const swell = wave === null ? 0 : Math.sin(Math.PI * wave);
  const blinkPhase = time - BLINK_PERIOD * Math.floor(time / BLINK_PERIOD);
  return {
    hoverY: HOVER_RISE * Math.sin((2 * Math.PI * time) / HOVER_PERIOD) - WAVE_HOP * swell,
    wingAngle: WING_SWING * (1 + WAVE_WING_BOOST * swell) * Math.sin(2 * Math.PI * WING_HZ * time),
    blink: blinkPhase < BLINK_LENGTH ? Math.sin((Math.PI * blinkPhase) / BLINK_LENGTH) : 0,
    armRaise: swell,
    headTilt: WAVE_HEAD_TILT * swell,
  };
}
