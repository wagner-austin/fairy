/**
 * Real input for the browser tests, run in Node through Playwright.
 *
 * A tap reaches the page through the browser's own touch pipeline, as a
 * finger on the touchscreen or the S23 does, so the page's event handlers see
 * exactly the events it will see on the device; a PointerEvent dispatched
 * from inside the page is not that. Tests run inside Vitest's iframe, so a
 * point is given in the iframe's CSS pixels and shifted by the iframe's place
 * in the page. The same approach as idle's tests/browser/browser-commands.ts.
 *
 * A slow or broken network is real too: requests are kept back or answered
 * 404 by Playwright's own routing, between the page and the server, so the
 * page's loading code meets what it would meet on a phone's mobile data.
 */

// The Playwright provider is what gives a command's context its page and
// frame; importing it brings that into the context's type.
import type {} from "@vitest/browser-playwright";
import type { BrowserCommand, BrowserCommandContext } from "vitest/node";

import { Posture } from "../../src/bear/director.js";
import { bearAttachPoint } from "../../src/bear/layout.js";
import { STAGE_HEIGHT, STAGE_WIDTH } from "../../src/stage.js";

/**
 * A point in the tester iframe, as page coordinates.
 *
 * @param context - The command's browser context.
 * @param x - Horizontal position inside the iframe.
 * @param y - Vertical position inside the iframe.
 * @returns The same point in page coordinates.
 * @throws Error When the tester iframe is not laid out, so no input could reach it.
 */
async function inPage(context: BrowserCommandContext, x: number, y: number): Promise<{ x: number; y: number }> {
  const frame = await context.frame();
  const box = await (await frame.frameElement()).boundingBox();
  if (box === null) {
    throw new Error("BROWSER_FRAME_UNLAID: the tester iframe is not laid out");
  }
  return { x: box.x + x, y: box.y + y };
}

/** Tap the real touchscreen at a point in the tester iframe. */
export const touchTap: BrowserCommand<[x: number, y: number]> = async (context, x, y) => {
  const at = await inPage(context, x, y);
  await context.page.touchscreen.tap(at.x, at.y);
};

/** Read the bear's live attach center inside the tester iframe and map it to page coordinates. */
async function liveBearAttachInPage(context: BrowserCommandContext): Promise<{ x: number; y: number }> {
  const frame = await context.frame();
  const sample = await frame.evaluate(() => {
    const canvas = document.querySelector("canvas");
    if (canvas === null) return null;
    const rect = canvas.getBoundingClientRect();
    return {
      bearX: Number(canvas.dataset.x),
      posture: canvas.dataset.posture ?? "",
      left: rect.left,
      top: rect.top,
      width: rect.width,
      height: rect.height,
    };
  });
  if (sample === null || !Number.isFinite(sample.bearX) || sample.width <= 0 || sample.height <= 0) {
    throw new Error("BROWSER_BEAR_UNREADABLE: canvas or live bear coordinates are unavailable");
  }
  const posture = sample.posture === Posture.Sitting ? Posture.Sitting : Posture.Standing;
  const stage = bearAttachPoint(sample.bearX, posture);
  return inPage(
    context,
    sample.left + (stage.x * sample.width) / STAGE_WIDTH,
    sample.top + (stage.y * sample.height) / STAGE_HEIGHT,
  );
}

/** Exercise the browser's native captured mouse path, including moves past the canvas. */
export const pointerSwipe: BrowserCommand<[x: number, y: number, toX: number, toY: number]> = async (context, x, y, toX, toY) => {
  const from = await inPage(context, x, y);
  const to = await inPage(context, toX, toY);
  await context.page.mouse.move(from.x, from.y);
  await context.page.mouse.down();
  await context.page.mouse.move(to.x, to.y, { steps: 8 });
  await context.page.mouse.up();
};

/** Drag with native mouse events and aim at the bear's live attach center at the moment of release. */
export const pointerSwipeToBear: BrowserCommand<[x: number, y: number, stepDelayMs?: number]> = async (context, x, y, stepDelayMs = 0) => {
  const from = await inPage(context, x, y);
  await context.page.mouse.move(from.x, from.y);
  await context.page.mouse.down();
  const steps = 8;
  for (let i = 1; i <= steps; i += 1) {
    if (stepDelayMs > 0) await context.page.waitForTimeout(stepDelayMs);
    const target = await liveBearAttachInPage(context);
    await context.page.mouse.move(
      from.x + ((target.x - from.x) * i) / steps,
      from.y + ((target.y - from.y) * i) / steps,
    );
  }
  const releaseTarget = await liveBearAttachInPage(context);
  await context.page.mouse.move(releaseTarget.x, releaseTarget.y);
  await context.page.mouse.up();
};

