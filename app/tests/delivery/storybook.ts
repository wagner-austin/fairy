/** Real built-page review, with timed poses and a non-restarting tap sequence. */
import assert from "node:assert/strict";
import { once } from "node:events";
import { readFileSync, readdirSync, mkdirSync } from "node:fs";
import { createServer } from "node:http";
import { chromium } from "playwright";
import type { Browser, Page } from "playwright";

async function seekEnvironment(page: Page, seconds: number): Promise<void> {
  await page.locator("video").evaluate(async (video, time) => {
    if (!(video instanceof HTMLVideoElement)) throw new Error("Expected environment video");
    video.pause();
    const target = Math.round(Math.floor(time * 24) * 1000 / 24) / 1000;
    if (Number(video.dataset.frameTime) === target && video.currentTime === time) return;
    await new Promise<void>(resolve => {
      if (Number(video.dataset.frameTime) === target) video.addEventListener("seeked", () => resolve(), { once: true });
      else {
        const presented = (_now: number, metadata: VideoFrameCallbackMetadata): void => {
          if (Math.abs(metadata.mediaTime - target) < 0.001) resolve();
          else video.requestVideoFrameCallback(presented);
        };
        video.requestVideoFrameCallback(presented);
      }
      video.currentTime = time;
    });
    if (Math.abs(video.currentTime - time) > 0.001) throw new Error("Media server did not deliver the requested seek position");
  }, seconds);
}

