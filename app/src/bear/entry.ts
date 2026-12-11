/**
 * The bear's page: a rendered stuffed bear standing or sitting in a painted clearing.
 *
 * Tap him and he waves. Double-tap him or press Sit to make him sit down on the
 * ground (and again to stand). Tap anywhere else and he walks until he stands
 * under the tap. Left alone he sways, looks round curiously, and eventually
 * sits down to rest.
 *
 * The page's poster already shows him standing, and is fetched before
 * anything else. He wakes, and can be tapped, as soon as the scenery and his
 * idle have arrived; his other actions follow, and the page says how many of
 * his pictures are here until all are.
 */
import { Director, Posture } from "./director.js";
import { GROUND, backingScale, stagePoint, touchesBear } from "./layout.js";
import { Clip } from "./manifest.js";
import { Scene, loadArt } from "./scene.js";
import { ClearingBalloons } from "../balloons/clearing.js";
import type { BalloonArt } from "../balloons/scene.js";

/** The longest gap between two display frames that is played out in full, in milliseconds; a longer one is a pause. */
const LONGEST_FRAME = 250;

/** Two taps on the bear within this many milliseconds toggle sitting and standing. */
const DOUBLE_TAP_MS = 350;

/** Walk and curved walking-turn clips advance at 1.4x manifest fps (16.8 fps) with zero foot slide. */
const WALK_CADENCE = 1.4;

/** Calm resting idle clips play at 0.25x manifest fps (3 fps) for slow, peaceful breathing. */
const IDLE_CADENCE = 0.25;
const RELEASE_EVENTS: readonly ("pointerup" | "pointercancel" | "lostpointercapture")[] = ["pointerup", "pointercancel", "lostpointercapture"];

const WALK_CLIPS: ReadonlySet<Clip> = new Set([Clip.WalkRight, Clip.WalkLeft, Clip.TurnRight, Clip.TurnLeft, Clip.StopRight, Clip.StopLeft]);
const SLOW_CLIPS: ReadonlySet<Clip> = new Set([Clip.Idle, Clip.SitIdle]);

/**
 * Milliseconds one rendered picture of a clip stays on screen.
 *
 * Walk and curved walking-turn clips play at `WALK_CADENCE` times the
 * manifest's base frame rate so steps flow briskly while keeping each planted
 * foot locked to its measured advance. Standing and seated resting idles play
 * at `IDLE_CADENCE` for slow, peaceful breathing.
 *
 * @param fps - The manifest's base frame rate, in pictures per second.
 * @param clip - The clip currently on screen.
 * @returns Frame duration in milliseconds.
 */
export function frameStepMs(fps: number, clip: Clip): number {
  const base = 1000 / fps;
  if (WALK_CLIPS.has(clip)) return base / WALK_CADENCE;
  if (SLOW_CLIPS.has(clip)) return base / IDLE_CADENCE;
  return base;
}

/** The bear's page, running. */
export interface Bear {
  readonly addBalloons: (art: BalloonArt) => void;
  /** Stops the page and lets go of its listeners. */
  readonly dispose: () => void;
  /** Settles once every picture of him has arrived, and rejects with `FAIRY_BEAR_ART` naming the first picture that could not be loaded. */
  readonly loaded: Promise<void>;
}

/**
 * Wait until the page's poster is on the page.
 *
 * Nothing else of his art is asked for before it: on a slow connection the
 * twenty pictures he wakes on would share the line with it, and the one
 * picture that shows him at once would arrive seconds late.
 *
 * @param poster - The poster's image, which the page's own markup started loading.
 * @throws Error `FAIRY_BEAR_ART` naming the poster when it could not be loaded.
 */
async function posted(poster: HTMLImageElement): Promise<void> {
  if (!poster.complete) {
    await new Promise<void>(resolve => {
      poster.addEventListener("load", () => { resolve(); }, { once: true });
      poster.addEventListener("error", () => { resolve(); }, { once: true });
    });
  }
  if (poster.naturalWidth === 0) throw new Error(`FAIRY_BEAR_ART: ${new URL(poster.src).pathname} could not be loaded. Reload the page to fetch it again.`);
}

/**
 * Start the bear's page.
 *
 * @param doc - The page: it holds the poster's image, the canvas he is drawn on, an output for the hint, a progress bar for his arriving pictures, and an optional Sit/Stand button.
 * @returns The running page, once he is awake.
 * @throws Error `FAIRY_BEAR_MARKUP` when the page lacks one of the four required elements, and whatever loading the poster, the scenery and his idle throws.
 */
