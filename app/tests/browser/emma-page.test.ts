/**
 * Emma's living-room page in headless Chromium: startup, phone vs desktop crop
 * selection, autoplay mute/inline flags, and prefers-reduced-motion fallback.
 */
import { afterEach, expect, it } from "vitest";
import { commands } from "vitest/browser";

import { openEmma, PORTRAIT_QUERY, REDUCED_MOTION_QUERY } from "../../src/emma/page.js";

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

function makeFakeWindow(initial: { readonly portrait: boolean; readonly reduced: boolean }): {
  readonly win: Window;
  readonly setPortrait: (matches: boolean) => void;
  readonly setReduced: (matches: boolean) => void;
} {
  let portrait = initial.portrait;
  let reduced = initial.reduced;
  const portraitListeners = new Set<() => void>();
  const reducedListeners = new Set<() => void>();

  const makeList = (
    media: string,
    getMatches: () => boolean,
    listeners: Set<() => void>,
  ): MediaQueryList => {
    const list: Record<string, unknown> = {
      media,
      get matches(): boolean {
        return getMatches();
      },
      onchange: null,
      addEventListener: (_type: string, fn: () => void): void => {
        listeners.add(fn);
      },
      removeEventListener: (_type: string, fn: () => void): void => {
        listeners.delete(fn);
      },
    };
    return Object.setPrototypeOf(list, EventTarget.prototype);
  };

  const portraitList = makeList(PORTRAIT_QUERY, () => portrait, portraitListeners);
  const reducedList = makeList(REDUCED_MOTION_QUERY, () => reduced, reducedListeners);

  const proxy = new Proxy(window, {
    get(target, prop, receiver): unknown {
      if (prop === "matchMedia") {
        return (query: string): MediaQueryList =>
          query === PORTRAIT_QUERY ? portraitList : reducedList;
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
    setReduced(matches: boolean): void {
      reduced = matches;
      for (const fn of reducedListeners) {
        fn();
      }
    },
  };
}

afterEach(async () => {
  await commands.releaseRequests();
});

it("refuses a page missing its poster image or video element", () => {
  const doc = document.implementation.createHTMLDocument();
  for (const markup of ["", '<img class="poster">', "<video></video>"]) {
    doc.body.innerHTML = markup;
    expect(() => openEmma(doc, window)).toThrow(/FAIRY_EMMA_MARKUP/);
  }
});

it("selects desktop and phone videos with muted inline autoplay, handles play failure, and switches to static poster under reduced motion", async () => {
  await commands.refuseRequests("**/emma/**");
  const { video } = mountMarkup();
  const fake = makeFakeWindow({ portrait: false, reduced: false });

  const ctrl = openEmma(document, fake.win, { assetVersion: "0123456789ab" });
  expect(ctrl.variant()).toBe("desktop");
  expect(ctrl.reducedMotion()).toBe(false);
  expect(video.hidden).toBe(false);
  expect(video.muted).toBe(true);
  expect(video.defaultMuted).toBe(true);
  expect(video.loop).toBe(true);
  expect(video.playsInline).toBe(true);
  expect(video.getAttribute("webkit-playsinline")).toBe("");
  expect(video.getAttribute("src")).toBe("/emma/parker-desktop.mp4?v=0123456789ab");

  // Wait briefly so Chromium's rejected play() settles through ignorePlayFailure without unhandled errors.
  await new Promise<void>(resolve => {
    setTimeout(resolve, 100);
  });

  // Playing event marks the video ready to crossfade over the poster.
  video.dispatchEvent(new Event("playing"));
  expect(video.dataset.ready).toBe("true");

  // Switching to portrait aspect (phone 384x824) switches to the phone crop.
  fake.setPortrait(true);
  expect(ctrl.variant()).toBe("phone");
  expect(video.getAttribute("src")).toBe("/emma/parker-phone.mp4?v=0123456789ab");
  expect(video.dataset.ready).toBeUndefined();

  // Returning to visibility while active re-triggers playback cleanly.
  document.dispatchEvent(new Event("visibilitychange"));

  // Enabling prefers-reduced-motion hides and pauses the video, removing its src so only the still poster shows.
  fake.setReduced(true);
  expect(ctrl.reducedMotion()).toBe(true);
  expect(video.hidden).toBe(true);
  expect(video.hasAttribute("src")).toBe(false);
  expect(video.dataset.motion).toBe("reduced");
  document.dispatchEvent(new Event("visibilitychange"));

  // Calling reduced again with no src and toggling back to active exercises both branches.
  fake.setPortrait(false);
  expect(video.hasAttribute("src")).toBe(false);
  fake.setReduced(false);
  expect(video.getAttribute("src")).toBe("/emma/parker-desktop.mp4?v=0123456789ab");
  fake.setReduced(false);
  expect(video.getAttribute("src")).toBe("/emma/parker-desktop.mp4?v=0123456789ab");

  ctrl.dispose();
});

it("uses unversioned media paths when opened without assetVersion", () => {
  const { video } = mountMarkup();
  const fake = makeFakeWindow({ portrait: true, reduced: false });
  const ctrl = openEmma(document, fake.win);
  expect(video.getAttribute("src")).toBe("/emma/parker-phone.mp4");
  ctrl.dispose();
});
