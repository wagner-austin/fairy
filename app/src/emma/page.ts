/**
 * Emma's living-room page (`emma.austinwagner.org`): Parker breathing in her chair.
 *
 * Selects the phone portrait crop or desktop crop by viewport aspect ratio,
 * starts muted inline looping playback (iOS Safari autoplay safe), keeps the
 * matching first-frame poster visible until video playback begins, and stays on
 * the static poster with video paused and hidden under `prefers-reduced-motion: reduce`.
 */

/** Media query selecting the tighter portrait crop for phones (`384x824` etc.). */
export const PORTRAIT_QUERY = "(max-aspect-ratio: 3/4)";

/** Media query disabling looping motion in favor of the matching still poster. */
export const REDUCED_MOTION_QUERY = "(prefers-reduced-motion: reduce)";

/** Layout crop served for the current viewport. */
export type EmmaVariant = "desktop" | "phone";

/** Optional build stamp passed by `stamp-emma.ts` into `dist-emma/index.html`. */
export interface EmmaOptions {
  readonly assetVersion?: string;
}

/** Live handle returned by `openEmma` for inspection and clean teardown. */
export interface EmmaController {
  readonly variant: () => EmmaVariant;
  readonly reducedMotion: () => boolean;
  readonly dispose: () => void;
}

function versioned(path: string, assetVersion: string): string {
  return assetVersion === "" ? path : `${path}?v=${assetVersion}`;
}

function ignorePlayFailure(): void {
  // Leaving the stripped first-frame poster visible is the safe fallback when autoplay is blocked.
}

function startPlayback(video: HTMLVideoElement): void {
  void video.play().catch(ignorePlayFailure);
}

/**
 * Bind Parker's muted breathing loop to `doc` and `win`.
 *
 * Throws `FAIRY_EMMA_MARKUP` if the page is missing its `.poster` image or `<video>` element.
 */
export function openEmma(doc: Document, win: Window, options: EmmaOptions = {}): EmmaController {
  const poster = doc.querySelector("img.poster");
  const video = doc.querySelector("video");
  if (!(poster instanceof HTMLImageElement) || video === null) {
    throw new Error("FAIRY_EMMA_MARKUP: A poster image and a video element are required.");
  }

  const assetVersion = options.assetVersion ?? "";
  const portraitQuery = win.matchMedia(PORTRAIT_QUERY);
  const reducedQuery = win.matchMedia(REDUCED_MOTION_QUERY);
  let currentVariant: EmmaVariant = portraitQuery.matches ? "phone" : "desktop";
  let currentReduced = reducedQuery.matches;

  const onPlaying = (): void => {
    video.dataset.ready = "true";
  };

  const apply = (): void => {
    currentVariant = portraitQuery.matches ? "phone" : "desktop";
    currentReduced = reducedQuery.matches;
    doc.documentElement.dataset.variant = currentVariant;
    video.dataset.variant = currentVariant;
    video.dataset.motion = currentReduced ? "reduced" : "active";

    if (currentReduced) {
      video.pause();
      video.hidden = true;
      delete video.dataset.ready;
      if (video.hasAttribute("src")) {
        video.removeAttribute("src");
        video.load();
      }
      return;
    }

    video.hidden = false;
    video.muted = true;
    video.defaultMuted = true;
    video.loop = true;
    video.playsInline = true;
    video.autoplay = true;
    video.setAttribute("muted", "");
    video.setAttribute("playsinline", "");
    video.setAttribute("webkit-playsinline", "");

    const target = versioned(
      currentVariant === "phone" ? "/emma/parker-phone.mp4" : "/emma/parker-desktop.mp4",
      assetVersion,
    );
    if (video.getAttribute("src") !== target) {
      delete video.dataset.ready;
      video.setAttribute("src", target);
      video.load();
    }
    startPlayback(video);
  };

  const onVisibility = (): void => {
    if (!doc.hidden && !currentReduced) {
      startPlayback(video);
    }
  };

  video.addEventListener("playing", onPlaying);
  portraitQuery.addEventListener("change", apply);
  reducedQuery.addEventListener("change", apply);
  doc.addEventListener("visibilitychange", onVisibility);
  apply();

  return {
    variant: (): EmmaVariant => currentVariant,
    reducedMotion: (): boolean => currentReduced,
    dispose: (): void => {
      video.removeEventListener("playing", onPlaying);
      portraitQuery.removeEventListener("change", apply);
      reducedQuery.removeEventListener("change", apply);
      doc.removeEventListener("visibilitychange", onVisibility);
      video.pause();
    },
  };
}
