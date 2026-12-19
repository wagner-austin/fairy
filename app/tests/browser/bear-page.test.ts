/**
 * The bear page's boundary in real Chromium: what it tells its origin, and what it shows when something fails.
 *
 * The records are the browser's own beacons, taken on their way to `/api/client-log` and answered as
 * the server answers them. The page's window is a frame's, so an error raised on it reaches the page
 * under test and not the test runner. Each case loses a picture this document has not fetched before:
 * the poster first, then the breathing, then the look, and the last case loses nothing.
 */
import { afterEach, expect, it } from "vitest";
import { commands } from "vitest/browser";

import { openBear } from "../../src/bear/page.js";
import { Happening, REPORT_PATH, Reporter, decodeReport } from "../../src/bear/report.js";
import type { Report } from "../../src/bear/report.js";

interface Page { readonly win: Window; readonly poster: HTMLImageElement; readonly canvas: HTMLCanvasElement; readonly alert: Element }

/** The page's markup, the stage at half size over its poster, and a frame 320 by 200 whose window stands for the page's. */
function page(): Page {
  document.body.style.margin = "0";
  document.body.innerHTML = "<img src=\"/bear/poster.webp\" style=\"position:absolute;width:800px;height:360px\"><canvas style=\"position:relative;display:block;width:800px;height:360px\"></canvas><output>Waking the bear…</output><progress></progress><p role=\"alert\" hidden></p><iframe style=\"border:0;width:320px;height:200px\"></iframe>";
  const win = document.querySelector("iframe")?.contentWindow;
  const poster = document.querySelector("img");
  const canvas = document.querySelector("canvas");
  const alert = document.querySelector("[role=alert]");
  if (win === null || win === undefined || poster === null || canvas === null || alert === null) throw new Error("Test page missing its frame, poster, canvas or alert line");
  return { win, poster, canvas, alert };
}

/**
 * The records the newest opening of the page has sent, read back as they arrive.
 *
 * The case before left a frame on the page, and taking it off is that page being left: its window
 * says so with a record of its own, under its own visit, which is not this opening's.
 */
class Sent {
  private readonly all: Report[] = [];

  async read(): Promise<Report[]> {
    for (const line of await commands.collectedRequests()) this.all.push(decodeReport(line));
    const visit = this.all.filter(report => report.happening === Happening.Opened).at(-1)?.visit;
    return this.all.filter(report => report.visit === visit);
  }

  /** The records, once one of the given happening is among them and there are at least so many. */
  async until(happening: Happening, least = 1): Promise<Report[]> {
    await expect.poll(async () => {
      const records = await this.read();
      return records.length >= least && records.some(report => report.happening === happening);
    }, { timeout: 30000 }).toBe(true);
    return this.read();
  }
}

afterEach(async () => { await commands.releaseRequests(); });

it("refuses a page without a poster image, a progress bar and an alert line", () => {
  const doc = document.implementation.createHTMLDocument();
  for (const markup of ["", "<progress></progress><p role=\"alert\"></p>", "<img><p role=\"alert\"></p>", "<img><progress></progress>", "<img><progress></progress><p></p>"]) {
    doc.body.innerHTML = markup;
    expect(() => { openBear(doc, window); }, markup).toThrow("FAIRY_BEAR_MARKUP: A poster image, a progress bar and an alert line are required.");
  }
});

it("reports a poster it could not load, and never that the poster is up", async () => {
  await commands.collectRequests("**/api/client-log");
  await commands.refuseRequests("**/bear/poster.webp");
  const { win, poster, canvas, alert } = page();
  // The poster has already failed when the script starts: finished, and no picture.
  await new Promise(resolve => { poster.addEventListener("error", resolve, { once: true }); });
  openBear(document, win, { reportSink: REPORT_PATH });
  const sent = await new Sent().until(Happening.Failed);
  expect(sent.map(report => [report.happening, report.message])).toEqual([
    [Happening.Opened, ""],
    [Happening.Failed, "FAIRY_BEAR_ART: /bear/poster.webp could not be loaded. Reload the page to fetch it again."],
  ]);
  expect(canvas.dataset.clip).toBeUndefined();
  expect([alert.textContent, alert.hasAttribute("hidden")]).toEqual([sent[1]?.message, false]);
});

