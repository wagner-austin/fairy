/** Inspect the built 3D study at both actual display sizes, with real touch input. */
import assert from "node:assert/strict";
import { once } from "node:events";
import { readFileSync, readdirSync, mkdirSync } from "node:fs";
import { createServer } from "node:http";
import { chromium } from "playwright";

const files = new Map<string, Buffer>();
for (const name of ["trial.html", "trial.js", "plate.png", "character.png"]) files.set(`/${name}`, readFileSync(`dist/${name}`));
for (const name of readdirSync("dist/rose3d")) files.set(`/rose3d/${name}`, readFileSync(`dist/rose3d/${name}`));
const requests = new Set<string>();
const server = createServer((request, response) => {
  const path = request.url ?? "/";
  requests.add(path);
  const bytes = files.get(path);
  if (bytes === undefined) { response.writeHead(404).end(); return; }
  const mime = path.endsWith(".js") ? "text/javascript" : path.endsWith(".html") ? "text/html" : path.endsWith(".png") ? "image/png" : "model/gltf-binary";
  response.writeHead(200, { "content-type": mime }).end(bytes);
});
server.listen(0, "127.0.0.1");
await once(server, "listening");
const address = server.address();
assert(address !== null && typeof address !== "string");
const browser = await chromium.launch({ args: ["--use-angle=swiftshader", "--enable-unsafe-swiftshader"] });
mkdirSync(".check-results/trial", { recursive: true });
try {
  for (const viewport of [{ width: 1600, height: 720 }, { width: 824, height: 384 }]) {
    const page = await browser.newPage({ viewport, hasTouch: true });
    const errors: string[] = [];
    page.on("pageerror", (error) => errors.push(error.message));
    await page.clock.install({ time: new Date(0) });
    await page.clock.pauseAt(new Date(0));
    await page.goto(`http://127.0.0.1:${String(address.port)}/trial.html`);
    await page.waitForFunction(() => document.querySelector("output")?.textContent?.startsWith("Tap the floor"));
    await page.clock.fastForward(100);
    const scale = viewport.width / 1600;
    const top = (viewport.height - 720 * scale) / 2;
    const bounds = await page.locator("canvas").boundingBox();
    assert(bounds !== null);
    assert(Math.abs(bounds.width - viewport.width) < 0.1);
    assert(Math.abs(bounds.height - 720 * scale) < 0.1);
    const prefix = `.check-results/trial/${String(viewport.width)}`;
    await page.screenshot({ path: `${prefix}-idle.png` });
    for (let frame = 1; frame <= 180; frame += 1) {
      await page.clock.fastForward(100);
      if (frame === 9) await page.screenshot({ path: `${prefix}-attention.png` });
      if ([36, 113, 127, 146, 166, 180].includes(frame)) await page.screenshot({ path: `${prefix}-autonomy-${String(frame)}.png` });
    }
    await page.touchscreen.tap(1100 * scale, top + 610 * scale);
    for (let frame = 1; frame <= 40; frame += 1) {
      await page.clock.fastForward(100);
      if ([3, 10, 20, 40].includes(frame)) await page.screenshot({ path: `${prefix}-walk-${String(frame)}.png` });
    }
    await page.touchscreen.tap(1100 * scale, top + 450 * scale);
    await page.clock.fastForward(500);
    await page.screenshot({ path: `${prefix}-reaction.png` });
    await page.getByRole("button", { name: "Garden outfit" }).tap();
    await page.clock.fastForward(100);
    await page.screenshot({ path: `${prefix}-garden.png` });
    await page.clock.fastForward(2000);
    await page.screenshot({ path: `${prefix}-settled.png` });
    await page.getByRole("button", { name: "Home outfit" }).tap();
    await page.clock.fastForward(100);
    await page.touchscreen.tap(520 * scale, top + 610 * scale);
    for (let frame = 1; frame <= 100; frame += 1) {
      if (frame === 18) await page.touchscreen.tap(1280 * scale, top + 610 * scale);
      await page.clock.fastForward(50);
      if ([3, 12, 24, 42, 75, 100].includes(frame)) await page.screenshot({ path: `${prefix}-redirect-${String(frame)}.png` });
    }
    await page.touchscreen.tap(450 * scale, top + 610 * scale);
    await page.clock.fastForward(100);
    await page.touchscreen.tap(450 * scale, top + 610 * scale);
    for (let frame = 1; frame <= 80; frame += 1) {
      if (frame === 24) await page.getByRole("button", { name: "Garden outfit" }).tap();
      await page.clock.fastForward(50);
      if ([3, 8, 14, 20, 28, 36, 48, 64, 80].includes(frame)) await page.screenshot({ path: `${prefix}-run-${String(frame)}.png` });
    }
    assert.deepEqual(errors, []);
    await page.close();
  }
  for (const asset of ["head.glb", "hair.glb", "home.glb", "garden.glb", "motions.glb", "home-fabric.png", "foliage.png"]) assert(requests.has(`/rose3d/${asset}`));
  console.log("Built 3D study loaded all seven model/texture assets, handled real touch, running, reversed destinations and outfit switching at 1600x720 and 824x384; sixty screenshots saved, no page errors.");
} finally {
  await browser.close();
  server.close();
  await once(server, "close");
}
