/**
 * Single shared companion engine and page boundary.
 *
 * Owns the sole `requestAnimationFrame` loop, poster-parallel startup, canvas
 * sizing, pointer/visibility/blur/resize lifecycle, optional balloon loading,
 * lifecycle beacons, and visible `[role=alert]` error reporting for every
 * companion registered in a `CompanionRegistry`.
 */
import { loadBalloons } from "../balloons/scene.js";
import type { BalloonArt } from "../balloons/scene.js";
import { wireFullscreenToggle } from "../bear/fullscreen.js";
import { Happening, Reporter } from "../bear/report.js";
import type { ThemeRegistry } from "../bear/themes.js";
import { parseCompanionDescriptor } from "./registry.js";
import type { CompanionDescriptor, CompanionRegistry, CompanionRuntime } from "./registry.js";

/** Longest display-frame delta played out in full, in milliseconds; longer gaps are pauses. */
export const LONGEST_FRAME = 250;

const RELEASE_EVENTS: readonly ("pointerup" | "pointercancel" | "lostpointercapture")[] = [
  "pointerup",
  "pointercancel",
  "lostpointercapture",
];

/** Compute clamped backing-store scale (`[1, 2]`) for any companion stage height. */
export function stageBackingScale(shownHeight: number, pixelRatio: number, stageHeight: number): number {
  return Math.min(2, Math.max(1, (shownHeight * pixelRatio) / stageHeight));
}

/** A running companion managed by the shared engine. */
export interface RunningCompanion {
  readonly descriptor: CompanionDescriptor;
  readonly addBalloons: (art: BalloonArt) => void;
  /** Stop the animation loop, detach DOM listeners, and dispose the companion runtime. */
  readonly dispose: () => void;
  /** Settles once every deferred asset has arrived. */
  readonly loaded: Promise<void>;
}

/** Options accepted by `startCompanion`. */
export interface StartCompanionOptions {
  readonly random?: (() => number) | undefined;
  readonly assetVersion?: string | undefined;
  readonly theme?: string | undefined;
  readonly plateFolder?: string | undefined;
  readonly themes?: ThemeRegistry | undefined;
  /** Optional external descriptor validated strictly before mounting. */
  readonly descriptor?: unknown;
}

/** Options accepted by `openCompanion`. */
export interface OpenCompanionOptions {
  /** Load the balloon banner once the companion is awake. */
  readonly birthday?: boolean | undefined;
  /** Content-hash query token appended to versioned runtime assets. */
  readonly assetVersion?: string | undefined;
  /** Origin path for client-log beacons; omit on sinkless origins so no Reporter is constructed. */
  readonly reportSink?: string | undefined;
  /** Registered theme id override. */
  readonly theme?: string | undefined;
  /** Optional override for the theme plate's URL folder. */
  readonly plateFolder?: string | undefined;
  /** Optional theme registry override. */
  readonly themes?: ThemeRegistry | undefined;
  /** Optional external descriptor validated strictly before mounting. */
  readonly descriptor?: unknown;
}

async function posted(poster: HTMLImageElement): Promise<void> {
  if (!poster.complete) {
    await new Promise<void>(resolve => {
      poster.addEventListener("load", () => { resolve(); }, { once: true });
      poster.addEventListener("error", () => { resolve(); }, { once: true });
    });
  }
  if (poster.naturalWidth === 0) {
    throw new Error(`FAIRY_BEAR_ART: ${new URL(poster.src).pathname} could not be loaded. Reload the page to fetch it again.`);
  }
}

/**
 * Start one registered companion on `doc` through the shared engine.
 *
 * Validates page markup, registry lookup, and any external descriptor before
 * mounting in parallel with the poster image, then drives the mounted runtime
 * from the engine's single `requestAnimationFrame` loop.
 */
