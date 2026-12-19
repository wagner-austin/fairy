/**
 * Shared browser image loader with bounded retry and short backoff.
 *
 * Kept dependency-free so both the bear clearing bundle (`bear.js`) and the
 * standalone balloon bundle (`balloons.js`) share one retry owner without
 * coupling either bundle to the other's manifest or scene code.
 */

/** Fetch priority hint applied to each queued image request. */
export type ImagePriority = "high" | "low";

/** Backoff delays in milliseconds between retries (3 retries = 4 total attempts, 1.45 s max wait). */
export const IMAGE_RETRY_DELAYS_MS: readonly number[] = [150, 400, 900];

function waitMs(ms: number): Promise<void> {
  return new Promise(resolve => { setTimeout(resolve, ms); });
}

async function loadImageOnce(url: string, priority: ImagePriority): Promise<HTMLImageElement> {
  const image = new Image();
  image.fetchPriority = priority;
  await new Promise<void>((resolve, reject) => {
    image.onload = (): void => { resolve(); };
    image.onerror = (): void => { reject(new Error(url)); };
    image.src = url;
  });
  await image.decode();
  return image;
}

/**
 * Load and decode one image URL with bounded retries on transient load or decode failure.
 *
 * Each retry constructs a fresh `HTMLImageElement` for the exact same `url`
 * so Cloudflare edge cache keys and `?v=` version validation stay intact.
 *
 * @param url - Image address to fetch and decode.
 * @param priority - Browser fetch priority hint.
 * @param formatError - Produces the final error message once every attempt fails.
 * @returns The decoded image element.
 */
export async function loadImageWithRetry(
  url: string,
  priority: ImagePriority,
  formatError: (failedUrl: string) => string,
): Promise<HTMLImageElement> {
  for (let attempt = 0; ; attempt += 1) {
    try {
      return await loadImageOnce(url, priority);
    } catch (lastError) {
      const delay = IMAGE_RETRY_DELAYS_MS[attempt];
      if (delay === undefined) {
        throw new Error(formatError(url), { cause: lastError });
      }
      await waitMs(delay);
    }
  }
}
