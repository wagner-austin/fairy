/**
 * The page's entry: start the fairy in the page's #fairy element, with the
 * plate beside the page and the browser's own monotonic clock.
 */

import { startFairy } from "./app.js";

/** The element the page starts the fairy in. */
export const ROOT_ID = "fairy";

/** The home plate, served at the site's root beside the page. */
export const PLATE_URL = "/plate.png";

/**
 * Start the fairy in the document's root element.
 *
 * @param document - The page's document.
 * @returns Once she is drawing.
 * @throws Error When the page has no element with id {@link ROOT_ID}.
 */
export async function main(document: Document): Promise<void> {
  const element = document.getElementById(ROOT_ID);
  if (element === null) {
    throw new Error(`FAIRY_ROOT_MISSING: the page has no #${ROOT_ID} element`);
  }
  await startFairy({ element, plateUrl: PLATE_URL, now: () => performance.now() / 1000 });
}
