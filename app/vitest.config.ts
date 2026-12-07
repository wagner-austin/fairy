import { playwright } from "@vitest/browser-playwright";
import { defineConfig } from "vitest/config";

import { collectRequests, collectedRequests, holdRequests, passRequests, refuseRequests, releaseRequests, touchTap } from "./tests/browser/commands.js";

/**
 * Two test projects, one coverage report, and nothing excluded from it.
 *
 * - `node`: the stage's fit and the puppet's motion, pure functions with no
 *   browser in them.
 * - `browser`: the canvas, the plate, the puppet's pieces and real taps, in
 *   headless Chromium through Playwright, drawing WebGL with SwiftShader as
 *   coax-drone's site checks do, since a mock of WebGL or of the pointer
 *   would assert nothing. `static/` is served at the root, as moonstone
 *   serves it, so the page loads the real plate.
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
              launchOptions: { args: ["--use-angle=swiftshader", "--enable-unsafe-swiftshader"] },
            }),
            headless: true,
            instances: [{ browser: "chromium" }],
            commands: { touchTap, holdRequests, passRequests, refuseRequests, collectRequests, collectedRequests, releaseRequests },
          },
        },
      },
    ],
  },
});
