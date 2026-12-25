/**
 * The bear page's one boundary, routed through `openCompanion` and the
 * canonical companion registry (`../companions/`).
 *
 * Preserves the exact `openBear` signature and defaults consumed by
 * `static/index.html`, `static/bear.html`, and `src/hosted/stamp.ts`.
 */
import { BEAR_COMPANION_ID, DEFAULT_COMPANIONS } from "../companions/bear.js";
import { openCompanion } from "../companions/engine.js";

/** Explicit runtime options passed by the page markup owning this origin. */
export interface OpenBearOptions {
  /** Load the balloon banner once the bear is awake. */
  readonly birthday?: boolean;
  /** Content-hash query token appended to versioned runtime assets. */
  readonly assetVersion?: string;
  /** Origin path for client-log beacons; omit on sinkless origins so no Reporter is constructed. */
  readonly reportSink?: string;
  /** Registered clearing theme id (defaults to `"woodland"`). */
  readonly theme?: string;
  /** Optional override for the theme plate's URL folder (e.g. `"/bear"` on hosted mirror). */
  readonly plateFolder?: string;
}

/**
 * Open the bear's page.
 *
 * @param doc - The page: beside what `startCompanion` needs, an element with the alert role for a failure's message.
 * @param win - The page's window: its errors, its leaving, its clock and its beacon.
 * @param options - Explicit page-markup options (`birthday`, `assetVersion`, and optional `reportSink`).
 * @throws Error `FAIRY_BEAR_MARKUP` when the page has no poster image, no progress bar or no alert line.
 */
export function openBear(doc: Document, win: Window, options: OpenBearOptions = {}): void {
  openCompanion(doc, win, DEFAULT_COMPANIONS, BEAR_COMPANION_ID, options);
}