export async function startCompanion(
  doc: Document,
  registry: CompanionRegistry,
  companionId: string,
  options: StartCompanionOptions = {},
): Promise<RunningCompanion> {
  const poster = doc.querySelector("img");
  const canvas = doc.querySelector("canvas");
  const meter = doc.querySelector("progress");
  if (poster === null || !(canvas instanceof HTMLCanvasElement) || meter === null) {
    throw new Error("FAIRY_BEAR_MARKUP: A poster image, a canvas and a progress bar are required.");
  }
  const entry = registry.get(companionId);
  const descriptor = options.descriptor === undefined
    ? entry.descriptor
    : parseCompanionDescriptor(options.descriptor);
  if (descriptor.id !== entry.descriptor.id) {
    throw new Error(
      `FAIRY_COMPANION_DESCRIPTOR: Descriptor id "${descriptor.id}" does not match companion "${entry.descriptor.id}".`,
    );
  }
  const abort = new AbortController();
  const mountingPromise = entry.mount({
    descriptor,
    canvas,
    progress: (got, all): void => {
      meter.max = all;
      meter.value = got;
      meter.hidden = got === all;
    },
    random: options.random ?? Math.random,
    assetVersion: options.assetVersion ?? "",
    theme: options.theme,
    plateFolder: options.plateFolder,
    themes: options.themes,
    signal: abort.signal,
  });
  mountingPromise.catch(() => undefined);
  let runtime: CompanionRuntime;
  try {
    [runtime] = await Promise.all([mountingPromise, posted(poster)]);
  } catch (error) {
    abort.abort();
    throw error;
  }
  const fit = (): void => {
    runtime.resize(stageBackingScale(canvas.getBoundingClientRect().height, window.devicePixelRatio, descriptor.stageHeight));
  };
  let previous: number | null = null;
  let elapsed = 0;
  let request = 0;
  fit();
  runtime.stepAndDraw(0, 0);
  const tap = (event: PointerEvent): void => { runtime.onPointerDown(event, elapsed / 1000); };
  const move = (event: PointerEvent): void => { runtime.onPointerMove(event); };
  const release = (event: PointerEvent): void => { runtime.onPointerRelease(event, elapsed / 1000); };
  const pause = (): void => {
    runtime.onPause(elapsed / 1000);
    previous = null;
  };
  canvas.addEventListener("pointerdown", tap);
  canvas.addEventListener("pointermove", move);
  for (const name of RELEASE_EVENTS) canvas.addEventListener(name, release);
  window.addEventListener("blur", pause);
  doc.addEventListener("visibilitychange", pause);
  window.addEventListener("resize", fit);
  const animate = (now: number): void => {
    const delta = previous === null ? 0 : Math.min(now - previous, LONGEST_FRAME);
    previous = now;
    elapsed += delta;
    runtime.stepAndDraw(delta, elapsed / 1000);
    request = requestAnimationFrame(animate);
  };
  request = requestAnimationFrame(animate);
  return {
    descriptor,
    addBalloons: (art: BalloonArt): void => {
      if (runtime.addBalloons === undefined) {
        throw new Error(`FAIRY_COMPANION_CAPABILITY: Companion "${descriptor.id}" does not support balloons.`);
      }
      runtime.addBalloons(art, elapsed / 1000);
    },
    dispose: (): void => {
      cancelAnimationFrame(request);
      canvas.removeEventListener("pointerdown", tap);
      canvas.removeEventListener("pointermove", move);
      for (const name of RELEASE_EVENTS) canvas.removeEventListener(name, release);
      window.removeEventListener("blur", pause);
      doc.removeEventListener("visibilitychange", pause);
      window.removeEventListener("resize", fit);
      runtime.dispose();
    },
    loaded: runtime.loaded,
  };
}

/**
 * Open a companion page at its single browser boundary: wire fullscreen,
 * report lifecycle happenings to an optional origin sink, start the registered
 * companion, and surface every failure visibly in `[role=alert]`.
 */
export function openCompanion(
  doc: Document,
  win: Window,
  registry: CompanionRegistry,
  companionId: string,
  options: OpenCompanionOptions = {},
): void {
  const poster = doc.querySelector("img");
  const meter = doc.querySelector("progress");
  const alert = doc.querySelector("[role=alert]");
  if (poster === null || meter === null || alert === null) {
    throw new Error("FAIRY_BEAR_MARKUP: A poster image, a progress bar and an alert line are required.");
  }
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
  startCompanion(doc, registry, companionId, {
    assetVersion,
    theme: options.theme,
    plateFolder: options.plateFolder,
    themes: options.themes,
    descriptor: options.descriptor,
  }).then(companion => {
    tell(Happening.Awake);
    win.addEventListener("pagehide", companion.dispose, { once: true });
    if (!birthday) return companion.loaded;
    if (!companion.descriptor.balloons.enabled) {
      companion.dispose();
      throw new Error(`FAIRY_COMPANION_CAPABILITY: Companion "${companion.descriptor.id}" does not support balloons.`);
    }
    const balloons = loadBalloons(companion.descriptor.balloons.assetRoot, assetVersion).then(art => { companion.addBalloons(art); });
    return Promise.all([companion.loaded, balloons]).then(() => undefined);
  }).then(() => { tell(Happening.Whole); }).catch(fail);
}
