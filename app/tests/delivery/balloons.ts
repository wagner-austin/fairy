import assert from "node:assert/strict";
import { once } from "node:events";
import { readFileSync, readdirSync, mkdirSync } from "node:fs";
import { createServer } from "node:http";
import { chromium } from "playwright";
import type { Page } from "playwright";

const files = new Map<string, Buffer>();
for (const name of ["balloons.html", "balloons.js", "balloons/sprites.json"])
  files.set(`/${name}`, readFileSync(`dist-balloons/${name}`));
for (const name of readdirSync("dist-balloons/balloons/sprites")) {
  assert(/^\d{2}_[A-Z]+\.png$/.test(name));
  files.set(`/balloons/sprites/${name}`, readFileSync(`dist-balloons/balloons/sprites/${name}`));
}
const requested = new Set<string>();
const server = createServer((request, response) => {
  const path = request.url ?? "/";
  requested.add(path);
  const bytes = files.get(path);
  if (bytes === undefined) { response.writeHead(404).end(); return; }
  const mime = path.endsWith(".js") ? "text/javascript" : path.endsWith(".html") ? "text/html"
    : path.endsWith(".json") ? "application/json" : "image/png";
  response.writeHead(200, { "content-type": mime }).end(bytes);
});
server.listen(0, "127.0.0.1");
await once(server, "listening");
const address = server.address();
assert(address !== null && typeof address !== "string");
const url = `http://127.0.0.1:${String(address.port)}/balloons.html`;
const browser = await chromium.launch();
mkdirSync(".check-results/balloons", { recursive: true });

async function pixels(page: Page): Promise<number[]> {
  return page.locator("canvas").evaluate(canvas => {
    assertCanvas(canvas);
    function assertCanvas(node: Element): asserts node is HTMLCanvasElement {
      if (!(node instanceof HTMLCanvasElement)) throw new Error("Missing canvas");
    }
    const context = canvas.getContext("2d");
    if (context === null) throw new Error("Missing context");
    return [...context.getImageData(0, 0, canvas.width, canvas.height).data];
  });
}

try {
  for (const viewport of [{ width: 384, height: 824 }, { width: 824, height: 384 }]) {
    const page = await browser.newPage({ viewport, hasTouch: true, deviceScaleFactor: 2 });
    const errors: string[] = [];
    page.on("pageerror", error => errors.push(error.message));
    page.on("requestfailed", request => errors.push(request.url()));
    await page.clock.install({ time: new Date(0) });
    await page.clock.pauseAt(new Date(0));
    await page.goto(url);
    await page.locator('canvas[data-ready="true"]').waitFor();
    const box = await page.locator("canvas").boundingBox();
    assert(box !== null && box.width === box.height && box.width === 384);
    const initial = await pixels(page);
    assert(initial.some((value, index) => index % 4 === 3 && value === 255), "No opaque letters rendered");
    await page.screenshot({ path: `.check-results/balloons/${String(viewport.width)}-home.png` });
    await page.touchscreen.tap(box.x + box.width * 0.26, box.y + box.height * 0.30);
    assert.equal(await page.locator("output").isVisible(), false);
    await page.clock.runFor(500);
    const touched = await pixels(page);
    assert(touched.filter((value, index) => value !== initial[index]).length > 1000, "Touch did not move the rendered letters");
    await page.mouse.move(box.x + box.width * 0.1, box.y + box.height * 0.38);
    await page.mouse.down();
    await page.mouse.move(box.x + box.width * 0.9, box.y + box.height * 0.38, { steps: 12 });
    await page.mouse.up();
    await page.screenshot({ path: `.check-results/balloons/${String(viewport.width)}-swiped.png` });
    await page.clock.runFor(20000);
    const returned = await pixels(page);
    const differences = returned.filter((value, index) => Math.abs(value - (initial[index] ?? 0)) > 8).length;
    assert(differences / initial.length < 0.005, `Letters failed to settle: ${String(differences)} changed channels`);
    await page.screenshot({ path: `.check-results/balloons/${String(viewport.width)}-returned.png` });
    assert.deepEqual(errors, []);
    await page.close();
  }
  for (const path of files.keys()) assert(requested.has(path), `Asset never requested: ${path}`);
  for (const path of requested) assert(files.has(path) || path === "/favicon.ico", `Unexpected request: ${path}`);
  console.log(`BALLOONS: ${String(files.size)} compiled files, portrait/landscape native touch and sweep, return within 0.5% pixel-channel tolerance, six screenshots, zero page/network errors.`);
} finally {
  await browser.close();
  server.close();
  await once(server, "close");
}