/** Drag with native CDP touch events and aim at the bear's live attach center at the moment of release. */
export const touchDragToBear: BrowserCommand<[x: number, y: number, stepDelayMs?: number]> = async (context, x, y, stepDelayMs = 0) => {
  const from = await inPage(context, x, y);
  const cdp = await context.page.context().newCDPSession(context.page);
  try {
    await cdp.send("Input.dispatchTouchEvent", {
      type: "touchStart",
      touchPoints: [{ x: from.x, y: from.y, radiusX: 6, radiusY: 6, force: 1, id: 1 }],
    });
    const steps = 8;
    for (let i = 1; i <= steps; i += 1) {
      if (stepDelayMs > 0) await context.page.waitForTimeout(stepDelayMs);
      const target = await liveBearAttachInPage(context);
      await cdp.send("Input.dispatchTouchEvent", {
        type: "touchMove",
        touchPoints: [{
          x: from.x + ((target.x - from.x) * i) / steps,
          y: from.y + ((target.y - from.y) * i) / steps,
          radiusX: 6,
          radiusY: 6,
          force: 1,
          id: 1,
        }],
      });
    }
    const releaseTarget = await liveBearAttachInPage(context);
    await cdp.send("Input.dispatchTouchEvent", {
      type: "touchMove",
      touchPoints: [{
        x: releaseTarget.x,
        y: releaseTarget.y,
        radiusX: 6,
        radiusY: 6,
        force: 1,
        id: 1,
      }],
    });
    await cdp.send("Input.dispatchTouchEvent", {
      type: "touchEnd",
      touchPoints: [],
    });
  } finally {
    await cdp.detach();
  }
};

/** Drive a real Chromium touch drag via CDP Input.dispatchTouchEvent (trusted touch PointerEvents). */
export const touchDrag: BrowserCommand<[x: number, y: number, toX: number, toY: number]> = async (context, x, y, toX, toY) => {
  const from = await inPage(context, x, y);
  const to = await inPage(context, toX, toY);
  const cdp = await context.page.context().newCDPSession(context.page);
  try {
    await cdp.send("Input.dispatchTouchEvent", {
      type: "touchStart",
      touchPoints: [{ x: from.x, y: from.y, radiusX: 6, radiusY: 6, force: 1, id: 1 }],
    });
    const steps = 8;
    for (let i = 1; i <= steps; i += 1) {
      await cdp.send("Input.dispatchTouchEvent", {
        type: "touchMove",
        touchPoints: [{
          x: from.x + ((to.x - from.x) * i) / steps,
          y: from.y + ((to.y - from.y) * i) / steps,
          radiusX: 6,
          radiusY: 6,
          force: 1,
          id: 1,
        }],
      });
    }
    await cdp.send("Input.dispatchTouchEvent", {
      type: "touchEnd",
      touchPoints: [],
    });
  } finally {
    await cdp.detach();
  }
};

/** Drive a real Chromium touch drag that terminates with native touchCancel (pointercancel + lostpointercapture). */
export const touchDragCancel: BrowserCommand<[x: number, y: number, toX: number, toY: number]> = async (context, x, y, toX, toY) => {
  const from = await inPage(context, x, y);
  const to = await inPage(context, toX, toY);
  const cdp = await context.page.context().newCDPSession(context.page);
  try {
    await cdp.send("Input.dispatchTouchEvent", {
      type: "touchStart",
      touchPoints: [{ x: from.x, y: from.y, radiusX: 6, radiusY: 6, force: 1, id: 1 }],
    });
    const steps = 8;
    for (let i = 1; i <= steps; i += 1) {
      await cdp.send("Input.dispatchTouchEvent", {
        type: "touchMove",
        touchPoints: [{
          x: from.x + ((to.x - from.x) * i) / steps,
          y: from.y + ((to.y - from.y) * i) / steps,
          radiusX: 6,
          radiusY: 6,
          force: 1,
          id: 1,
        }],
      });
    }
    await cdp.send("Input.dispatchTouchEvent", {
      type: "touchCancel",
      touchPoints: [],
    });
  } finally {
    await cdp.detach();
  }
};

/** The requests one glob is keeping from the network: whether they now pass, and those still waiting to. */
interface Hold { passing: boolean; readonly waiting: (() => Promise<void>)[] }

