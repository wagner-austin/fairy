import { playwright } from "@vitest/browser-playwright";
import { defineConfig } from "vitest/config";

import { collectRequests, collectedRequests, failRequestsCount, holdRequests, passRequests, pointerSwipe, pointerSwipeToBear, refuseRequests, releaseRequests, requestAttempts, serveSyntheticVideo, setReducedMotion, touchDrag, touchDragCancel, touchDragToBear, touchTap } from "./tests/browser/commands.js";

/**
 * Two test projects, one coverage report, and nothing excluded from it.
 *
 * - `node`: the stage fit, bear manifest, layout, director, entry cadence,
 *   provenance and telemetry report — pure functions with no browser.
 * - `browser`: the clearing canvas, real bear sprites, staged loading, error
 *   handling and real touch interactions in headless Chromium via Playwright.
 *   `static/` is served at the root, as moonstone serves it.
 *
 * Coverage is merged across both and held at 100% for every file under `src`.
 */
export default defineConfig({
  publicDir: "static",
  test: {
    coverage: {
      provider: "v8",
      include: ["src/**/*.ts"],
      thresholds: {
        statements: 100,
        branches: 100,
        functions: 100,
        lines: 100,
      },
    },
    projects: [
      {
        extends: true,
        test: {
          name: "node",
          include: ["tests/*.test.ts"],
          environment: "node",
        },
      },
      {
        extends: true,
        test: {
          name: "browser",
          include: ["tests/browser/*.test.ts"],
          fileParallelism: false,
          browser: {
            enabled: true,
            viewport: { width: 824, height: 384 },
            provider: playwright({
              contextOptions: { hasTouch: true },
            }),
            headless: true,
            instances: [{ browser: "chromium" }],
            commands: { touchTap, pointerSwipe, pointerSwipeToBear, touchDrag, touchDragToBear, touchDragCancel, holdRequests, passRequests, refuseRequests, failRequestsCount, requestAttempts, collectRequests, collectedRequests, serveSyntheticVideo, setReducedMotion, releaseRequests },
          },
        },
      },
    ],
  },
});
