/** Real built-page review, with timed poses and a non-restarting tap sequence. */
import assert from "node:assert/strict";
import { once } from "node:events";
import { readFileSync, readdirSync, mkdirSync } from "node:fs";
import { createServer } from "node:http";
import { chromium } from "playwright";
import type { Browser, Page } from "playwright";

async function body(page: Page): Promise<number[]> {
  return page.locator("canvas").evaluate(canvas => {
    if (!(canvas instanceof HTMLCanvasElement)) throw new Error("Expected scene canvas");
    const c = canvas.getContext("2d");
    if (c === null) throw new Error("Expected rendered scene context");
    return Array.from(c.getImageData(450, 740, 400, 240).data);
  });
}

async function greet(page: Page): Promise<void> {
  for (let elapsed = 0; elapsed < 2000; elapsed += 100) {
    if (await page.locator("canvas").getAttribute("data-moment") === "hello") return;
    await page.clock.fastForward(100);
  }
  assert.fail("A real tap must reach the greeting within two seconds");
}

async function verifyWeatherAndHandoff(browser: Browser, url: string, viewport: { width: number; height: number }): Promise<void> {
  const page = await browser.newPage({ viewport, hasTouch: true });
  try {
    await page.clock.install({ time: new Date(0) }); await page.clock.pauseAt(new Date(0));
    await page.goto(url); await page.waitForFunction(() => document.querySelector("canvas")?.width === 1080);
    const region = async (x: number, y: number, width: number, height: number): Promise<number[]> => page.locator("canvas").evaluate((canvas, box) => {
      if (!(canvas instanceof HTMLCanvasElement)) throw new Error("Expected scene canvas");
      const c = canvas.getContext("2d"); if (c === null) throw new Error("Expected rendered canvas");
      return Array.from(c.getImageData(box.x, box.y, box.width, box.height).data);
    }, { x, y, width, height });
    await page.clock.runFor(32);
    const sky = await region(0, 0, 1080, 160); await page.clock.runFor(64);
    const wetSky = await region(0, 0, 1080, 160);
    let lighter = 0; let darker = 0;
    wetSky.forEach((value, i) => {
      const before = sky[i]; if (before === undefined) throw new Error("Missing sky pixel");
      if (i % 4 === 0 && value - before > 10) lighter += 1;
      if (i % 4 === 0 && before - value > 10) darker += 1;
    });
    assert(lighter > 100 && darker > 100, "Exported page must show moving rain above the mushroom");
    await page.locator("canvas").tap({ position: { x: 30, y: 30 } });
    let previous: number[] = []; let previousFrame = ""; let measured = false;
    for (let i = 0; i < 55; i += 1) {
      await page.clock.runFor(16);
      const frame = await page.locator("canvas").getAttribute("data-frame");
      const pixels = await region(650, 635, 100, 80);
      if (frame === "6" && previousFrame === "5") {
        // Within the opaque face/hair, a 16 ms last step should be a small
        // continuation. The old asset switch changed channels by over 50.
        const peak = pixels.reduce((max, value, index) => Math.max(max, Math.abs(value - (previous[index] ?? 0))), 0);
        assert(peak <= 18, `Exported final head jump: ${String(peak)}/255`); measured = true;
      }
      previous = pixels; previousFrame = frame ?? "";
    }
    assert(measured, "Observe the actual frame-five to frame-six transition");
    await page.screenshot({ path: `.check-results/storybook/${String(viewport.width)}-rain-handoff.png` });
    console.log(`STORYBOOK WEATHER/HANDOFF ${String(viewport.width)}: visible rain and a continuous final turn`);
  } finally { await page.close(); }
}

async function verifyTapBody(browser: Browser, url: string, viewport: { width: number; height: number }): Promise<void> {
  const away = await browser.newPage({ viewport, hasTouch: true });
  const tapped = await browser.newPage({ viewport, hasTouch: true });
  try {
    for (const page of [away, tapped]) {
      await page.clock.install({ time: new Date(0) }); await page.clock.pauseAt(new Date(0));
      await page.goto(url);
      await page.waitForFunction(() => document.querySelector("canvas")?.width === 1080);
    }
    await tapped.locator("canvas").tap({ position: { x: 30, y: 30 } });
    for (let i = 0; i < 10; i += 1) {
      await away.clock.fastForward(100); await tapped.clock.fastForward(100);
      // Both runs have the same breathing and room lighting. Observe the
      // actual turn and arrival at greeting in the exported bundle.
      const expected = await body(away); const actual = await body(tapped);
      assert.equal(actual.every((value, index) => value === expected[index]), true,
        `Tap moved the rendered seated body at step ${String(i)} / width ${String(viewport.width)}`);
    }
    assert.equal(await away.locator("canvas").getAttribute("data-moment"), "away");
    assert.equal(await tapped.locator("canvas").getAttribute("data-moment"), "hello");
    await away.screenshot({ path: `.check-results/storybook/${String(viewport.width)}-body-away.png` });
    await tapped.screenshot({ path: `.check-results/storybook/${String(viewport.width)}-body-hello.png` });
    console.log(`STORYBOOK BODY ${String(viewport.width)}: 10 actual tap frames keep the seated body unchanged`);
  } finally { await away.close(); await tapped.close(); }
}

