/**
 * Real input for the browser tests, run in Node through Playwright.
 *
 * A tap reaches the page through the browser's own touch pipeline, as a
 * finger on the touchscreen or the S23 does, so PixiJS's event system sees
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

/** The requests `holdRequests` is keeping from the network, each waiting to be let through. */
const held: (() => Promise<void>)[] = [];

/** Whether a request `holdRequests` matches is kept, or let straight through. */
let holding = false;

/** The patterns the page's requests are being held or refused by. */
const routed: string[] = [];

/** Keep every request matching a glob from the network, as a slow connection does, until `releaseRequests`. */
export const holdRequests: BrowserCommand<[pattern: string]> = async (context, pattern) => {
  routed.push(pattern);
  holding = true;
  await context.page.route(pattern, async route => {
    if (holding) held.push(() => route.continue());
    else await route.continue();
  });
};

/** Answer every request matching a glob with 404, as a server that has lost the file does, until `releaseRequests`. */
export const refuseRequests: BrowserCommand<[pattern: string]> = async (context, pattern) => {
  routed.push(pattern);
  await context.page.route(pattern, route => route.fulfill({ status: 404 }));
};

/**
 * Let the held requests through, and hold or refuse none from now on.
 *
 * The held ones go on before the routes are taken away, since Playwright
 * answers for a route still waiting when its pattern is removed.
 */
export const releaseRequests: BrowserCommand<[]> = async context => {
  holding = false;
  await Promise.all(held.splice(0).map(go => go()));
  for (const pattern of routed.splice(0)) await context.page.unroute(pattern);
};

declare module "vitest/browser" {
  interface BrowserCommands {
    touchTap: (x: number, y: number) => Promise<void>;
    holdRequests: (pattern: string) => Promise<void>;
    refuseRequests: (pattern: string) => Promise<void>;
    releaseRequests: () => Promise<void>;
  }
}
