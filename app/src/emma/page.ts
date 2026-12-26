/**
 * Emma's living-room page (`emma.austinwagner.org`): Parker breathing in her chair.
 *
 * Selects the phone room crop or full-room desktop crop by viewport aspect ratio,
 * starts muted inline looping playback regardless of `prefers-reduced-motion`
 * (matching Bear's companion engine), keeps the matching first-frame poster visible
 * only until playback begins, and retries playback on the first tap when the
 * browser refuses autoplay.
 */

/** Media query selecting the phone room crop for upright screens (`384x824`, `390x844`). */
export const PORTRAIT_QUERY = "(max-aspect-ratio: 3/4)";

/** Layout crop served for the current viewport. */
export type EmmaVariant = "desktop" | "phone";

/** Optional build stamp passed by `stamp-emma.ts` into `dist-emma/index.html`. */
export interface EmmaOptions {
  readonly assetVersion?: string;
}

/** Live handle returned by `openEmma` for inspection and clean teardown. */
export interface EmmaController {
  readonly variant: () => EmmaVariant;
  readonly dispose: () => void;
}

function versioned(path: string, assetVersion: string): string {
  return assetVersion === "" ? path : `${path}?v=${assetVersion}`;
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
  let currentVariant: EmmaVariant = portraitQuery.matches ? "phone" : "desktop";

  const onBlocked = (): void => {
    delete video.dataset.ready;
    video.dataset.playback = "blocked";
  };

  const startPlayback = (): void => {
    void video.play().catch(onBlocked);
  };

  const onPlaying = (): void => {
    video.dataset.ready = "true";
    video.dataset.playback = "playing";
  };

  const apply = (): void => {
    currentVariant = portraitQuery.matches ? "phone" : "desktop";
    doc.documentElement.dataset.variant = currentVariant;
    video.dataset.variant = currentVariant;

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
    startPlayback();
  };

  const onFirstTap = (): void => {
    if (video.paused) {
      startPlayback();
    }
  };

  const onVisibility = (): void => {
    if (!doc.hidden && video.paused) {
      startPlayback();
    }
  };

  video.addEventListener("playing", onPlaying);
  portraitQuery.addEventListener("change", apply);
  win.addEventListener("click", onFirstTap, { passive: true });
  doc.addEventListener("visibilitychange", onVisibility);
  apply();

  return {
    variant: (): EmmaVariant => currentVariant,
    dispose: (): void => {
      video.removeEventListener("playing", onPlaying);
      portraitQuery.removeEventListener("change", apply);
      win.removeEventListener("click", onFirstTap);
      doc.removeEventListener("visibilitychange", onVisibility);
      video.pause();
    },
  };
}
