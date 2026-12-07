/** The built bear page at the touchscreen's size and the phone's: real touches, stepped time, photographs. */
import assert from "node:assert/strict";
import { once } from "node:events";
import { readFileSync, readdirSync, mkdirSync } from "node:fs";
import { createServer } from "node:http";
import { chromium } from "playwright";
import type { Page } from "playwright";

interface State { readonly clip: string; readonly facing: string; readonly x: number }

async function state(page: Page): Promise<State> {
  const data = await page.locator("canvas").evaluate(canvas => ({ ...canvas.dataset }));
  assert(data.clip !== undefined && data.facing !== undefined);
  return { clip: data.clip, facing: data.facing, x: Number(data.x) };
}

/** A real touch at a point given in stage pixels. */
async function touch(page: Page, x: number, y: number): Promise<void> {
  const box = await page.locator("canvas").boundingBox();
  assert(box !== null);
  await page.touchscreen.tap(box.x + x * box.width / 1600, box.y + y * box.height / 720);
}

/** Play display frames a tenth of a second apart until he is done, and say how many it took. */
async function until(page: Page, done: (now: State) => boolean, most: number): Promise<number> {
  for (let frames = 1; frames <= most; frames += 1) {
    await page.clock.fastForward(100);
    if (done(await state(page))) return frames;
  }
  throw new Error(`The bear was not done in ${String(most)} frames: ${JSON.stringify(await state(page))}`);
}

