/**
 * Emma's living-room page in headless Chromium: startup, phone vs desktop crop
 * selection, muted inline autoplay that keeps advancing under both
 * `prefers-reduced-motion` settings (including live changes while playing), and
 * first-tap retry when the browser refuses autoplay.
 */
import { afterEach, expect, it } from "vitest";
import { commands } from "vitest/browser";

import { openEmma, PORTRAIT_QUERY } from "../../src/emma/page.js";

function mountMarkup(): { readonly poster: HTMLImageElement; readonly video: HTMLVideoElement } {
  document.body.innerHTML = [
    "<main>",
    '<picture><source media="(max-aspect-ratio: 3/4)" srcset="/emma/poster-phone.webp">',
    '<img class="poster" src="/emma/poster-desktop.webp" alt="Parker"></picture>',
    '<video autoplay loop muted playsinline webkit-playsinline disablepictureinpicture disableremoteplayback></video>',
    "</main>",
  ].join("");
  const poster = document.querySelector("img.poster");
  const video = document.querySelector("video");
  if (!(poster instanceof HTMLImageElement) || video === null) {
    throw new Error("Test markup missing poster or video");
  }
  return { poster, video };
}

function makePortraitWindow(initialPortrait: boolean): {
  readonly win: Window;
  readonly setPortrait: (matches: boolean) => void;
} {
  let portrait = initialPortrait;
  const portraitListeners = new Set<() => void>();

  const list: Record<string, unknown> = {
    media: PORTRAIT_QUERY,
    get matches(): boolean {
      return portrait;
    },
    onchange: null,
    addEventListener: (_type: string, fn: () => void): void => {
      portraitListeners.add(fn);
    },
    removeEventListener: (_type: string, fn: () => void): void => {
      portraitListeners.delete(fn);
    },
  };
  const portraitList: MediaQueryList = Object.setPrototypeOf(list, EventTarget.prototype);

  const proxy = new Proxy(window, {
    get(target, prop, receiver): unknown {
      if (prop === "matchMedia") {
        return (query: string): MediaQueryList =>
          query === PORTRAIT_QUERY ? portraitList : target.matchMedia(query);
      }
      const value: unknown = Reflect.get(target, prop, receiver);
      return typeof value === "function" ? value.bind(target) : value;
    },
  });

  return {
    win: proxy,
    setPortrait(matches: boolean): void {
      portrait = matches;
      for (const fn of portraitListeners) {
        fn();
      }
    },
  };
}

async function waitForAdvance(video: HTMLVideoElement, minDelta = 0.08): Promise<number> {
  const deadline = Date.now() + 3000;
  while (video.dataset.ready !== "true" && Date.now() < deadline) {
    await new Promise<void>(resolve => {
      setTimeout(resolve, 25);
    });
  }
  expect(video.dataset.ready).toBe("true");
  expect(video.dataset.playback).toBe("playing");
  const start = video.currentTime;
  while (video.currentTime - start < minDelta && Date.now() < deadline) {
    await new Promise<void>(resolve => {
      setTimeout(resolve, 25);
    });
  }
  expect(video.currentTime).toBeGreaterThan(start);
  return video.currentTime;
}

afterEach(async () => {
  await commands.setReducedMotion("no-preference");
  await commands.releaseRequests();
});

it("refuses a page missing its poster image or video element", () => {
  const doc = document.implementation.createHTMLDocument();
  for (const markup of ["", '<img class="poster">', "<video></video>"]) {
    doc.body.innerHTML = markup;
    expect(() => openEmma(doc, window)).toThrow(/FAIRY_EMMA_MARKUP/);
  }
});

