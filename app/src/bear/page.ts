/**
 * The bear page's one boundary.
 *
 * It starts him, optionally reports lifecycle happenings to an explicit origin
 * sink (`report.ts`), and puts any failure where the person looking can read
 * it. Every error on the page ends here and nowhere else: a failed load of his
 * art, and anything thrown or rejected later while he is drawn.
 */
import { startBear } from "./entry.js";
import { wireFullscreenToggle } from "./fullscreen.js";
import { Happening, Reporter } from "./report.js";
import { loadBalloons } from "../balloons/scene.js";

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
 * @param doc - The page: beside what `startBear` needs, an element with the alert role for a failure's message.
 * @param win - The page's window: its errors, its leaving, its clock and its beacon.
 * @param options - Explicit page-markup options (`birthday`, `assetVersion`, and optional `reportSink`).
 * @throws Error `FAIRY_BEAR_MARKUP` when the page has no poster image, no progress bar or no alert line.
 */
export function openBear(doc: Document, win: Window, options: OpenBearOptions = {}): void {
  const poster = doc.querySelector("img");
  const meter = doc.querySelector("progress");
  const alert = doc.querySelector("[role=alert]");
  if (poster === null || meter === null || alert === null) throw new Error("FAIRY_BEAR_MARKUP: A poster image, a progress bar and an alert line are required.");
  wireFullscreenToggle(doc);
  const birthday = options.birthday ?? false;
  const assetVersion = options.assetVersion ?? "";
  const reporter = options.reportSink === undefined ? null : new Reporter(win, meter, win.crypto.randomUUID(), options.reportSink);
  const tell = (happening: Happening, message = ""): void => { reporter?.tell(happening, message); };
  const fail = (error: unknown): void => {
    const message = error instanceof Error ? error.message : String(error);
    alert.textContent = message;
    alert.removeAttribute("hidden");
    tell(Happening.Failed, message);
  };
  win.addEventListener("error", event => { fail(event.error instanceof Error ? event.error : event.message); });
  win.addEventListener("unhandledrejection", event => { fail(event.reason); });
  if (reporter !== null) win.addEventListener("pagehide", () => { reporter.tell(Happening.Left); });
  tell(Happening.Opened);
  if (poster.complete && poster.naturalWidth > 0) tell(Happening.Poster);
  else poster.addEventListener("load", () => { tell(Happening.Poster); }, { once: true });
  startBear(doc, Math.random, assetVersion, { theme: options.theme, plateFolder: options.plateFolder }).then(bear => {
    tell(Happening.Awake);
    win.addEventListener("pagehide", bear.dispose, { once: true });
    const balloons = birthday
      ? loadBalloons("/balloons", assetVersion).then(art => { bear.addBalloons(art); })
      : Promise.resolve();
    return Promise.all([bear.loaded, balloons]);
  }).then(() => { tell(Happening.Whole); }).catch(fail);
}
