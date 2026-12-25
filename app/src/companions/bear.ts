/**
 * Bear companion descriptor, cadence rules, and mount adapter.
 *
 * Adapts the bear's `Director`, `Scene`, plush poke, and balloon-carry
 * semantics to the shared `CompanionRuntime` contract while `engine.ts` owns
 * the sole `requestAnimationFrame` loop and page event listeners.
 */
import { ClearingBalloons } from "../balloons/clearing.js";
import type { BalloonArt } from "../balloons/scene.js";
import { Director } from "../bear/director.js";
import {
  BEAR_ATTACH_RADIUS,
  BEAR_HEIGHT,
  GROUND,
  GROUND_Y,
  bearAttachPoint,
  carryPawPoint,
  pawStagePoint,
  stagePoint,
  touchesBear,
} from "../bear/layout.js";
import { Clip } from "../bear/manifest.js";
import { Scene, loadArt } from "../bear/scene.js";
import { DEFAULT_THEME_ID } from "../bear/themes.js";
import { STAGE_HEIGHT } from "../stage.js";
import { CompanionRegistry, parseCompanionDescriptor } from "./registry.js";
import type { CompanionDescriptor, CompanionEntry, CompanionMountContext, CompanionRuntime } from "./registry.js";

/** Registry id of the stuffed bear companion. */
export const BEAR_COMPANION_ID = "bear";

/** Walk and curved walking-turn clips advance at 1.4x manifest fps (16.8 fps) with zero foot slide. */
const WALK_CADENCE = 1.4;

/** Calm resting idle clips play at 0.25x manifest fps (3 fps) for slow, peaceful breathing. */
const IDLE_CADENCE = 0.25;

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

/** Validated descriptor for the bear companion. */
export const BEAR_DESCRIPTOR: CompanionDescriptor = parseCompanionDescriptor({
  id: BEAR_COMPANION_ID,
  assetRoot: "/bear",
  defaultTheme: DEFAULT_THEME_ID,
  stageHeight: STAGE_HEIGHT,
  balloons: { enabled: true, assetRoot: "/balloons" },
});

/** Mount the bear companion onto a canvas controlled by `engine.ts`. */
export async function mountBear(context: CompanionMountContext): Promise<CompanionRuntime> {
  const { canvas, descriptor } = context;
  const { art, rest } = await loadArt(
    context.progress,
    descriptor.assetRoot,
    context.assetVersion,
    undefined,
    undefined,
    {
      theme: context.theme ?? descriptor.defaultTheme,
      plateFolder: context.plateFolder,
      themes: context.themes,
      signal: context.signal,
    },
  );
  const director = new Director(art.manifest, GROUND, clip => art.frames.has(clip), context.random, { cadence: "lively" });
  const scene = new Scene(canvas, art, director);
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
  let plushPointer: number | null = null;
  let owed = 0;
  const releasePlush = (elapsedSeconds: number): void => {
    scene.release(elapsedSeconds);
    plushPointer = null;
  };
  return {
    loaded: rest,
    resize: (scale: number): void => { scene.resize(scale); },
    stepAndDraw: (deltaMs: number, elapsedSeconds: number): void => {
      syncCarry();
      scene.balloons?.world.advance(deltaMs / 1000);
      owed += deltaMs;
      for (
        let step = frameStepMs(art.manifest.fps, director.shot.clip);
        owed >= step;
        owed -= step, step = frameStepMs(art.manifest.fps, director.shot.clip)
      ) {
        director.step(step / 1000);
        syncCarry();
      }
      show(elapsedSeconds);
    },
    onPointerDown: (event: PointerEvent, elapsedSeconds: number): void => {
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
        scene.poke(point, elapsedSeconds);
        canvas.setPointerCapture(event.pointerId);
      } else {
        director.walkTo(point.x);
      }
    },
    onPointerMove: (event: PointerEvent): void => {
      scene.balloons?.touch(event.pointerId, stagePoint(event.clientX, event.clientY, canvas.getBoundingClientRect()), false);
    },
    onPointerRelease: (event: PointerEvent, elapsedSeconds: number): void => {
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
      if (event.pointerId === plushPointer) releasePlush(elapsedSeconds);
    },
    onPause: (elapsedSeconds: number): void => {
      scene.balloons?.releaseAll();
      releasePlush(elapsedSeconds);
    },
    addBalloons: (balloonArt: BalloonArt, elapsedSeconds: number): void => {
      scene.balloons = new ClearingBalloons(balloonArt);
      canvas.dataset.balloons = "ready";
      show(elapsedSeconds);
    },
    dispose: (): void => { scene.balloons?.releaseAll(); },
  };
}

/** Canonical bear entry registered in `DEFAULT_COMPANIONS`. */
export const BEAR_COMPANION: CompanionEntry = {
  descriptor: BEAR_DESCRIPTOR,
  mount: mountBear,
};

/** Default companion registry used by the bear production page. */
export const DEFAULT_COMPANIONS: CompanionRegistry = new CompanionRegistry([BEAR_COMPANION]);
