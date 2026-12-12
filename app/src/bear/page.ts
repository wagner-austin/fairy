/**
 * The bear page's one boundary.
 *
 * It starts him, tells the page's origin what happens (`report.ts`), and puts
 * a failure where the person looking can read it. Every error on the page
 * ends here and nowhere else: a failed load of his art, and anything thrown
 * or rejected later while he is drawn.
 */
import { startBear } from "./entry.js";
import { wireFullscreenToggle } from "./fullscreen.js";
import { Happening, Reporter } from "./report.js";
import { loadBalloons } from "../balloons/scene.js";
import type { BalloonArt } from "../balloons/scene.js";

type BalloonOutcome =
  | { readonly ok: true; readonly art: BalloonArt | null }
  | { readonly ok: false; readonly error: unknown };

/**
 * Open the bear's page.
 *
 * @param doc - The page: beside what `startBear` needs, an element with the alert role for a failure's message.
 * @param win - The page's window: its errors, its leaving, its clock and its beacon.
 * @throws Error `FAIRY_BEAR_MARKUP` when the page has no poster image, no progress bar or no alert line.
 */
export function openBear(doc: Document, win: Window, birthday = false, assetVersion = ""): void {
  const poster = doc.querySelector("img");
  const meter = doc.querySelector("progress");
  const alert = doc.querySelector("[role=alert]");
  if (poster === null || meter === null || alert === null) throw new Error("FAIRY_BEAR_MARKUP: A poster image, a progress bar and an alert line are required.");
  wireFullscreenToggle(doc);
  const reporter = new Reporter(win, meter, win.crypto.randomUUID());
  const fail = (error: unknown): void => {
    const message = error instanceof Error ? error.message : String(error);
    alert.textContent = message;
    alert.removeAttribute("hidden");
    reporter.tell(Happening.Failed, message);
  };
  win.addEventListener("error", event => { fail(event.error instanceof Error ? event.error : event.message); });
  win.addEventListener("unhandledrejection", event => { fail(event.reason); });
  win.addEventListener("pagehide", () => { reporter.tell(Happening.Left); });
  reporter.tell(Happening.Opened);
  if (poster.complete && poster.naturalWidth > 0) reporter.tell(Happening.Poster);
  else poster.addEventListener("load", () => { reporter.tell(Happening.Poster); }, { once: true });
  const balloons: Promise<BalloonOutcome> = birthday
    ? loadBalloons("/balloons", assetVersion).then<BalloonOutcome, BalloonOutcome>(
      art => ({ ok: true, art }),
      (error: unknown) => ({ ok: false, error }),
    )
    : Promise.resolve({ ok: true, art: null });
  startBear(doc, Math.random, assetVersion).then(bear => {
    reporter.tell(Happening.Awake);
    win.addEventListener("pagehide", bear.dispose, { once: true });
    return Promise.all([
      bear.loaded,
      balloons.then(outcome => {
        if (!outcome.ok) throw outcome.error;
        if (outcome.art !== null) bear.addBalloons(outcome.art);
      }),
    ]);
  }).then(() => { reporter.tell(Happening.Whole); }).catch(fail);
}
