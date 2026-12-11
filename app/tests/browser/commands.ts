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
import { readFile } from "node:fs/promises";
import { balloonManifest } from "../../src/balloons/manifest.js";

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

/** Exercise the browser's native captured mouse path, including moves past the canvas. */
export const pointerSwipe: BrowserCommand<[x: number, y: number, toX: number, toY: number]> = async (context, x, y, toX, toY) => {
  const from = await inPage(context, x, y);
  const to = await inPage(context, toX, toY);
  await context.page.mouse.move(from.x, from.y);
  await context.page.mouse.down();
  await context.page.mouse.move(to.x, to.y, { steps: 8 });
  await context.page.mouse.up();
};

/** Serve a malformed copy of the real studio manifest through HTTP. */
export const wrongBalloonSize: BrowserCommand<[axis: "width" | "height"]> = async (context, axis) => {
  const parsed = balloonManifest.parse(JSON.parse(await readFile(new URL("../../../assets/balloons/sprites.json", import.meta.url), "utf8")));
  const body = JSON.stringify({ ...parsed, letters: parsed.letters.map(letter => ({ ...letter, [axis]: letter[axis] + 1 })) });
  const pattern = "**/balloons/sprites.json";
  refusals.push(pattern);
  await context.page.route(pattern, route => route.fulfill({ status: 200, contentType: "application/json", body }));
};

/** The requests one glob is keeping from the network: whether they now pass, and those still waiting to. */
interface Hold { passing: boolean; readonly waiting: (() => Promise<void>)[] }

/** The globs whose requests are held, and those whose requests are answered here: refused, or collected. */
const holds = new Map<string, Hold>();
const refusals: string[] = [];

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
  await context.page.route(pattern, route => route.fulfill({ status: 404 }));
};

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
  collected.splice(0);
};

declare module "vitest/browser" {
  interface BrowserCommands {
    touchTap: (x: number, y: number) => Promise<void>;
    pointerSwipe: (x: number, y: number, toX: number, toY: number) => Promise<void>;
    wrongBalloonSize: (axis: "width" | "height") => Promise<void>;
    holdRequests: (pattern: string) => Promise<void>;
    passRequests: (pattern: string) => Promise<void>;
    refuseRequests: (pattern: string) => Promise<void>;
    collectRequests: (pattern: string) => Promise<void>;
    collectedRequests: () => Promise<string[]>;
    releaseRequests: () => Promise<void>;
  }
}