it("keeps Parker's video advancing across both reduced-motion settings, live preference toggles, and viewport switches", async () => {
  await commands.serveSyntheticVideo("**/emma/parker-*.mp4*");
  await commands.setReducedMotion("no-preference");
  const { video } = mountMarkup();
  const fake = makePortraitWindow(false);

  const ctrl = openEmma(document, fake.win, { assetVersion: "0123456789ab" });
  try {
    expect(ctrl.variant()).toBe("desktop");
    expect(video.muted).toBe(true);
    expect(video.defaultMuted).toBe(true);
    expect(video.loop).toBe(true);
    expect(video.playsInline).toBe(true);
    expect(video.getAttribute("webkit-playsinline")).toBe("");
    expect(video.getAttribute("src")).toBe("/emma/parker-desktop.mp4?v=0123456789ab");

    const tNoPref = await waitForAdvance(video);
    expect(tNoPref).toBeGreaterThan(0);

    // Toggling prefers-reduced-motion: reduce while playing must NOT pause or hide the video.
    await commands.setReducedMotion("reduce");
    expect(window.matchMedia("(prefers-reduced-motion: reduce)").matches).toBe(true);
    const tReduced = await waitForAdvance(video);
    expect(tReduced).toBeGreaterThan(tNoPref);
    expect(video.paused).toBe(false);
    expect(video.hidden).toBe(false);

    // Tapping or re-firing visibility while already playing is a safe no-op.
    await commands.touchTap(120, 120);
    document.dispatchEvent(new Event("visibilitychange"));
    expect(video.paused).toBe(false);

    // Switching to portrait aspect switches to the phone room crop and keeps advancing.
    fake.setPortrait(true);
    expect(ctrl.variant()).toBe("phone");
    expect(video.getAttribute("src")).toBe("/emma/parker-phone.mp4?v=0123456789ab");
    await waitForAdvance(video);

    // Re-firing change with the same variant keeps the same src without reloading.
    fake.setPortrait(true);
    expect(video.getAttribute("src")).toBe("/emma/parker-phone.mp4?v=0123456789ab");
  } finally {
    ctrl.dispose();
  }
});

it("starts and advances video immediately when the browser already has prefers-reduced-motion: reduce", async () => {
  await commands.serveSyntheticVideo("**/emma/parker-*.mp4*");
  await commands.setReducedMotion("reduce");
  expect(window.matchMedia("(prefers-reduced-motion: reduce)").matches).toBe(true);

  const { video } = mountMarkup();
  const fake = makePortraitWindow(true);
  const ctrl = openEmma(document, fake.win);
  try {
    expect(video.getAttribute("src")).toBe("/emma/parker-phone.mp4");
    await waitForAdvance(video);
    expect(video.paused).toBe(false);
  } finally {
    ctrl.dispose();
  }
});

it("keeps the poster visible when autoplay is blocked and starts playback on the first tap or visibility return", async () => {
  await commands.serveSyntheticVideo("**/emma/parker-*.mp4*");
  document.body.innerHTML = [
    "<main>",
    '<picture><source media="(max-aspect-ratio: 3/4)" srcset="/emma/poster-phone.webp">',
    '<img class="poster" src="/emma/poster-desktop.webp" alt="Parker"></picture>',
    '<video loop muted playsinline webkit-playsinline disablepictureinpicture disableremoteplayback></video>',
    "</main>",
  ].join("");
  const video = document.querySelector("video");
  if (video === null) {
    throw new Error("Test markup missing video");
  }
  // Headless Chromium runs with autoplay enabled; simulate a browser autoplay policy blocking automatic start.
  Object.defineProperty(video, "autoplay", {
    configurable: true,
    get: () => false,
    set: () => {},
  });
  const nativePlay = video.play.bind(video);
  let blockedRemaining = 1;
  video.play = (): Promise<void> => {
    if (blockedRemaining > 0) {
      blockedRemaining -= 1;
      return Promise.reject(new DOMException("Autoplay denied", "NotAllowedError"));
    }
    return nativePlay();
  };

  const fake = makePortraitWindow(false);
  const ctrl = openEmma(document, fake.win, { assetVersion: "abcdef012345" });
  try {
    await new Promise<void>(resolve => {
      setTimeout(resolve, 60);
    });
    expect(video.dataset.ready).toBeUndefined();
    expect(video.dataset.playback).toBe("blocked");
    expect(video.paused).toBe(true);

    // First real tap retries playback and reveals the advancing video over the poster.
    await commands.touchTap(120, 120);
    await waitForAdvance(video);
    expect(video.paused).toBe(false);

    // Pausing and firing visibilitychange while hidden does nothing; when visible it resumes.
    video.pause();
    Object.defineProperty(document, "hidden", { configurable: true, get: () => true });
    try {
      document.dispatchEvent(new Event("visibilitychange"));
      expect(video.paused).toBe(true);
    } finally {
      Reflect.deleteProperty(document, "hidden");
    }
    document.dispatchEvent(new Event("visibilitychange"));
    await waitForAdvance(video);
    expect(video.paused).toBe(false);
  } finally {
    ctrl.dispose();
  }
});
