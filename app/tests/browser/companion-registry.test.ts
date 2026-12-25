/**
 * Real Chromium boundary tests for the shared companion registry and engine:
 * mounting a synthetic second companion with zero species conditionals or Bear
 * fetches, descriptor overrides, unsupported balloon refusal, and visible alert
 * failures on unknown ids or invalid descriptors with zero fallback to Bear.
 */
import { afterEach, expect, it } from "vitest";
import { commands } from "vitest/browser";

import { loadBalloons } from "../../src/balloons/scene.js";
import { BEAR_COMPANION_ID, DEFAULT_COMPANIONS } from "../../src/companions/bear.js";
import { openCompanion, startCompanion } from "../../src/companions/engine.js";
import { parseCompanionDescriptor } from "../../src/companions/registry.js";
import type { CompanionEntry, CompanionMountContext, CompanionRuntime } from "../../src/companions/registry.js";
import { Happening, decodeReport } from "../../src/bear/report.js";
import type { Report } from "../../src/bear/report.js";

const SINK = "/api/client-log";
const SYNTHETIC_POSTER = "data:image/svg+xml,%3Csvg%20xmlns='http://www.w3.org/2000/svg'%20width='16'%20height='9'%3E%3Crect%20width='16'%20height='9'%20fill='%2318a85c'/%3E%3C/svg%3E";

interface TestPage {
  readonly win: Window;
  readonly canvas: HTMLCanvasElement;
  readonly meter: HTMLProgressElement;
  readonly alert: Element;
}

function mountPage(posterSrc = SYNTHETIC_POSTER): TestPage {
  document.body.style.margin = "0";
  document.body.innerHTML = `<img src="${posterSrc}" style="position:absolute;width:640px;height:360px"><canvas style="position:relative;display:block;width:640px;height:360px"></canvas><progress></progress><p role="alert" hidden></p><iframe style="border:0;width:320px;height:200px"></iframe>`;
  const win = document.querySelector("iframe")?.contentWindow;
  const canvas = document.querySelector("canvas");
  const meter = document.querySelector("progress");
  const alert = document.querySelector("[role=alert]");
  if (win === null || win === undefined || !(canvas instanceof HTMLCanvasElement) || !(meter instanceof HTMLProgressElement) || alert === null) {
    throw new Error("Test page missing its frame, canvas, progress bar or alert line");
  }
  return { win, canvas, meter, alert };
}

function createSyntheticCompanion(): CompanionEntry {
  const descriptor = parseCompanionDescriptor({
    id: "synthetic-owl",
    assetRoot: "/synthetic-owl",
    defaultTheme: "dusk",
    stageHeight: 1080,
    balloons: { enabled: false },
  });
  return {
    descriptor,
    mount: async (context: CompanionMountContext): Promise<CompanionRuntime> => {
      const { canvas } = context;
      const ctx = canvas.getContext("2d", { willReadFrequently: true });
      if (ctx === null) throw new Error("Expected a 2D context for synthetic companion");
      context.progress(1, 2);
      const loaded = Promise.resolve().then(() => { context.progress(2, 2); });
      let ticks = 0;
      let taps = 0;
      let moves = 0;
      let releases = 0;
      let pauses = 0;
      canvas.dataset.companion = context.descriptor.id;
      canvas.dataset.theme = context.theme ?? context.descriptor.defaultTheme;
      canvas.dataset.assetRoot = context.descriptor.assetRoot;
      canvas.dataset.taps = "0";
      canvas.dataset.moves = "0";
      canvas.dataset.releases = "0";
      canvas.dataset.pauses = "0";
      canvas.dataset.disposed = "false";
      return {
        loaded,
        resize: (scale: number): void => {
          canvas.width = Math.round(1920 * scale);
          canvas.height = Math.round(context.descriptor.stageHeight * scale);
        },
        stepAndDraw: (): void => {
          ticks += 1;
          ctx.fillStyle = "rgb(24, 168, 92)";
          ctx.fillRect(0, 0, canvas.width, canvas.height);
          canvas.dataset.ticks = String(ticks);
        },
        onPointerDown: (): void => {
          taps += 1;
          canvas.dataset.taps = String(taps);
        },
        onPointerMove: (): void => {
          moves += 1;
          canvas.dataset.moves = String(moves);
        },
        onPointerRelease: (): void => {
          releases += 1;
          canvas.dataset.releases = String(releases);
        },
        onPause: (): void => {
          pauses += 1;
          canvas.dataset.pauses = String(pauses);
        },
        dispose: (): void => {
          canvas.dataset.disposed = "true";
        },
      };
    },
  };
}

