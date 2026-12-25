/**
 * The built bear page at the touchscreen's size and the phone's, over a server that can keep
 * answers back as a slow connection does and lose a file: real touches, stepped time, photographs.
 *
 * It also prints the page's own first picture, `.check-results/bear/first-picture.webp`, which
 * `make poster` copies into the page's art as its poster.
 */
import assert from "node:assert/strict";
import { once } from "node:events";
import { readFileSync, readdirSync, mkdirSync, writeFileSync } from "node:fs";
import { createServer } from "node:http";
import { chromium } from "playwright";
import type { Page } from "playwright";

interface State { readonly clip: string; readonly facing: string; readonly posture: string; readonly x: number }

/** The most the page may fetch before he first moves: the size a phone's mobile data brings in a few seconds. */
const WAKING_BUDGET = 4_000_000;

async function state(page: Page): Promise<State> {
  const data = await page.locator("canvas").evaluate(canvas => ({ ...canvas.dataset }));
  assert(data.clip !== undefined && data.facing !== undefined && data.posture !== undefined);
  return { clip: data.clip, facing: data.facing, posture: data.posture, x: Number(data.x) };
}

/** How many of his pictures the page's bar says have arrived, of how many, and whether the bar still shows. */
async function arrived(page: Page): Promise<readonly [number, number, boolean]> {
  return page.locator("progress").evaluate(bar => bar instanceof HTMLProgressElement ? [bar.value, bar.max, !bar.hidden] : [0, 0, false]);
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

/** Wait, on the real clock, until the page has told its origin of a happening; its beacons leave the page when the browser chooses. */
async function told(happening: string): Promise<void> {
  for (let tries = 0; tries < 250; tries += 1) {
    if (reported().some(record => record[0] === happening)) return;
    await new Promise(resolve => { setTimeout(resolve, 20); });
  }
  throw new Error(`The page never reported ${happening}: ${JSON.stringify(records)}`);
}

/**
 * What the newest opening of the page has told its origin: each record's happening, pictures arrived,
 * pictures in all and message, in the order one opening meets its happenings.
 *
 * Two beacons sent together may reach the server either way round, and a page closed earlier says it
 * was left, under its own visit, after the next one has opened.
 */
function reported(): readonly (readonly unknown[])[] {
  const visit = records.filter(record => record.happening === "opened").at(-1)?.visit;
  return records.filter(record => record.visit === visit)
    .sort((one, other) => HAPPENINGS.indexOf(one.happening) - HAPPENINGS.indexOf(other.happening))
    .map(record => [record.happening, record.arrived, record.pictures, record.message]);
}

/** The colour of the poster where his belly is, the stage's 620, 530: read from the picture the page is showing. */
async function posterBelly(page: Page): Promise<readonly number[]> {
  return page.locator(".poster").evaluate(async poster => {
    if (!(poster instanceof HTMLImageElement)) return [];
    await poster.decode();
    const canvas = document.createElement("canvas");
    canvas.width = 1600; canvas.height = 720;
    const context = canvas.getContext("2d");
    if (context === null) return [];
    context.drawImage(poster, 0, 0, 1600, 720);
    return [...context.getImageData(620, 530, 1, 1).data];
  });
}

const files = new Map<string, Buffer>();
for (const name of ["bear.html", "bear.js"]) files.set(`/${name}`, readFileSync(`dist/${name}`));
for (const name of readdirSync("dist/bear")) files.set(`/bear/${name}`, readFileSync(`dist/bear/${name}`));
files.set("/winter/winter-clearing.webp", readFileSync("static/winter/winter-clearing.webp"));
const winterHtml = readFileSync("dist/bear.html", "utf8").replace(
  "openBear(document, window, { reportSink: '/api/client-log' });",
  "openBear(document, window, { theme: 'winter' });",
);
files.set("/winter.html", Buffer.from(winterHtml, "utf8"));
/** The paths the page being checked has asked for, and those any page has. */
const requested = new Set<string>();
const ever = new Set<string>();
/** Answers kept back, each waiting to be sent, and the paths being kept back. */
const kept: (() => void)[] = [];
let keeping: RegExp | null = null;
/** A path the server has lost: it answers 404. */
let lost = "";
/** Bytes answered since it was last set to nothing. */
let served = 0;
const hold = (paths: RegExp): void => { keeping = paths; };
const release = (): void => { keeping = null; for (const answer of kept.splice(0)) answer(); };
/** The happenings a page reports, in the order one opening of it meets them. */
const HAPPENINGS = ["opened", "poster", "awake", "whole", "failed", "left"];
/** Every record a page has sent this server, as it arrived. */
const records: { readonly visit: string; readonly happening: string; readonly arrived: unknown; readonly pictures: unknown; readonly message: unknown }[] = [];
const server = createServer((request, response) => {
  const path = request.url ?? "/";
  requested.add(path);
  ever.add(path);
  if (path === "/api/client-log" && request.method === "POST") {
    // As the page's origin is to: keep the line, answer 204.
    const chunks: Buffer[] = [];
    request.on("data", (chunk: Buffer) => { chunks.push(chunk); });
    request.on("end", () => {
      const sent: unknown = JSON.parse(Buffer.concat(chunks).toString("utf8"));
      assert(typeof sent === "object" && sent !== null && "visit" in sent && "happening" in sent && "arrived" in sent && "pictures" in sent && "message" in sent);
      const { visit, happening, arrived, pictures, message } = sent;
      assert(typeof visit === "string" && typeof happening === "string" && HAPPENINGS.includes(happening), `the page sent ${JSON.stringify(sent)}`);
      records.push({ visit, happening, arrived, pictures, message });
      response.writeHead(204).end();
    });
    return;
  }
  const bytes = files.get(path);
  const answer = (): void => {
    if (bytes === undefined || path === lost) { response.writeHead(404).end(); return; }
    const mime = path.endsWith(".js") ? "text/javascript" : path.endsWith(".html") ? "text/html" : path.endsWith(".json") ? "application/json" : path.endsWith(".webp") ? "image/webp" : "image/png";
    served += bytes.length;
    response.writeHead(200, { "content-type": mime }).end(bytes);
  };
  if (keeping?.test(path) === true) kept.push(answer);
  else answer();
});
server.listen(0, "127.0.0.1");
await once(server, "listening");
const address = server.address();
assert(address !== null && typeof address !== "string");
const origin = `http://127.0.0.1:${String(address.port)}`;
const url = `${origin}/bear.html`;
const browser = await chromium.launch();
mkdirSync(".check-results/bear", { recursive: true });
let photographs = 0;
let waking = 0;

/**
 * Print the page's own first picture, before any time has passed: what its poster is made from.
 *
 * At one and a half times the stage's pixels and WebP quality 0.75 it is a quarter of a megabyte, small
 * enough to be the first thing a phone shows, and his fur still reads as fur until the canvas takes over.
 */
async function print(pagePath = "/bear.html", outputFile = ".check-results/bear/first-picture.webp"): Promise<void> {
  const dense = await browser.newPage({ viewport: { width: 1600, height: 720 }, deviceScaleFactor: 1.5 });
  await dense.clock.install({ time: new Date(0) });
  await dense.clock.pauseAt(new Date(0));
  await dense.goto(`${origin}${pagePath}`);
  await dense.waitForFunction(() => document.querySelector("canvas")?.dataset.clip !== undefined);
  const [width, height, picture] = await dense.locator("canvas").evaluate(canvas => canvas instanceof HTMLCanvasElement ? [String(canvas.width), String(canvas.height), canvas.toDataURL("image/webp", 0.75)] : []);
  assert(width === "2400" && height === "1080" && picture?.startsWith("data:image/webp;base64,") === true);
  writeFileSync(outputFile, Buffer.from(picture.slice("data:image/webp;base64,".length), "base64"));
  await dense.close();
}

/** Everything the built page must do, on the touchscreen and on the phone. */
async function check(): Promise<void> {
  // The touchscreen itself, and the S23 on its side: 824 x 384 CSS pixels at 3.75 device pixels each.
  for (const screen of [{ name: "panel", width: 1600, height: 720, density: 1, canvas: 1600 }, { name: "phone", width: 824, height: 384, density: 3.75, canvas: 3090 }]) {
    const page = await browser.newPage({ viewport: { width: screen.width, height: screen.height }, deviceScaleFactor: screen.density, hasTouch: true });
    await page.addInitScript(() => { Math.random = (): number => Number(document.documentElement.dataset.testRandom ?? "0"); });
    const errors: string[] = [];
    page.on("pageerror", error => errors.push(error.message));
    const shoot = async (name: string): Promise<void> => { await page.screenshot({ path: `.check-results/bear/${screen.name}-${name}.png` }); photographs += 1; };
    await page.clock.install({ time: new Date(0) });
    await page.clock.pauseAt(new Date(0));

    // A connection that has brought the page and its script and not yet the poster: bear art starts
    // immediately alongside the poster (no poster gate) and never fetches sprites.json.
    hold(/^\/bear\//);
    served = 0;
    requested.clear();
    records.length = 0;
    await page.goto(url, { waitUntil: "commit" });
    await page.locator("canvas").waitFor({ state: "attached" });
    await new Promise(resolve => { setTimeout(resolve, 500); });
    assert(requested.has("/bear/poster.webp") && requested.has("/bear/clearing.webp"));
    assert(!requested.has("/bear/sprites.json"));

    // The poster arrives, and nothing else of his art has: it alone already shows him standing in the
    // clearing, warm brown fur where his belly is, with no instructional overlay.
    release();
    hold(/^\/bear\/(?!poster\.webp$)/);
    const [red, green, blue] = await posterBelly(page);
    assert(red !== undefined && green !== undefined && blue !== undefined && red > green && green > blue && red - blue > 40, `the poster's belly is ${String([red, green, blue])}`);
    assert.equal(await page.locator("output,.turn,button:not(#fs-toggle)").count(), 0);
    assert.equal(await page.locator("#fs-toggle").count(), 1);
    assert.equal(await page.locator("canvas").evaluate(canvas => canvas.dataset.clip), undefined);
    await shoot("first-paint");

    // His scenery and breathing arrive, and his wave does not: he wakes while wave is still held.
    release();
    hold(/^\/bear\/spr_wave_/);
    await page.waitForFunction(() => document.querySelector("canvas")?.dataset.clip !== undefined);
    const [gotAwake, totalAwake, barVisible] = await arrived(page);
    assert(gotAwake >= 20 && gotAwake < 366 && totalAwake === 366 && barVisible);
    waking = served;
    // The stage fills the screen's width or height, whole, and the canvas holds the pixels that screen shows it with.
    const fit = Math.min(screen.width / 1600, screen.height / 720);
    const box = await page.locator("canvas").boundingBox();
    assert(box !== null);
    assert.deepEqual([box.width, box.height].map(side => Math.round(side * 10) / 10), [Math.round(16000 * fit) / 10, Math.round(7200 * fit) / 10]);
    assert.equal(await page.locator("canvas").evaluate(canvas => canvas instanceof HTMLCanvasElement ? canvas.width : 0), screen.canvas);
    assert.equal(await page.locator("output,.turn,button:not(#fs-toggle)").count(), 0);
    assert.equal(await page.locator("#fs-toggle").count(), 1);
    assert.deepEqual(await state(page), { clip: "idle", facing: "front", posture: "standing", x: 620 });
    await shoot("standing");

    // A touch on his belly before his wave has arrived: he breathes while it loads.
    await touch(page, 620, 530);
    for (let frame = 0; frame < 20; frame += 1) await page.clock.fastForward(100);
    assert.deepEqual(await state(page), { clip: "idle", facing: "front", posture: "standing", x: 620 });
    await shoot("kept-touch");

    // The wave arrives: he waves, whole, where he stands, with no second touch, and the words go.
    release();
    await page.waitForFunction(() => Number(document.querySelector("progress")?.value) >= 44);
    await until(page, now => now.clip === "wave", 5);
    for (let frame = 0; frame < 9; frame += 1) await page.clock.fastForward(100);
    assert.deepEqual(await state(page), { clip: "wave", facing: "front", posture: "standing", x: 620 });
    await shoot("waving");
    const waved = await until(page, now => now.clip !== "wave", 30);
    // 24 pictures at 12 a second: two seconds, so the rest of it is 9 to 11 more frames a tenth of a second apart.
    assert(waved >= 9 && waved <= 11, `the wave ended ${String(waved)} frames after its middle`);
    const afterWave = (await state(page)).clip;

    // Every picture is here by now, and the bar has gone.
    await page.waitForFunction(() => document.querySelector("progress")?.hidden === true);
    assert.deepEqual(await arrived(page), [366, 366, false]);
    // The page has told its origin each step of that, with how many of his pictures were here at each.
    await told("whole");
    const stepNames = reported().map(record => record[0]);
    assert.deepEqual(stepNames, ["opened", "poster", "awake", "whole"]);
    assert.deepEqual(reported()[3], ["whole", 366, 366, ""]);

    // A second direct poke on the standing bear plays his alternating notice reaction (never sitting on poke).
    assert.equal(await page.locator("canvas").evaluate(canvas => canvas.dataset.cadence), "lively");
    const expectedNotice = afterWave === "look" ? "wave" : "look";
    await touch(page, 620, 530);
    await until(page, now => now.clip === expectedNotice, 25);
    assert.equal((await state(page)).posture, "standing");

    // A touch on the ground by the rock: he curves into his walk (12 frames at 1.4x), walks, and curves back to front under it.
    await touch(page, 1150, 695);
    await until(page, now => now.clip === "walkR", 30);
    for (let frame = 0; frame < 8; frame += 1) await page.clock.fastForward(100);
    const walking = await state(page);
    assert.deepEqual([walking.clip, walking.facing, walking.x > 660], ["walkR", "right", true]);
    await shoot("walking");
    await until(page, now => now.facing === "front" && now.clip === "idle", 120);
    // A half cycle of his walk is 72 stage pixels, so he stops within 36 of the touch.
    assert((await state(page)).x > 1150 - 37 && (await state(page)).x < 1150 + 37, JSON.stringify(await state(page)));
    await shoot("by-the-rock");

    // Left alone under lively cadence, he settles into a seated rest without a button on the clearing.
    await page.evaluate(() => { document.documentElement.dataset.testRandom = "0.9"; });
    await until(page, now => now.posture === "sitting" && now.clip !== "sitDown", 260);
    await shoot("sitting");
    await page.evaluate(() => { document.documentElement.dataset.testRandom = "0"; });

    // A touch at the far left: he stands back up (12 frames), walks back across the clearing, and stops at the end of his strip, behind the grasses.
    await touch(page, 30, 695);
    await until(page, now => now.clip === "standUp", 20);
    await until(page, now => now.clip === "walkL" && now.x < 900, 120);
    await shoot("walking-back");
    await until(page, now => now.facing === "front" && now.clip === "idle", 240);
    assert((await state(page)).x > 170 - 37 && (await state(page)).x < 170 + 37, JSON.stringify(await state(page)));
    await shoot("behind-the-grasses");
    await touch(page, (await state(page)).x, 520);
    await until(page, now => now.clip === "look" || now.clip === "wave", 5);
    if ((await state(page)).clip === "look") {
      await touch(page, (await state(page)).x, 520);
      await until(page, now => now.clip === "wave", 25);
    }
    for (let frame = 0; frame < 9; frame += 1) await page.clock.fastForward(100);
    await shoot("waving-behind-the-grasses");
    assert.deepEqual(errors, []);
    await page.close();
  }

  // The phone on its side with a picture lost: first the poster, then one of his breathing, and he cannot wake
  // without either; then one of his look round, and he wakes without it. Each time the page names the picture
  // in text 16 CSS pixels tall or more.
  for (const [name, path, wakes] of [["lost-poster", "/bear/poster.webp", false], ["lost-breath", "/bear/spr_idle_03.webp", false], ["lost-look", "/bear/spr_look_07.webp", true]] as const) {
    lost = path;
    records.length = 0;
    const page = await browser.newPage({ viewport: { width: 824, height: 384 }, deviceScaleFactor: 3.75, hasTouch: true });
    await page.goto(url);
    const failed = page.locator(".failed");
    await failed.waitFor({ state: "visible" });
    assert.equal(await failed.textContent(), `FAIRY_BEAR_ART: ${path} could not be loaded. Reload the page to fetch it again.`);
    // And its origin is told the same words, once, and whether he woke.
    await told("failed");
    assert.deepEqual(reported().filter(record => record[0] === "failed").map(record => record[3]), [`FAIRY_BEAR_ART: ${path} could not be loaded. Reload the page to fetch it again.`]);
    assert.equal(reported().some(record => record[0] === "awake"), wakes);
    assert(await failed.evaluate(line => Number.parseFloat(getComputedStyle(line).fontSize)) >= 16);
    assert.equal(await page.locator("canvas").evaluate(canvas => canvas.dataset.clip !== undefined), wakes);
    // With the poster, awake or not, he is on the page: it is under the canvas.
    if (name !== "lost-poster") assert.equal((await posterBelly(page)).length, 4);
    await page.screenshot({ path: `.check-results/bear/${name}.png` });
    photographs += 1;
    await page.close();
  }
  lost = "";

  // The phone held upright: the whole stage across its width, without an orientation hint.
  const upright = await browser.newPage({ viewport: { width: 412, height: 850 }, deviceScaleFactor: 3.75, hasTouch: true });
  await upright.goto(url);
  await upright.waitForFunction(() => document.querySelector("canvas")?.dataset.clip !== undefined);
  const box = await upright.locator("canvas").boundingBox();
  assert(box !== null);
  assert.deepEqual([box.x, Math.round(box.width * 10) / 10, Math.round(box.height * 10) / 10], [0, 412, 185.4]);
  assert.equal(await upright.locator("output,.turn,button:not(#fs-toggle)").count(), 0);
  assert.equal(await upright.locator("#fs-toggle").count(), 1);
  await upright.screenshot({ path: ".check-results/bear/upright.png" });
  photographs += 1;
  await upright.close();

  for (const asset of ["/bear/poster.webp", "/bear/clearing.webp", "/bear/thicket.webp", "/bear/mossrock.webp", "/bear/ferns.webp", "/bear/spr_idle_00.webp", "/bear/spr_wave_23.webp", "/bear/spr_turnR_11.webp", "/bear/spr_stopR_11.webp", "/bear/spr_walkL_11.webp", "/bear/spr_sitDown_09.webp", "/bear/spr_standUp_11.webp", "/bear/spr_sitIdle_11.webp", "/bear/spr_sitLookL_15.webp", "/bear/spr_sitLookR_15.webp", "/bear/spr_sitFeet_15.webp", "/bear/spr_sitPat_19.webp", "/bear/spr_sitWave_19.webp", "/bear/spr_look_19.webp"]) assert(ever.has(asset), `${asset} was never requested`);
  assert(!ever.has("/bear/sprites.json"), "/bear/sprites.json should be bundled, not fetched");
  for (const path of ever) assert(!path.startsWith("/storybook/"), `${path} was requested`);
  console.log(`BEAR: the built page showed him on its poster before any art, woke on ${String(waking)} bytes of a ${String(WAKING_BUDGET)} budget, kept a touch until his wave arrived, waved, walked to the rock and back behind the grasses under real touches at 1600x720 and 824x384, told its origin of opening, his poster, his waking and all his art, named a lost picture on the page and to its origin, and asked to be turned at 412x850; ${String(photographs)} photographs and the first picture saved, no page errors.`);
}

try {
  if (process.argv[2] === "winter-poster") {
    await print("/winter.html", ".check-results/bear/winter-first-picture.webp");
    console.log("BEAR: the winter first picture is printed in .check-results/bear/winter-first-picture.webp; nothing was checked.");
  } else {
    await print();
    // `make poster` asks for the print alone: the poster the page ships may be the very thing that is out of date.
    if (process.argv[2] === "poster") console.log("BEAR: the first picture is printed in .check-results/bear/first-picture.webp; nothing was checked.");
    else await check();
  }
} finally {
  release();
  await browser.close();
  server.close();
  await once(server, "close");
}