const files = new Map<string, Buffer>();
for (const name of ["bear.html", "bear.js"]) files.set(`/${name}`, readFileSync(`dist/${name}`));
for (const name of readdirSync("dist/bear")) files.set(`/bear/${name}`, readFileSync(`dist/bear/${name}`));
for (const name of ["mushroom.png", "rock.png", "grasses.png"]) files.set(`/storybook/${name}`, readFileSync(`dist/storybook/${name}`));
const requested = new Set<string>();
const server = createServer((request, response) => {
  const path = request.url ?? "/";
  requested.add(path);
  const bytes = files.get(path);
  if (bytes === undefined) { response.writeHead(404).end(); return; }
  const mime = path.endsWith(".js") ? "text/javascript" : path.endsWith(".html") ? "text/html" : path.endsWith(".json") ? "application/json" : path.endsWith(".webp") ? "image/webp" : "image/png";
  response.writeHead(200, { "content-type": mime }).end(bytes);
});
server.listen(0, "127.0.0.1");
await once(server, "listening");
const address = server.address();
assert(address !== null && typeof address !== "string");
const url = `http://127.0.0.1:${String(address.port)}/bear.html`;
const browser = await chromium.launch({ args: ["--use-angle=swiftshader", "--enable-unsafe-swiftshader"] });
mkdirSync(".check-results/bear", { recursive: true });
let photographs = 0;
try {
  // The touchscreen itself, and the S23 on its side: 824 x 384 CSS pixels at 3.75 device pixels each.
  for (const screen of [{ name: "panel", width: 1600, height: 720, density: 1, canvas: 1600 }, { name: "phone", width: 824, height: 384, density: 3.75, canvas: 3090 }]) {
    const page = await browser.newPage({ viewport: { width: screen.width, height: screen.height }, deviceScaleFactor: screen.density, hasTouch: true });
    const errors: string[] = [];
    page.on("pageerror", error => errors.push(error.message));
    const shoot = async (name: string): Promise<void> => { await page.screenshot({ path: `.check-results/bear/${screen.name}-${name}.png` }); photographs += 1; };
    await page.clock.install({ time: new Date(0) });
    await page.clock.pauseAt(new Date(0));
    await page.goto(url);
    await page.waitForFunction(() => document.querySelector("canvas")?.dataset.clip !== undefined);
    // The stage fills the screen's width or height, whole, and the canvas holds the pixels that screen shows it with.
    const fit = Math.min(screen.width / 1600, screen.height / 720);
    const box = await page.locator("canvas").boundingBox();
    assert(box !== null);
    assert.deepEqual([box.width, box.height].map(side => Math.round(side * 10) / 10), [Math.round(16000 * fit) / 10, Math.round(7200 * fit) / 10]);
    assert.equal(await page.locator("canvas").evaluate(canvas => canvas instanceof HTMLCanvasElement ? canvas.width : 0), screen.canvas);
    assert.equal(await page.locator(".turn").isVisible(), false);
    assert.equal(await page.locator("output").textContent(), "Tap the bear to say hello. Tap the ground and he walks there.");
    assert.deepEqual(await state(page), { clip: "idle", facing: "front", x: 620 });
    await shoot("standing");

    // A touch on his belly: he waves, whole, where he stands, and the hint goes.
    await touch(page, 620, 530);
    await until(page, now => now.clip === "wave", 3);
    assert.equal(await page.locator("output").isVisible(), false);
    for (let frame = 0; frame < 9; frame += 1) await page.clock.fastForward(100);
    assert.deepEqual(await state(page), { clip: "wave", facing: "front", x: 620 });
    await shoot("waving");
    const waved = await until(page, now => now.clip === "idle", 30);
    // 24 pictures at 12 a second: two seconds, so the rest of it is 9 to 11 more frames a tenth of a second apart.
    assert(waved >= 9 && waved <= 11, `the wave ended ${String(waved)} frames after its middle`);

    // A touch on the ground by the rock: he turns, walks, and stops under it, in front of the rock.
    await touch(page, 1150, 695);
    await until(page, now => now.clip === "walkR", 6);
    for (let frame = 0; frame < 8; frame += 1) await page.clock.fastForward(100);
    const walking = await state(page);
    assert.deepEqual([walking.clip, walking.facing, walking.x > 660], ["walkR", "right", true]);
    await shoot("walking");
    await until(page, now => now.facing === "front" && now.clip === "idle", 120);
    // A half cycle of his walk is 72 stage pixels, so he stops within 36 of the touch.
    assert((await state(page)).x > 1150 - 37 && (await state(page)).x < 1150 + 37, JSON.stringify(await state(page)));
    await shoot("by-the-rock");

    // A touch at the far left: he walks back across the clearing and stops at the end of his strip, behind the grasses.
    await touch(page, 30, 695);
    await until(page, now => now.clip === "walkL" && now.x < 900, 120);
    await shoot("walking-back");
    await until(page, now => now.facing === "front" && now.clip === "idle", 240);
    assert((await state(page)).x > 170 - 37 && (await state(page)).x < 170 + 37, JSON.stringify(await state(page)));
    await shoot("behind-the-grasses");
    await touch(page, (await state(page)).x, 520);
    await until(page, now => now.clip === "wave", 3);
    for (let frame = 0; frame < 9; frame += 1) await page.clock.fastForward(100);
    await shoot("waving-behind-the-grasses");
    assert.deepEqual(errors, []);
    await page.close();
  }

  // The phone held upright: the whole stage across the page's width, and a line asking for it to be turned.
  const upright = await browser.newPage({ viewport: { width: 412, height: 850 }, deviceScaleFactor: 3.75, hasTouch: true });
  await upright.goto(url);
  await upright.waitForFunction(() => document.querySelector("canvas")?.dataset.clip !== undefined);
  const box = await upright.locator("canvas").boundingBox();
  assert(box !== null);
  assert.deepEqual([box.x, Math.round(box.width * 10) / 10, Math.round(box.height * 10) / 10], [0, 412, 185.4]);
  assert.equal(await upright.locator(".turn").isVisible(), true);
  await upright.screenshot({ path: ".check-results/bear/upright.png" });
  photographs += 1;
  await upright.close();

  for (const asset of ["/bear/clearing.webp", "/bear/sprites.json", "/bear/spr_idle_00.webp", "/bear/spr_wave_23.webp", "/bear/spr_walkL_11.webp", "/storybook/mushroom.png", "/storybook/rock.png", "/storybook/grasses.png"]) assert(requested.has(asset), `${asset} was never requested`);
  console.log(`BEAR: the built page stood, waved, walked to the rock and back behind the grasses under real touches at 1600x720 and 824x384, and asked to be turned at 412x850; ${String(photographs)} photographs saved, no page errors.`);
} finally {
  await browser.close();
  server.close();
  await once(server, "close");
}