export async function startBear(doc: Document): Promise<Bear> {
  const poster = doc.querySelector("img");
  const canvas = doc.querySelector("canvas");
  const output = doc.querySelector("output");
  const meter = doc.querySelector("progress");
  if (poster === null || !(canvas instanceof HTMLCanvasElement) || output === null || meter === null) throw new Error("FAIRY_BEAR_MARKUP: A poster image, a canvas, an output and a progress bar are required.");
  const sitButton = doc.querySelector("button[data-action=sit]");
  await posted(poster);
  let awake = false;
  let count = "";
  const { art, rest } = await loadArt((got, all) => {
    count = `${String(got)} of ${String(all)}`;
    meter.max = all;
    meter.value = got;
    meter.hidden = got === all;
    if (!awake) output.textContent = `Waking the bear: ${count} pictures`;
  });
  awake = true;
  const director = new Director(art.manifest, GROUND, clip => art.frames.has(clip));
  const scene = new Scene(canvas, art, director);
  const fit = (): void => { scene.resize(backingScale(canvas.getBoundingClientRect().height, window.devicePixelRatio)); };
  const syncButton = (): void => {
    if (sitButton instanceof HTMLButtonElement) {
      const sitting = director.posture === Posture.Sitting;
      sitButton.hidden = false;
      sitButton.textContent = sitting ? "Stand" : "Sit";
      sitButton.setAttribute("aria-pressed", String(sitting));
    }
  };
  const show = (seconds: number): void => {
    scene.draw(seconds);
    canvas.dataset.clip = director.shot.clip;
    canvas.dataset.picture = String(director.shot.picture);
    canvas.dataset.facing = director.facing;
    canvas.dataset.posture = director.posture;
    canvas.dataset.x = String(Math.round(director.x));
    syncButton();
  };
  fit();
  show(0);
  output.textContent = "Tap the bear to say hello. Tap the ground and he walks there.";
  output.className = "ready"; // the page's style lets a ready hint fade out by itself
  let tapped = false;
  let lastBearTap = -DOUBLE_TAP_MS - 1;
  const markTapped = (): void => {
    tapped = true;
    output.className = "";
    output.hidden = true;
  };
  const tap = (event: PointerEvent): void => {
    const point = stagePoint(event.clientX, event.clientY, canvas.getBoundingClientRect());
    if (scene.balloons?.touch(event.pointerId, point, true)) {
      canvas.setPointerCapture(event.pointerId);
      markTapped();
      return;
    }
    if (touchesBear(point, director.x)) {
      if (event.timeStamp - lastBearTap <= DOUBLE_TAP_MS) {
        lastBearTap = -DOUBLE_TAP_MS - 1;
        director.toggleSit();
      } else {
        lastBearTap = event.timeStamp;
        director.greet();
      }
    } else {
      lastBearTap = -DOUBLE_TAP_MS - 1;
      director.walkTo(point.x);
    }
    markTapped();
  };
  const toggleSit = (): void => {
    director.toggleSit();
    markTapped();
  };
  canvas.addEventListener("pointerdown", tap);
  const move = (event: PointerEvent): void => {
    scene.balloons?.touch(event.pointerId, stagePoint(event.clientX, event.clientY, canvas.getBoundingClientRect()), false);
  };
  const release = (event: PointerEvent): void => { scene.balloons?.release(event.pointerId); };
  const pause = (): void => { scene.balloons?.releaseAll(); previous = null; };
  canvas.addEventListener("pointermove", move);
  for (const name of RELEASE_EVENTS) canvas.addEventListener(name, release);
  window.addEventListener("blur", pause);
  doc.addEventListener("visibilitychange", pause);
  if (sitButton instanceof HTMLButtonElement) sitButton.addEventListener("click", toggleSit);
  window.addEventListener("resize", fit);
  let previous: number | null = null;
  let elapsed = 0;
  let owed = 0;
  let request = 0;
  const animate = (now: number): void => {
    const delta = previous === null ? 0 : Math.min(now - previous, LONGEST_FRAME);
    previous = now;
    scene.balloons?.world.advance(delta / 1000);
    elapsed += delta;
    owed += delta;
    for (let step = frameStepMs(art.manifest.fps, director.shot.clip); owed >= step; owed -= step, step = frameStepMs(art.manifest.fps, director.shot.clip)) {
      director.step();
      // A tap he cannot answer yet is answered in words, until its pictures are here.
      if (tapped) {
        output.textContent = `His pictures for that are still arriving: ${count}.`;
        output.hidden = !director.waits;
      }
    }
    show(elapsed / 1000);
    request = requestAnimationFrame(animate);
  };
  request = requestAnimationFrame(animate);
  return {
    addBalloons: (art): void => {
      scene.balloons = new ClearingBalloons(art);
      canvas.dataset.balloons = "ready";
      show(elapsed / 1000);
    },
    dispose: (): void => {
      cancelAnimationFrame(request);
      canvas.removeEventListener("pointerdown", tap);
      canvas.removeEventListener("pointermove", move);
      for (const name of RELEASE_EVENTS) canvas.removeEventListener(name, release);
      window.removeEventListener("blur", pause);
      doc.removeEventListener("visibilitychange", pause);
      scene.balloons?.releaseAll();
      if (sitButton instanceof HTMLButtonElement) sitButton.removeEventListener("click", toggleSit);
      window.removeEventListener("resize", fit);
    },
    loaded: rest,
  };
}