async function waitForFailure(expectedSubstring: string): Promise<Report> {
  const seen: Report[] = [];
  await expect.poll(async () => {
    for (const line of await commands.collectedRequests()) seen.push(decodeReport(line));
    return seen.some(report => report.happening === Happening.Failed && report.message.includes(expectedSubstring));
  }, { timeout: 10000 }).toBe(true);
  const match = seen.find(report => report.happening === Happening.Failed && report.message.includes(expectedSubstring));
  if (match === undefined) throw new Error("Expected matching failure beacon");
  return match;
}

afterEach(async () => { await commands.releaseRequests(); });

it("runs a synthetic second companion through openCompanion with zero Bear fetches and clean pagehide disposal", async () => {
  const owl = createSyntheticCompanion();
  const registry = DEFAULT_COMPANIONS.withCompanion(owl);
  expect(DEFAULT_COMPANIONS.list().map(item => item.id)).toEqual([BEAR_COMPANION_ID]);

  const bearBefore = performance.getEntriesByType("resource").filter(entry => new URL(entry.name).pathname.startsWith("/bear/")).length;
  const { win, canvas, meter, alert } = mountPage();
  // Call openCompanion without options to exercise default options handling.
  openCompanion(document, win, registry, "synthetic-owl");

  await expect.poll(() => Number(canvas.dataset.ticks ?? "0"), { timeout: 10000 }).toBeGreaterThan(2);
  expect(canvas.dataset.companion).toBe("synthetic-owl");
  expect(canvas.dataset.theme).toBe("dusk");
  expect(canvas.dataset.assetRoot).toBe("/synthetic-owl");
  expect(canvas.dataset.clip).toBeUndefined();
  expect([canvas.width, canvas.height]).toEqual([1920, 1080]);
  expect(meter.hidden).toBe(true);
  expect(alert.hasAttribute("hidden")).toBe(true);

  const ctx = canvas.getContext("2d", { willReadFrequently: true });
  if (ctx === null) throw new Error("Missing synthetic 2D context");
  expect([...ctx.getImageData(10, 10, 1, 1).data]).toEqual([24, 168, 92, 255]);

  await commands.touchTap(120, 120);
  canvas.dispatchEvent(new PointerEvent("pointermove", { pointerId: 11, clientX: 50, clientY: 50 }));
  window.dispatchEvent(new Event("blur"));
  window.dispatchEvent(new Event("resize"));
  expect(Number(canvas.dataset.taps)).toBeGreaterThanOrEqual(1);
  expect(Number(canvas.dataset.moves)).toBeGreaterThanOrEqual(1);
  expect(Number(canvas.dataset.releases)).toBeGreaterThanOrEqual(1);
  expect(Number(canvas.dataset.pauses)).toBeGreaterThanOrEqual(1);

  win.dispatchEvent(new PageTransitionEvent("pagehide"));
  expect(canvas.dataset.disposed).toBe("true");
  const stoppedTicks = canvas.dataset.ticks;
  await new Promise(resolve => { setTimeout(resolve, 150); });
  expect(canvas.dataset.ticks).toBe(stoppedTicks);

  const bearAfter = performance.getEntriesByType("resource").filter(entry => new URL(entry.name).pathname.startsWith("/bear/")).length;
  expect(bearAfter).toBe(bearBefore);
});

