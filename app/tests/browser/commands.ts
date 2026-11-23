/**
 * Real input for the browser tests, run in Node through Playwright.
 *
 * A tap reaches the page through the browser's own touch pipeline, as a
 * finger on the touchscreen or the S23 does, so PixiJS's event system sees
 * exactly the events it will see on the device; a PointerEvent dispatched
 * from inside the page is not that. Tests run inside Vitest's iframe, so a
 * point is given in the iframe's CSS pixels and shifted by the iframe's place
 * in the page. The same approach as idle's tests/browser/browser-commands.ts.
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

declare module "vitest/browser" {
  interface BrowserCommands {
    touchTap: (x: number, y: number) => Promise<void>;
  }
}
