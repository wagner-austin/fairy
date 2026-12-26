/**
 * Emma's living-room page (`emma.austinwagner.org`): Parker breathing in her chair.
 *
 * Serves one full-width 20:9 room stage matching Bear's stage geometry on every
 * screen, starts muted inline looping playback regardless of `prefers-reduced-motion`
 * (ruling `b379d516`), keeps the first-frame poster visible only until playback
 * begins, and retries playback on the first tap when the browser refuses autoplay.
 */

/** Optional build stamp passed by `stamp-emma.ts` into `dist-emma/index.html`. */
export interface EmmaOptions {
  readonly assetVersion?: string;
}

/** Live handle returned by `openEmma` for clean teardown. */
export interface EmmaController {
  readonly dispose: () => void;
}

function versioned(path: string, assetVersion: string): string {
  return assetVersion === "" ? path : `${path}?v=${assetVersion}`;
}

/**
 * Bind Parker's muted 20:9 breathing loop to `doc` and `win`.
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

  video.muted = true;
  video.defaultMuted = true;
  video.loop = true;
  video.playsInline = true;
  video.autoplay = true;
  video.setAttribute("muted", "");
  video.setAttribute("playsinline", "");
  video.setAttribute("webkit-playsinline", "");

  const target = versioned("/emma/parker.mp4", assetVersion);
  delete video.dataset.ready;
  video.setAttribute("src", target);
  video.load();

  video.addEventListener("playing", onPlaying);
  win.addEventListener("click", onFirstTap, { passive: true });
  doc.addEventListener("visibilitychange", onVisibility);
  startPlayback();

  return {
    dispose: (): void => {
      video.removeEventListener("playing", onPlaying);
      win.removeEventListener("click", onFirstTap);
      doc.removeEventListener("visibilitychange", onVisibility);
      video.pause();
    },
  };
}
