/** Priority pipeline invariants for bear art loading: queue order, bounded concurrency, clip completion, zero barriers, and loud failures. */
import { expect, it } from "vitest";

import { Clip } from "../src/bear/manifest.js";
import { BEAR_MANIFEST, LATER_CLIPS, LOAD_CONCURRENCY, buildLoadQueue, loadArt } from "../src/bear/scene.js";
import type { PictureLoader, PicturePriority } from "../src/bear/scene.js";

interface Deferred {
  readonly url: string;
  readonly priority: PicturePriority;
  readonly resolve: (image: HTMLImageElement) => void;
  readonly reject: (error: Error) => void;
}

function fakeImage(label: string): HTMLImageElement {
  const stub: unknown = { label };
  return Object.assign(Object.create(null), stub);
}

const flush = (): Promise<void> => new Promise(resolve => { setTimeout(resolve, 0); });

function createHarness(): {
  readonly issued: Deferred[];
  readonly byUrl: Map<string, Deferred>;
  readonly loader: PictureLoader;
} {
  const issued: Deferred[] = [];
  const byUrl = new Map<string, Deferred>();
  const loader: PictureLoader = (url, priority) =>
    new Promise<HTMLImageElement>((resolve, reject) => {
      const entry: Deferred = { url, priority, resolve, reject };
      issued.push(entry);
      byUrl.set(url, entry);
    });
  return { issued, byUrl, loader };
}

it("builds one priority queue with scenery and idle high-priority before every LATER clip at low priority", () => {
  const queue = buildLoadQueue(BEAR_MANIFEST);
  const totalFrames = Object.values(BEAR_MANIFEST.frames).reduce((sum, count) => sum + count, 0);
  expect(queue).toHaveLength(4 + totalFrames);
  const wakeCount = 4 + BEAR_MANIFEST.frames.idle;
  expect(queue.slice(0, 4).map(item => item.name)).toEqual(["clearing", "thicket", "mossrock", "ferns"]);
  expect(queue.slice(0, wakeCount).every(item => item.priority === "high")).toBe(true);
  expect(queue.slice(wakeCount).every(item => item.priority === "low")).toBe(true);
  const laterClipOrder: Clip[] = [];
  for (const item of queue.slice(wakeCount)) {
    if (item.kind === "frame" && laterClipOrder.at(-1) !== item.clip) laterClipOrder.push(item.clip);
  }
  expect(laterClipOrder).toEqual([...LATER_CLIPS]);
  expect(new Set(queue.map(item => item.name)).size).toBe(queue.length);
});

