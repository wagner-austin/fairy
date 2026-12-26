/**
 * Emma's living-room page in headless Chromium: single 20:9 room stage matching
 * Bear's stage format on every screen, muted inline autoplay that keeps
 * advancing under both `prefers-reduced-motion` settings (including live changes
 * while playing), and first-tap retry when the browser refuses autoplay.
 */
import { afterEach, expect, it } from "vitest";
import { commands } from "vitest/browser";

import { openEmma } from "../../src/emma/page.js";

function mountMarkup(): { readonly poster: HTMLImageElement; readonly video: HTMLVideoElement } {
  document.body.innerHTML = [
    "<main>",
    '<img class="poster" src="/emma/poster.webp" width="1920" height="864" alt="Parker">',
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

it("plays the single 20:9 room video across both reduced-motion settings and live preference toggles", async () => {
  await commands.serveSyntheticVideo("**/emma/parker.mp4*");
  await commands.setReducedMotion("no-preference");
  const { video } = mountMarkup();

  const ctrl = openEmma(document, window, { assetVersion: "0123456789ab" });
  try {
    expect(video.muted).toBe(true);
    expect(video.defaultMuted).toBe(true);
    expect(video.loop).toBe(true);
    expect(video.playsInline).toBe(true);
    expect(video.getAttribute("webkit-playsinline")).toBe("");
    expect(video.getAttribute("src")).toBe("/emma/parker.mp4?v=0123456789ab");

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
  } finally {
    ctrl.dispose();
  }
});

it("starts and advances the unversioned 20:9 video when prefers-reduced-motion: reduce is already active", async () => {
  await commands.serveSyntheticVideo("**/emma/parker.mp4*");
  await commands.setReducedMotion("reduce");
  expect(window.matchMedia("(prefers-reduced-motion: reduce)").matches).toBe(true);

  const { video } = mountMarkup();
  const ctrl = openEmma(document, window);
  try {
    expect(video.getAttribute("src")).toBe("/emma/parker.mp4");
    await waitForAdvance(video);
    expect(video.paused).toBe(false);
  } finally {
    ctrl.dispose();
  }
});

it("keeps the poster visible when autoplay is blocked and starts playback on the first tap or visibility return", async () => {
  await commands.serveSyntheticVideo("**/emma/parker.mp4*");
  document.body.innerHTML = [
    "<main>",
    '<img class="poster" src="/emma/poster.webp" width="1920" height="864" alt="Parker">',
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

  const ctrl = openEmma(document, window, { assetVersion: "abcdef012345" });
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