/** The globs whose requests are held, and those whose requests are answered here: refused, or collected. */
const holds = new Map<string, Hold>();
const refusals: string[] = [];
const attemptCounts = new Map<string, number>();

/** Let one glob's waiting requests go on, and its later ones straight through. */
async function pass(hold: Hold): Promise<void> {
  hold.passing = true;
  await Promise.all(hold.waiting.splice(0).map(go => go()));
}

/** Keep every request matching a glob from the network, as a slow connection does, until `passRequests` or `releaseRequests`. */
export const holdRequests: BrowserCommand<[pattern: string]> = async (context, pattern) => {
  const hold: Hold = { passing: false, waiting: [] };
  holds.set(pattern, hold);
  await context.page.route(pattern, async route => {
    if (hold.passing) await route.continue();
    else hold.waiting.push(() => route.continue());
  });
};

/**
 * Let the requests one glob holds through, leaving every other glob's held.
 *
 * @throws Error `BROWSER_HOLD_UNKNOWN` when `holdRequests` was not given that glob.
 */
export const passRequests: BrowserCommand<[pattern: string]> = async (context, pattern) => {
  const hold = holds.get(pattern);
  if (hold === undefined) throw new Error(`BROWSER_HOLD_UNKNOWN: no requests are held by ${pattern}`);
  await pass(hold);
  await context.page.unroute(pattern);
  holds.delete(pattern);
};

/** Answer every request matching a glob with 404, as a server that has lost the file does, until `releaseRequests`. */
export const refuseRequests: BrowserCommand<[pattern: string]> = async (context, pattern) => {
  refusals.push(pattern);
  attemptCounts.set(pattern, 0);
  await context.page.route(pattern, route => {
    attemptCounts.set(pattern, (attemptCounts.get(pattern) ?? 0) + 1);
    return route.fulfill({ status: 404 });
  });
};

/** Fail the first `failures` requests matching `pattern` with `status` (default 502), then let later retries pass. */
export const failRequestsCount: BrowserCommand<[pattern: string, failures: number, status?: number]> = async (
  context,
  pattern,
  failures,
  status = 502,
) => {
  refusals.push(pattern);
  attemptCounts.set(pattern, 0);
  await context.page.route(pattern, route => {
    const seen = (attemptCounts.get(pattern) ?? 0) + 1;
    attemptCounts.set(pattern, seen);
    if (seen <= failures) return route.fulfill({ status });
    return route.continue();
  });
};

/** Number of intercepted requests seen for `pattern` since `refuseRequests` or `failRequestsCount` was armed. */
export const requestAttempts: BrowserCommand<[pattern: string]> = (_context, pattern) => attemptCounts.get(pattern) ?? 0;

/** The bodies of the requests `collectRequests` has answered since they were last read. */
const collected: string[] = [];

/**
 * Answer every request matching a glob with 204 and keep its body, as a server
 * that takes the page's records does, until `releaseRequests`.
 */
export const collectRequests: BrowserCommand<[pattern: string]> = async (context, pattern) => {
  refusals.push(pattern);
  await context.page.route(pattern, async route => {
    collected.push(route.request().postData() ?? "");
    await route.fulfill({ status: 204 });
  });
};

/** The bodies collected since this was last asked, in the order they arrived. */
export const collectedRequests: BrowserCommand<[]> = () => collected.splice(0);