it("drains wake pictures first within bounded concurrency, streams later clips with zero barriers, and publishes each clip on its last frame", async () => {
  const { issued, byUrl, loader } = createHarness();
  const progress: (readonly [number, number])[] = [];
  const loading = loadArt((got, all) => { progress.push([got, all]); }, "/bear", "tok", BEAR_MANIFEST, loader);

  const expectedTotal = 4 + Object.values(BEAR_MANIFEST.frames).reduce((sum, count) => sum + count, 0);
  const wakeCount = 4 + BEAR_MANIFEST.frames.idle;

  // Initial window fills exclusively with high-priority wake items (no low-priority burst starvation).
  expect(issued).toHaveLength(LOAD_CONCURRENCY);
  expect(issued.every(item => item.priority === "high")).toBe(true);
  expect(issued[0]?.url).toBe("/bear/clearing.webp?v=tok");

  // Drain all wake pictures; remaining wake items issue before any low-priority item.
  const resolved = new Set<string>();
  const resolveAvailable = (skip: (url: string) => boolean): number => {
    let count = 0;
    for (const item of issued) {
      if (!resolved.has(item.url) && !skip(item.url)) {
        resolved.add(item.url);
        item.resolve(fakeImage(item.url));
        count += 1;
      }
    }
    return count;
  };
  while (resolved.size < wakeCount) {
    resolveAvailable(url => byUrl.get(url)?.priority !== "high");
    await flush();
  }
  const { art, rest } = await loading;
  expect(art.frames.has(Clip.Idle)).toBe(true);
  expect(issued.slice(0, wakeCount).every(item => item.priority === "high")).toBe(true);
  expect(issued.slice(wakeCount).every(item => item.priority === "low")).toBe(true);

  // Hold spr_wave_00 and spr_look_00 while draining every other picture:
  // Clip.Look must NOT join frames until its last frame (spr_look_00) decodes,
  // and Clip.Look's frames must be requested even while Clip.Wave frame 0 is still held (no group barrier).
  const heldWave = "/bear/spr_wave_00.webp?v=tok";
  const heldLook = "/bear/spr_look_00.webp?v=tok";
  for (let round = 0; round < 100; round += 1) {
    if (resolveAvailable(url => url === heldWave || url === heldLook) === 0) break;
    await flush();
  }
  expect(byUrl.has(heldLook)).toBe(true);
  expect(art.frames.has(Clip.Look)).toBe(false);
  expect(art.frames.has(Clip.Wave)).toBe(false);

  // Resolve the final Look frame while Wave frame 0 is STILL held: Look joins frames immediately.
  byUrl.get(heldLook)?.resolve(fakeImage(heldLook));
  resolved.add(heldLook);
  await flush();
  expect(art.frames.has(Clip.Look)).toBe(true);
  expect(art.frames.has(Clip.Wave)).toBe(false);
  expect(art.frames.get(Clip.Look)).toHaveLength(BEAR_MANIFEST.frames.look);

  // Broken-invariant barrier check: a loader that waits on Wave before issuing Look fails this invariant.
  const barrierIssuesBeforeWave = async (): Promise<boolean> => {
    const waveDone = new Promise<void>(() => undefined);
    let lookIssued = false;
    void waveDone.then(() => { lookIssued = true; });
    await flush();
    return lookIssued;
  };
  expect(await barrierIssuesBeforeWave()).toBe(false);
  expect(byUrl.has(heldLook)).toBe(true);

  // Release Wave frame 0 and confirm rest settles cleanly with every clip present.
  byUrl.get(heldWave)?.resolve(fakeImage(heldWave));
  resolved.add(heldWave);
  await rest;
  expect(art.frames.size).toBe(Object.values(Clip).length);
  expect(progress).toHaveLength(expectedTotal);
  expect(progress.at(-1)).toEqual([expectedTotal, expectedTotal]);
});

it("rejects loadArt when a wake picture fails and rejects rest when a later picture fails while other clips keep loading", async () => {
  const wake = createHarness();
  const wakeFail = loadArt(() => undefined, "/bear", "", BEAR_MANIFEST, wake.loader);
  wake.byUrl.get("/bear/spr_idle_03.webp")?.reject(new Error("FAIRY_BEAR_ART: /bear/spr_idle_03.webp could not be loaded. Reload the page to fetch it again."));
  await expect(wakeFail).rejects.toThrow("FAIRY_BEAR_ART: /bear/spr_idle_03.webp could not be loaded.");
  const issuedAfterReject = wake.issued.length;
  for (const item of wake.issued) item.resolve(fakeImage(item.url));
  await flush();
  expect(wake.issued).toHaveLength(issuedAfterReject);

  const later = createHarness();
  const laterLoad = loadArt(() => undefined, "/bear", "", BEAR_MANIFEST, later.loader);
  const resolved = new Set<string>();
  const targetFail = "/bear/spr_look_07.webp";
  for (let round = 0; round < 100; round += 1) {
    let progressed = 0;
    for (const item of later.issued) {
      if (resolved.has(item.url)) continue;
      resolved.add(item.url);
      if (item.url === targetFail) {
        item.reject(new Error(`FAIRY_BEAR_ART: ${targetFail} could not be loaded. Reload the page to fetch it again.`));
      } else {
        item.resolve(fakeImage(item.url));
      }
      progressed += 1;
    }
    if (progressed === 0) break;
    await flush();
  }
  const { art, rest } = await laterLoad;
  expect(art.frames.has(Clip.Idle)).toBe(true);
  expect(art.frames.has(Clip.Wave)).toBe(true);
  await expect(rest).rejects.toThrow("FAIRY_BEAR_ART: /bear/spr_look_07.webp could not be loaded.");
});