const files = new Map<string, Buffer>();
for (const name of ["storybook.html", "storybook.js"]) files.set(`/${name}`, readFileSync(`dist/${name}`));
for (const name of readdirSync("dist/storybook")) files.set(`/storybook/${name}`, readFileSync(`dist/storybook/${name}`));
const server = createServer((request, response) => {
  const path = request.url ?? "/";
  const bytes = files.get(path);
  if (bytes === undefined) { response.writeHead(404).end(); return; }
  const mime = path.endsWith(".js") ? "text/javascript" : path.endsWith(".html") ? "text/html" : "image/png";
  response.writeHead(200, { "content-type": mime }).end(bytes);
});
server.listen(0, "127.0.0.1");
await once(server, "listening");
const address = server.address();
assert(address !== null && typeof address !== "string");
const browser = await chromium.launch({ args: ["--use-angle=swiftshader", "--enable-unsafe-swiftshader"] });
mkdirSync(".check-results/storybook", { recursive: true });
try {
  for (const viewport of [{ width: 412, height: 850 }, { width: 1600, height: 720 }]) {
    await verifyWeatherAndHandoff(browser, `http://127.0.0.1:${String(address.port)}/storybook.html`, viewport);
    await verifyTapBody(browser, `http://127.0.0.1:${String(address.port)}/storybook.html`, viewport);
    const page = await browser.newPage({ viewport, hasTouch: true });
    const errors: string[] = [];
    page.on("pageerror", error => errors.push(error.message));
    await page.clock.install({ time: new Date(0) });
    await page.clock.pauseAt(new Date(0));
    await page.goto(`http://127.0.0.1:${String(address.port)}/storybook.html`);
    await page.waitForFunction(() => document.querySelector("canvas")?.width === 1080);
    for (const selector of ["canvas", "button"]) {
      const feedback = await page.locator(selector).evaluate(element => {
        const style = getComputedStyle(element);
        return { tint: style.getPropertyValue("-webkit-tap-highlight-color"), select: style.userSelect };
      });
      assert.deepEqual(feedback, { tint: "rgba(0, 0, 0, 0)", select: "none" });
    }
    await page.keyboard.press("Tab");
    assert.equal(await page.locator("button").evaluate(element => element.matches(":focus-visible") && Number.parseFloat(getComputedStyle(element).outlineWidth) >= 2), true);
    const prefix = `.check-results/storybook/${String(viewport.width)}`;
    for (let i = 0; i < 120; i += 1) {
      await page.clock.fastForward(100);
      if ([0, 37, 40, 44, 60, 75, 95, 119].includes(i)) await page.screenshot({ path: `${prefix}-${String(i)}.png` });
    }
    await page.locator("button").tap();
    await greet(page);
    assert.equal(await page.locator("canvas").getAttribute("data-moment"), "hello");
    for (let tap = 0; tap < 7; tap += 1) { await page.locator("button").tap(); await page.clock.fastForward(100); }
    assert.equal(await page.locator("canvas").getAttribute("data-moment"), "hello");
    await page.screenshot({ path: `${prefix}-touch.png` });
    for (let i = 0; i < 13; i += 1) await page.clock.fastForward(100);
    assert.equal(await page.locator("canvas").getAttribute("data-moment"), "away");
    await page.locator("canvas").tap({ position: { x: 30, y: 30 } });
    await greet(page);
    assert.equal(await page.locator("canvas").getAttribute("data-moment"), "hello");
    assert.deepEqual(errors, []);
    console.log(`STORYBOOK ${String(viewport.width)}: painted poses and real touch; no page errors`);
    await page.close();
  }
} finally { await browser.close(); server.close(); }
