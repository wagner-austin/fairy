/**
 * The stage: the touchscreen's 1600 x 720 frame, and how it fits any screen.
 *
 * Everything in the fairy's home is laid out in stage pixels, once, at the
 * Waveshare 10.4HP-CAPQLED's own resolution (1600x720, 20:9).
 * A screen of any other size shows the same picture scaled uniformly to fit,
 * centred, with bars where its shape differs: the S23 Ultra's landscape
 * viewport, 824 x 384 CSS px, is narrower than 20:9, so it shows the stage
 * 824 wide with thin bars above and below.
 */

/** The touchscreen's width in pixels. */
export const STAGE_WIDTH = 1600;

/** The touchscreen's height in pixels. */
export const STAGE_HEIGHT = 720;

/** Where the stage sits on a screen, in that screen's units. */
export interface StageFit {
  /** The one factor both stage axes are multiplied by. */
  readonly scale: number;
  /** The gap left of the stage. */
  readonly offsetX: number;
  /** The gap above the stage. */
  readonly offsetY: number;
  /** The stage's width on the screen. */
  readonly width: number;
  /** The stage's height on the screen. */
  readonly height: number;
}

/** A viewport the stage cannot be fitted to. */
export class ViewportError extends Error {
  /** The error's code. */
  readonly code = "FAIRY_VIEWPORT_EMPTY";

  /**
   * @param width - The viewport's width.
   * @param height - The viewport's height.
   */
  constructor(
    readonly width: number,
    readonly height: number,
  ) {
    super(`FAIRY_VIEWPORT_EMPTY: a ${String(width)} x ${String(height)} viewport holds no stage`);
  }
}

/**
 * The largest uniform scaling of the stage that fits the viewport, centred.
 *
 * @param viewportWidth - The screen's width, in its own units.
 * @param viewportHeight - The screen's height, in its own units.
 * @returns The stage's scale, its offsets and its size on the screen.
 * @throws ViewportError When either side is not a positive number.
 */
export function fitStage(viewportWidth: number, viewportHeight: number, stageWidth = STAGE_WIDTH, stageHeight = STAGE_HEIGHT): StageFit {
  if (!(viewportWidth > 0 && viewportHeight > 0 && stageWidth > 0 && stageHeight > 0)) {
    throw new ViewportError(viewportWidth, viewportHeight);
  }
  const scale = Math.min(viewportWidth / stageWidth, viewportHeight / stageHeight);
  const width = stageWidth * scale;
  const height = stageHeight * scale;
  return {
    scale,
    offsetX: (viewportWidth - width) / 2,
    offsetY: (viewportHeight - height) / 2,
    width,
    height,
  };
}