/** 2-second 16x16 12fps silent VP8 WebM used by browser tests to verify real advancing video. */
const SYNTHETIC_VIDEO_BYTES = Buffer.from(
  "GkXfo59ChoEBQveBAULygQRC84EIQoKEd2VibUKHgQJChYECGFOAZwH/////////EU2bdKtNu4tTq4QVSalmU6yBoU27i1OrhBZUrmtTrIHNTbuMU6uEElTDZ1OsggEa7AEAAAAAAABoAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAVSalmpyrXsYMPQkBNgI1MYXZmNjIuMTIuMTAyV0GNTGF2ZjYyLjEyLjEwMhZUrmvIrgEAAAAAAAA/14EBc8WIHj8XeMCkmBKcgQAitZyDdW5kiIEAhoVWX1ZQOIOBASPjg4QE95DV4JCwgRC6gRCagQJVsIRVuYEBElTDZ9hzc6BjwIBnyJpFo4dFTkNPREVSRIeNTGF2ZjYyLjEyLjEwMnNzsmPAi2PFiB4/F3jApJgSZ8ihRaOHRU5DT0RFUkSHlExhdmM2Mi4yOC4xMDIgbGlidnB4H0O2dUFF54EAo6yBAACAMAIAnQEqEAAQAABHCIWFiIWEiAICAnT0bzyA/v90b8jDRruk/U/lAKOVgQBTALEBAAEQEAAYABhYL/QACAAAo5WBAKcAsQEAARAQABgAGFgv9AAIAACjlYEA+gCxAQABEBAAGAAYWC/0AAgAAKOVgQFNALEBAAEQEAAYABhYL/QACAAAo5WBAaEAsQEAARAQABgAGFgv9AAIAACjlYEB9ACxAQABEBAAGAAYWC/0AAgAAKOVgQJHALEBAAEQEBRgAGFgv9AAIAAAo5WBApsAsQEAARAQABgAGFgv9AAIAACjlYEC7gCxAQABEBAAGAAYWC/0AAgAAKOVgQNBALEBAAEQEAAYABhYL/QACAAAo5WBA5UAsQEAARAQABgAGFgv9AAIAACjlYED6ACxAQABEBAAGAAYWC/0AAgAAB9DtnVBAeeCBDujlYEAAACxAQABEBAAGAAYWC/0AAgAAKOVgQBUALEBAAEQEAAYABhYL/QACAAAo5WBAKcAsQEAARAQABgAGFgv9AAIAACjlYEA+gCxAQABEBAAGAAYWC/0AAgAAKOVgQFOALEBAAEQEAAYABhYL/QACAAAo5WBAaEAsQEAARAQFGAAYWC/0AAgAACjlYEB9ACxAQABEBAAGAAYWC/0AAgAAKOVgQJIALEBAAEQEAAYABhYL/QACAAAo5WBApsAsQEAARAQABgAGFgv9AAIAACjlYEC7gCxAQABEBAAGAAYWC/0AAgAAKOVgQNCALEBAAEQEAAYABhYL/QACAAA",
  "base64",
);

/** Fulfill video requests matching `pattern` with a tiny deterministic playable WebM stream until `releaseRequests`. */
export const serveSyntheticVideo: BrowserCommand<[pattern: string]> = async (context, pattern) => {
  refusals.push(pattern);
  await context.page.route(pattern, route =>
    route.fulfill({
      status: 200,
      contentType: "video/webm",
      headers: { "Cache-Control": "no-store" },
      body: SYNTHETIC_VIDEO_BYTES,
    }),
  );
};

/** Emulate the browser's `prefers-reduced-motion` media feature in real Chromium. */
export const setReducedMotion: BrowserCommand<[mode: "reduce" | "no-preference"]> = async (context, mode) => {
  await context.page.emulateMedia({ reducedMotion: mode });
};

/**
 * Let every held request through, and hold, refuse or collect none from now on.
 *
 * The held ones go on before their routes are taken away, since Playwright
 * answers for a route still waiting when its pattern is removed.
 */
export const releaseRequests: BrowserCommand<[]> = async context => {
  for (const [pattern, hold] of holds) {
    await pass(hold);
    await context.page.unroute(pattern);
  }
  holds.clear();
  for (const pattern of refusals.splice(0)) await context.page.unroute(pattern);
  attemptCounts.clear();
  collected.splice(0);
};

declare module "vitest/browser" {
  interface BrowserCommands {
    touchTap: (x: number, y: number) => Promise<void>;
    pointerSwipe: (x: number, y: number, toX: number, toY: number) => Promise<void>;
    pointerSwipeToBear: (x: number, y: number, stepDelayMs?: number) => Promise<void>;
    touchDrag: (x: number, y: number, toX: number, toY: number) => Promise<void>;
    touchDragToBear: (x: number, y: number, stepDelayMs?: number) => Promise<void>;
    touchDragCancel: (x: number, y: number, toX: number, toY: number) => Promise<void>;
    holdRequests: (pattern: string) => Promise<void>;
    passRequests: (pattern: string) => Promise<void>;
    refuseRequests: (pattern: string) => Promise<void>;
    failRequestsCount: (pattern: string, failures: number, status?: number) => Promise<void>;
    requestAttempts: (pattern: string) => Promise<number>;
    collectRequests: (pattern: string) => Promise<void>;
    collectedRequests: () => Promise<string[]>;
    serveSyntheticVideo: (pattern: string) => Promise<void>;
    setReducedMotion: (mode: "reduce" | "no-preference") => Promise<void>;
    releaseRequests: () => Promise<void>;
  }
}