it("accepts a validated external descriptor override and refuses balloons on a companion that disables them", async () => {
  const owl = createSyntheticCompanion();
  const registry = DEFAULT_COMPANIONS.withCompanion(owl);
  const { canvas } = mountPage();

  const defaultRun = await startCompanion(document, registry, "synthetic-owl");
  expect(defaultRun.descriptor.defaultTheme).toBe("dusk");
  const balloons = await loadBalloons("/balloons");
  expect(() => { defaultRun.addBalloons(balloons); }).toThrow('FAIRY_COMPANION_CAPABILITY: Companion "synthetic-owl" does not support balloons.');
  defaultRun.dispose();

  const overrideRun = await startCompanion(document, registry, "synthetic-owl", {
    descriptor: {
      id: "synthetic-owl",
      assetRoot: "/synthetic-owl",
      defaultTheme: "midnight",
      stageHeight: 1080,
      balloons: { enabled: false },
    },
  });
  expect(overrideRun.descriptor.defaultTheme).toBe("midnight");
  expect(canvas.dataset.theme).toBe("midnight");
  overrideRun.dispose();
});

it("fails visibly in [role=alert] and reports Failed on unknown ids, invalid descriptors, id mismatches, and unsupported birthday balloons", async () => {
  await commands.collectRequests("**/api/client-log");

  // 1) Unknown companion id fails visibly without falling back to Bear.
  const unknownPage = mountPage();
  openCompanion(document, unknownPage.win, DEFAULT_COMPANIONS, "ghost", { reportSink: SINK });
  const unknownBeacon = await waitForFailure('FAIRY_COMPANION_UNKNOWN: Unknown companion "ghost".');
  expect([unknownPage.alert.textContent, unknownPage.alert.hasAttribute("hidden")]).toEqual([unknownBeacon.message, false]);
  expect(unknownPage.canvas.dataset.clip).toBeUndefined();

  // 2) Invalid external descriptor fails visibly without falling back to Bear.
  const invalidPage = mountPage();
  openCompanion(document, invalidPage.win, DEFAULT_COMPANIONS, BEAR_COMPANION_ID, {
    reportSink: SINK,
    descriptor: {
      id: "bear",
      assetRoot: "bad-relative",
      defaultTheme: "woodland",
      stageHeight: -10,
      balloons: { enabled: false },
      unexpected: true,
    },
  });
  const invalidBeacon = await waitForFailure("FAIRY_COMPANION_DESCRIPTOR:");
  expect([invalidPage.alert.textContent, invalidPage.alert.hasAttribute("hidden")]).toEqual([invalidBeacon.message, false]);
  expect(invalidPage.canvas.dataset.clip).toBeUndefined();

  // 3) Valid descriptor whose id mismatches the requested companion fails visibly.
  const mismatchPage = mountPage();
  openCompanion(document, mismatchPage.win, DEFAULT_COMPANIONS, BEAR_COMPANION_ID, {
    reportSink: SINK,
    descriptor: {
      id: "synthetic-owl",
      assetRoot: "/synthetic-owl",
      defaultTheme: "dusk",
      stageHeight: 1080,
      balloons: { enabled: false },
    },
  });
  const mismatchBeacon = await waitForFailure('FAIRY_COMPANION_DESCRIPTOR: Descriptor id "synthetic-owl" does not match companion "bear".');
  expect([mismatchPage.alert.textContent, mismatchPage.alert.hasAttribute("hidden")]).toEqual([mismatchBeacon.message, false]);
  expect(mismatchPage.canvas.dataset.clip).toBeUndefined();

  // 4) Requesting birthday balloons on a companion whose descriptor disables balloons fails visibly and disposes cleanly.
  const owl = createSyntheticCompanion();
  const registry = DEFAULT_COMPANIONS.withCompanion(owl);
  const noBalloonPage = mountPage();
  openCompanion(document, noBalloonPage.win, registry, "synthetic-owl", { birthday: true, reportSink: SINK });
  const capabilityBeacon = await waitForFailure('FAIRY_COMPANION_CAPABILITY: Companion "synthetic-owl" does not support balloons.');
  expect([noBalloonPage.alert.textContent, noBalloonPage.alert.hasAttribute("hidden")]).toEqual([capabilityBeacon.message, false]);
  expect(noBalloonPage.canvas.dataset.disposed).toBe("true");
});
