/**
 * The bear's page: a rendered stuffed bear standing or sitting in a painted clearing.
 *
 * A poke chooses a posture-aware reaction; ground taps guide his walk.
 * Left alone he sways, looks round curiously, and eventually sits to rest.
 *
 * The page's poster already shows him standing, and is fetched before
 * anything else. He wakes, and can be tapped, as soon as the scenery and his
 * idle have arrived; his other actions follow with a small loading bar.
 */
import { Director } from "./director.js";
import { BEAR_ATTACH_RADIUS, BEAR_HEIGHT, GROUND, GROUND_Y, backingScale, bearAttachPoint, carryPawPoint, pawStagePoint, stagePoint, touchesBear } from "./layout.js";
import { Clip } from "./manifest.js";
import { Scene, loadArt } from "./scene.js";
import type { Arriving, LoadArtOptions } from "./scene.js";
import { ClearingBalloons } from "../balloons/clearing.js";
import type { BalloonArt } from "../balloons/scene.js";

/** The longest gap between two display frames that is played out in full, in milliseconds; a longer one is a pause. */
const LONGEST_FRAME = 250;

/** Walk and curved walking-turn clips advance at 1.4x manifest fps (16.8 fps) with zero foot slide. */
const WALK_CADENCE = 1.4;

/** Calm resting idle clips play at 0.25x manifest fps (3 fps) for slow, peaceful breathing. */
const IDLE_CADENCE = 0.25;
const RELEASE_EVENTS: readonly ("pointerup" | "pointercancel" | "lostpointercapture")[] = ["pointerup", "pointercancel", "lostpointercapture"];

const WALK_CLIPS: ReadonlySet<Clip> = new Set([
  Clip.WalkRight, Clip.WalkLeft, Clip.TurnRight, Clip.TurnLeft, Clip.StopRight, Clip.StopLeft,
  Clip.CarryWalkRight, Clip.CarryWalkLeft, Clip.CarryTurnRight, Clip.CarryTurnLeft, Clip.CarryStopRight, Clip.CarryStopLeft,
]);
const BARE_WALK_CLIPS: ReadonlySet<Clip> = new Set([
  Clip.TurnRight, Clip.TurnLeft, Clip.WalkRight, Clip.WalkLeft, Clip.StopRight, Clip.StopLeft,
]);
const SLOW_CLIPS: ReadonlySet<Clip> = new Set([Clip.Idle, Clip.SitIdle, Clip.CarryIdle]);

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
 * @param doc - The page's poster, canvas and loading progress bar.
 * @returns The running page, once he is awake.
 * @throws Error `FAIRY_BEAR_MARKUP` when a required element is missing, and whatever loading the poster, the scenery and his idle throws.
 */
