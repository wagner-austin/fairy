/** Verify and photograph the actual static build in a real browser. */
import assert from "node:assert/strict";
import { readFileSync, mkdirSync } from "node:fs";
import { createServer } from "node:http";
import { once } from "node:events";
import { chromium } from "playwright";

const files = new Map([
  ["/", { bytes: readFileSync("dist/index.html"), mime: "text/html" }],
  ["/app.js", { bytes: readFileSync("dist/app.js"), mime: "text/javascript" }],
  ["/plate.png", { bytes: readFileSync("dist/plate.png"), mime: "image/png" }],
  ["/character.png", { bytes: readFileSync("dist/character.png"), mime: "image/png" }],
  ["/manifest.webmanifest", { bytes: readFileSync("dist/manifest.webmanifest"), mime: "application/manifest+json" }],
]);
const requested = new Set<string>();
const server = createServer((request, response) => {
  const path = request.url ?? "/";
  requested.add(path);
  const file = files.get(path);
  if (file === undefined) {
    response.writeHead(404).end();
    return;
  }
  response.writeHead(200, { "content-type": file.mime }).end(file.bytes);
});
server.listen(0, "127.0.0.1");
await once(server, "listening");
const address = server.address();
assert(address !== null && typeof address !== "string");
const url = `http://127.0.0.1:${String(address.port)}`;
const browser = await chromium.launch({ args: ["--use-angle=swiftshader", "--enable-unsafe-swiftshader"] });
mkdirSync(".check-results/visual", { recursive: true });
try {
  assert.equal((await fetch(`${url}/absent`)).status, 404);
  for (const viewport of [{ width: 1600, height: 720 }, { width: 824, height: 384 }]) {
    const page = await browser.newPage({ viewport, hasTouch: true });
    const errors: string[] = [];
    page.on("pageerror", (error) => errors.push(error.message));
    await page.clock.install({ time: new Date(0) });
    await page.goto(url);
    await page.waitForSelector("canvas");
    await page.clock.pauseAt(new Date(10000));
    const canvas = await page.locator("canvas").boundingBox();
    assert.deepEqual(canvas, { x: 0, y: 0, ...viewport });
    const prefix = `.check-results/visual/${String(viewport.width)}`;
    await page.screenshot({ path: `${prefix}-idle.png` });
    const scale = viewport.width / 1600;
    const top = (viewport.height - 720 * scale) / 2;
    await page.touchscreen.tap(800 * scale, top + 450 * scale);
    await page.clock.runFor(600);
    await page.screenshot({ path: `${prefix}-wave.png` });
    await page.clock.runFor(1475);
    await page.screenshot({ path: `${prefix}-blink.png` });
    await page.touchscreen.tap(1400 * scale, top + 610 * scale);
    // The endpoint is time-based. Dispatch the next frame at arrival instead of
    // queuing 300 software-GPU renders before asking Chromium for its screenshot.
    // Intermediate motion and retarget continuity are exercised in browser tests.
    await page.clock.fastForward(5000);
    await page.screenshot({ path: `${prefix}-travel.png` });
    assert.deepEqual(errors, []);
    await page.close();
  }
  assert(requested.has("/plate.png"));
  assert(requested.has("/character.png"));
  console.log("Built page loaded both painted assets without runtime errors at 1600x720 and 824x384; eight pose/travel screenshots saved.");
} finally {
  await browser.close();
  server.close();
  await once(server, "close");
}