it("cuts a long address and a long message to what a record carries", async () => {
  await commands.collectRequests("**/api/client-log");
  // No poster here: the next case needs this document not to have fetched it yet.
  document.body.innerHTML = "<progress></progress><iframe></iframe>";
  const frame = document.querySelector("iframe");
  const meter = document.querySelector("progress");
  if (frame === null || meter === null) throw new Error("Test page missing its frame or bar");
  // A page of this origin with 600 characters after its path: 18 + 1 + 600 in all, of which a record carries 512.
  frame.src = `/bear/sprites.json?${"q".repeat(600)}`;
  await new Promise(resolve => { frame.addEventListener("load", resolve, { once: true }); });
  const win = frame.contentWindow;
  if (win === null) throw new Error("Test frame has no window");
  new Reporter(win, meter, "a-long-one").tell(Happening.Failed, "m".repeat(3000));
  // The frame the case before left behind says it was left, under its own visit; this one's record is the other.
  const mine: Report[] = [];
  await expect.poll(async () => {
    for (const line of await commands.collectedRequests()) mine.push(...[decodeReport(line)].filter(report => report.visit === "a-long-one"));
    return mine.length;
  }, { timeout: 30000 }).toBe(1);
  expect(mine.map(report => [report.page, report.happening, report.message])).toEqual([[`/bear/sprites.json?${"q".repeat(493)}`, Happening.Failed, "m".repeat(2048)]]);
});

it("reports a picture of his breathing it could not load, and shows the same words on the page", async () => {
  await commands.collectRequests("**/api/client-log");
  await commands.refuseRequests("**/bear/spr_idle_03.webp");
  const { win, canvas, alert } = page();
  // The poster is still on its way when the script starts, as on a slow connection: it is reported when it lands.
  openBear(document, win, { reportSink: REPORT_PATH });
  const sent = await new Sent().until(Happening.Failed);
  const failed = sent.find(report => report.happening === Happening.Failed);
  expect(failed?.message).toBe("FAIRY_BEAR_ART: /bear/spr_idle_03.webp could not be loaded. Reload the page to fetch it again.");
  // He never woke; because art now starts in parallel with the poster, Failed may arrive before or after Poster.
  const happenings = sent.map(report => report.happening);
  expect(happenings[0]).toBe(Happening.Opened);
  expect(happenings).toContain(Happening.Failed);
  expect(happenings).not.toContain(Happening.Awake);
  expect(failed?.arrived).toBeLessThan(366);
  expect([0, 366]).toContain(failed?.pictures);
  expect(canvas.dataset.clip).toBeUndefined();
  expect([alert.textContent, alert.hasAttribute("hidden")]).toEqual([failed?.message, false]);
});

it("reports that he woke and then the picture of his look it could not load", async () => {
  await commands.collectRequests("**/api/client-log");
  await commands.refuseRequests("**/bear/spr_look_07.webp");
  const { win, poster, canvas, alert } = page();
  // The poster is up before the script starts, as on a quick connection: it is reported at once, after the opening.
  await poster.decode();
  openBear(document, win, { reportSink: REPORT_PATH });
  const sent = await new Sent().until(Happening.Failed);
  expect(sent.map(report => report.happening)).toEqual([Happening.Opened, Happening.Poster, Happening.Awake, Happening.Failed]);
  const [, , awake, failed] = sent;
  expect(awake?.arrived).toBeGreaterThanOrEqual(20);
  expect([awake?.pictures, awake?.message]).toEqual([366, ""]);
  expect(failed?.message).toBe("FAIRY_BEAR_ART: /bear/spr_look_07.webp could not be loaded. Reload the page to fetch it again.");
  expect(failed?.arrived).toBeLessThan(366);
  expect([alert.textContent, alert.hasAttribute("hidden")]).toEqual([failed?.message, false]);
  // He is awake all the same.
  expect(canvas.dataset.clip).toBeDefined();
  win.dispatchEvent(new PageTransitionEvent("pagehide"));
});