export async function startBear(
  doc: Document,
  random: () => number = Math.random,
  assetVersion = "",
  options: LoadArtOptions = {},
): Promise<Bear> {
  const poster = doc.querySelector("img");
  const canvas = doc.querySelector("canvas");
  const meter = doc.querySelector("progress");
  if (poster === null || !(canvas instanceof HTMLCanvasElement) || meter === null) throw new Error("FAIRY_BEAR_MARKUP: A poster image, a canvas and a progress bar are required.");
  const abort = new AbortController();
  const arrivingPromise = loadArt((got, all) => {
    meter.max = all;
    meter.value = got;
    meter.hidden = got === all;
  }, "/bear", assetVersion, undefined, undefined, { ...options, signal: abort.signal });
  arrivingPromise.catch(() => undefined);
  let arriving: Arriving;
  try {
    [arriving] = await Promise.all([arrivingPromise, posted(poster)]);
  } catch (error) {
    abort.abort();
    throw error;
  }
  const { art, rest } = arriving;
  const director = new Director(art.manifest, GROUND, clip => art.frames.has(clip), random, { cadence: "lively" });
  const scene = new Scene(canvas, art, director);
  const fit = (): void => { scene.resize(backingScale(canvas.getBoundingClientRect().height, window.devicePixelRatio)); };
  const show = (seconds: number): void => {
    scene.draw(seconds);
    canvas.dataset.theme = art.theme.id;
    canvas.dataset.cadence = director.cadence;
    canvas.dataset.clip = director.shot.clip;
    canvas.dataset.picture = String(director.shot.picture);
    canvas.dataset.facing = director.facing;
    canvas.dataset.posture = director.posture;
    canvas.dataset.carrying = String(director.carrying);
    canvas.dataset.x = String(Math.round(director.x));
    canvas.dataset.poke = String(scene.pokePressure);
    if (scene.balloons !== null) Object.assign(canvas.dataset, scene.balloons.world.status());
  };
  const syncCarry = (): void => {
    const world = scene.balloons?.world;
    if (world === undefined) return;
    if (director.carrying) {
      const paw = carryPawPoint(director.x, art.manifest, director.shot);
      if (world.heartState === "acquiring") world.attachHeart(paw);
      else world.updateCarriedPaw(paw);
      return;
    }
    const paw = pawStagePoint(director.x, art.manifest, director.shot);
    if (paw !== null && world.heartState === "acquiring") {
      world.guideAcquiringPaw(paw);
      return;
    }
    if (BARE_WALK_CLIPS.has(director.shot.clip) && world.canAcquire(director.x, GROUND_Y - BEAR_HEIGHT * 0.52) && director.grabBalloon()) {
      world.beginAcquire();
    }
  };
  fit();
  show(0);
  let plushPointer: number | null = null;
  const tap = (event: PointerEvent): void => {
    const point = stagePoint(event.clientX, event.clientY, canvas.getBoundingClientRect());
    const onBear = touchesBear(point, director.x);
    const balloonHit = scene.balloons?.touch(event.pointerId, point, true, !onBear) ?? "none";
    if (balloonHit !== "none") {
      if (balloonHit === "grabbed-string" || balloonHit === "grabbed-heart") director.releaseBalloon();
      canvas.setPointerCapture(event.pointerId);
      return;
    }
    if (onBear) {
      director.poke();
      plushPointer = event.pointerId;
      scene.poke(point, elapsed / 1000);
      canvas.setPointerCapture(event.pointerId);
    } else {
      director.walkTo(point.x);
    }
  };
  canvas.addEventListener("pointerdown", tap);
  const move = (event: PointerEvent): void => {
    scene.balloons?.touch(event.pointerId, stagePoint(event.clientX, event.clientY, canvas.getBoundingClientRect()), false);
  };
  const releasePlush = (): void => { scene.release(elapsed / 1000); plushPointer = null; };
  const release = (event: PointerEvent): void => {
    if (scene.balloons !== null) {
      const outcome = event.type === "pointerup"
        ? scene.balloons.release(
          event.pointerId,
          {
            center: bearAttachPoint(director.x, director.posture),
            radius: BEAR_ATTACH_RADIUS,
            canAttach: director.canCarry,
            paw: carryPawPoint(director.x, art.manifest, director.shot),
          },
          stagePoint(event.clientX, event.clientY, canvas.getBoundingClientRect()),
          true,
        )
        : scene.balloons.release(event.pointerId);
      if (outcome === "attached") {
        director.attachBalloon();
        syncCarry();
      }
    }
    if (event.pointerId === plushPointer) releasePlush();
  };
  const pause = (): void => { scene.balloons?.releaseAll(); releasePlush(); previous = null; };
  canvas.addEventListener("pointermove", move);
  for (const name of RELEASE_EVENTS) canvas.addEventListener(name, release);
  window.addEventListener("blur", pause);
  doc.addEventListener("visibilitychange", pause);
  window.addEventListener("resize", fit);
  let previous: number | null = null;
  let elapsed = 0;
  let owed = 0;
  let request = 0;
  const animate = (now: number): void => {
    const delta = previous === null ? 0 : Math.min(now - previous, LONGEST_FRAME);
    previous = now;
    syncCarry();
    scene.balloons?.world.advance(delta / 1000);
    elapsed += delta;
    owed += delta;
    for (let step = frameStepMs(art.manifest.fps, director.shot.clip); owed >= step; owed -= step, step = frameStepMs(art.manifest.fps, director.shot.clip)) {
      director.step(step / 1000);
      syncCarry();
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
      window.removeEventListener("resize", fit);
    },
    loaded: rest,
  };
}