async function verifyLoading(browser: Browser, url: string): Promise<void> {
  const page = await browser.newPage({ viewport: { width: 412, height: 850 } });
  let resume: () => void = () => { throw new Error("Media delay not initialized"); };
  const delayed = new Promise<void>(resolve => { resume = resolve; });
  await page.route("**/environment.webm", async route => { await delayed; await route.continue(); });
  try {
    await page.goto(url, { waitUntil: "domcontentloaded" });
    assert.equal(await page.locator(".poster").count(), 1, "Show the scene while media is still loading");
    await page.locator(".poster").evaluate(async image => {
      if (!(image instanceof HTMLImageElement)) throw new Error("Expected loading poster");
      await image.decode();
    });
    assert.equal(await page.locator("button").isDisabled(), true);
    assert.equal(await page.locator("output").textContent(), "Opening the glade…");
    await page.screenshot({ path: ".check-results/storybook/412-loading.png" });
    resume();
    await page.waitForFunction(() => document.querySelector("output")?.textContent === "Tap to catch her attention");
    assert.equal(await page.locator("button").isEnabled(), true);
    const media = await page.locator("video").evaluate(video => {
      if (!(video instanceof HTMLVideoElement)) throw new Error("Expected environment video");
      return { time: video.currentTime, paused: video.paused };
    });
    assert.equal(media.paused, false);
    await page.waitForFunction(time => {
      const video = document.querySelector("video"); return video !== null && video.currentTime > time + 0.2;
    }, media.time);
    const images = await page.evaluate(() => performance.getEntriesByType("resource").filter(entry => entry.name.endsWith(".png") || entry.name.endsWith(".webp")).map(entry => entry.name));
    assert.equal(images.length, 3, "Only the small poster and two character sheets are loaded");
    assert(images.every(name => name.endsWith(".webp")), "No large PNG startup downloads");
    assert(readFileSync("dist/storybook/poster.webp").length < 100_000, "Initial scene preview stays below 100 KB");
    const sheets = readFileSync("dist/storybook/expressions.webp").length + readFileSync("dist/storybook/turns-v2.webp").length;
    assert(sheets < 3_000_000, "Lossless character sheets stay below 3 MB combined");
    console.log(`STORYBOOK LOADING: visible before delayed media; ${String(sheets)} sheet bytes; real video playback advances`);
  } finally { resume(); await page.close(); }
}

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
    await page.goto(url); await page.waitForFunction(() => document.querySelector("canvas")?.width === 1080 && document.querySelector("button")?.disabled === false);
    await seekEnvironment(page, 0);
    const region = async (x: number, y: number, width: number, height: number): Promise<number[]> => page.locator("canvas").evaluate((canvas, box) => {
      if (!(canvas instanceof HTMLCanvasElement)) throw new Error("Expected scene canvas");
      const c = canvas.getContext("2d"); if (c === null) throw new Error("Expected rendered canvas");
      return Array.from(c.getImageData(box.x, box.y, box.width, box.height).data);
    }, { x, y, width, height });
    await page.clock.runFor(32);
    const sky = await region(0, 0, 1080, 160);
    await seekEnvironment(page, 0.08); await page.clock.runFor(64);
    const wetSky = await region(0, 0, 1080, 160);
    let lighter = 0; let darker = 0;
    wetSky.forEach((value, i) => {
      const before = sky[i]; if (before === undefined) throw new Error("Missing sky pixel");
      if (i % 4 === 0 && value - before > 10) lighter += 1;
      if (i % 4 === 0 && before - value > 10) darker += 1;
    });
    assert(lighter > 100 && darker > 100, `Exported page must show moving rain above the mushroom (${String(lighter)} lighter, ${String(darker)} darker pixels)`);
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
      await page.waitForFunction(() => document.querySelector("canvas")?.width === 1080 && document.querySelector("button")?.disabled === false);
      await seekEnvironment(page, 0);
    }
    await tapped.locator("canvas").tap({ position: { x: 30, y: 30 } });
    for (let i = 0; i < 10; i += 1) {
      await away.clock.fastForward(100); await tapped.clock.fastForward(100);
      // Both runs have the same breathing and room lighting. Observe the
      // actual turn and arrival at greeting in the exported bundle.
      const expected = await body(away); const actual = await body(tapped);
      if (!actual.every((value, index) => value === expected[index])) {
        console.log("DIFFERENCES", actual.flatMap((value, index) => value === expected[index] ? [] : [{
          x: 450 + Math.floor(index / 4) % 400, y: 740 + Math.floor(index / 1600),
          channel: index % 4, value, expected: expected[index],
        }]).slice(0, 12));
        for (const page of [away, tapped]) console.log("FRAME", await page.evaluate(() => ({
          now: performance.now(), data: { ...document.querySelector("canvas")?.dataset },
          media: document.querySelector("video")?.currentTime,
          captured: document.querySelector("video")?.dataset.frameTime,
          output: document.querySelector("output")?.textContent,
        })));
      }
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
  const mime = path.endsWith(".js") ? "text/javascript" : path.endsWith(".html") ? "text/html" : path.endsWith(".webm") ? "video/webm" : path.endsWith(".webp") ? "image/webp" : "image/png";
  if (request.headers.range !== undefined) {
    const range = /^bytes=(\d+)-(\d*)$/.exec(request.headers.range);
    if (range === null) { response.writeHead(416).end(); return; }
    const start = Number(range[1]);
    const end = range[2] === "" ? bytes.length - 1 : Math.min(Number(range[2]), bytes.length - 1);
    if (!Number.isSafeInteger(start) || !Number.isSafeInteger(end) || start > end) { response.writeHead(416).end(); return; }
    response.writeHead(206, { "content-type": mime, "accept-ranges": "bytes", "content-range": `bytes ${String(start)}-${String(end)}/${String(bytes.length)}`, "content-length": end - start + 1 }).end(bytes.subarray(start, end + 1));
    return;
  }
  response.writeHead(200, { "content-type": mime, "accept-ranges": "bytes", "content-length": bytes.length }).end(bytes);
});
server.listen(0, "127.0.0.1");
await once(server, "listening");
const address = server.address();
assert(address !== null && typeof address !== "string");
const browser = await chromium.launch({ args: ["--use-angle=swiftshader", "--enable-unsafe-swiftshader"] });
mkdirSync(".check-results/storybook", { recursive: true });
try {
  await verifyLoading(browser, `http://127.0.0.1:${String(address.port)}/storybook.html`);
  for (const viewport of [{ width: 412, height: 850 }, { width: 1600, height: 720 }]) {
    await verifyWeatherAndHandoff(browser, `http://127.0.0.1:${String(address.port)}/storybook.html`, viewport);
    await verifyTapBody(browser, `http://127.0.0.1:${String(address.port)}/storybook.html`, viewport);
    const page = await browser.newPage({ viewport, hasTouch: true });
    const errors: string[] = [];
    page.on("pageerror", error => errors.push(error.message));
    await page.clock.install({ time: new Date(0) });
    await page.clock.pauseAt(new Date(0));
    await page.goto(`http://127.0.0.1:${String(address.port)}/storybook.html`);
    await page.waitForFunction(() => document.querySelector("canvas")?.width === 1080 && document.querySelector("button")?.disabled === false);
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