it("reports the page opening, its poster, his waking, all his art, every later error, and the page being left", async () => {
  await commands.collectRequests("**/api/client-log");
  const { win, canvas, alert } = page();
  openBear(document, win, { reportSink: REPORT_PATH });
  const records = new Sent();
  const sent = await records.until(Happening.Whole);
  expect(sent.map(report => report.happening)).toEqual([Happening.Opened, Happening.Poster, Happening.Awake, Happening.Whole]);
  // One opening of the page: the browser's own random name for it, on every record.
  expect(sent[0]?.visit).toMatch(/^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/);
  // How many of his 366 pictures were here each time; before the first decode arrives there is no count to give.
  expect(sent[0]?.arrived).toBe(0);
  expect(sent[2]?.arrived).toBeGreaterThanOrEqual(20);
  expect([sent[2]?.pictures, sent[3]?.arrived, sent[3]?.pictures]).toEqual([366, 366, 366]);
  // The clock runs on from the opening, in whole milliseconds.
  const times = sent.map(report => report.sinceOpen);
  expect(times).toEqual([...times].sort((a, b) => a - b));
  expect((times[3] ?? 0) - (times[0] ?? 0)).toBeGreaterThan(0);
  // The frame's own window: its address, its 320 by 200, this screen's pixels, and the connection Chromium reports.
  for (const report of sent) {
    expect([report.page, report.width, report.height, report.pixelRatio, report.message]).toEqual(["blank", 320, 200, window.devicePixelRatio, ""]);
    expect(report.connection).toBe(String(Reflect.get(Object(Reflect.get(navigator, "connection")), "effectiveType")));
  }
  expect(alert.hasAttribute("hidden")).toBe(true);

  // Something thrown while he is drawn, something thrown that is no error object, and a promise nobody caught.
  win.dispatchEvent(new ErrorEvent("error", { error: new Error("FAIRY_TEST: thrown while he was drawn"), message: "Uncaught Error: not this text" }));
  win.dispatchEvent(new ErrorEvent("error", { message: "Script error." }));
  win.dispatchEvent(new PromiseRejectionEvent("unhandledrejection", { promise: Promise.resolve(), reason: 404 }));
  const later = (await records.until(Happening.Failed, 7)).slice(4);
  expect(later.map(report => [report.happening, report.message]).sort()).toEqual([[Happening.Failed, "404"], [Happening.Failed, "FAIRY_TEST: thrown while he was drawn"], [Happening.Failed, "Script error."]]);
  expect(later.every(report => report.arrived === 366 && report.pictures === 366)).toBe(true);
  // The page shows the last of them.
  expect([alert.textContent, alert.hasAttribute("hidden")]).toEqual(["404", false]);

  // The page is left: it says so, and he stops where he is.
  win.dispatchEvent(new PageTransitionEvent("pagehide"));
  const left = (await records.until(Happening.Left, 8)).slice(7);
  expect(left.map(report => [report.happening, report.arrived, report.pictures])).toEqual([[Happening.Left, 366, 366]]);
  const stopped = { ...canvas.dataset };
  await new Promise(resolve => { setTimeout(resolve, 400); });
  expect({ ...canvas.dataset }).toEqual(stopped);
}, 60000);

it("sends zero beacons when opened without a reportSink while still surfacing errors in the alert", async () => {
  await commands.collectRequests("**/api/client-log");
  // Drain any pagehide beacon from the previous test's frame before opening the sinkless page.
  const { win, canvas, alert } = page();
  await new Promise(resolve => { setTimeout(resolve, 150); });
  await commands.collectedRequests();
  openBear(document, win);
  const meter = document.querySelector("progress");
  if (!(meter instanceof HTMLProgressElement)) throw new Error("Missing progress meter");
  await expect.poll(() => canvas.dataset.clip !== undefined && meter.hidden, { timeout: 30000 }).toBe(true);
  win.dispatchEvent(new ErrorEvent("error", { error: new Error("FAIRY_TEST: sinkless error"), message: "ignored" }));
  expect([alert.textContent, alert.hasAttribute("hidden")]).toEqual(["FAIRY_TEST: sinkless error", false]);
  win.dispatchEvent(new PageTransitionEvent("pagehide"));
  await new Promise(resolve => { setTimeout(resolve, 250); });
  // Broken-invariant check: dropping reportSink yields 0 beacons, which fails moonstone's sink expectation.
  const beacons = await commands.collectedRequests();
  expect(beacons).toEqual([]);
  const hasMoonstoneLifecycle = beacons
    .map(decodeReport)
    .some(report => report.happening === Happening.Opened || report.happening === Happening.Whole);
  expect(hasMoonstoneLifecycle).toBe(false);
}, 60000);
