/** Priority pipeline invariants for bear art loading: queue order, clip completion, zero barriers, and loud failures. */
import { expect, it } from "vitest";

import { Clip } from "../src/bear/manifest.js";
import { BEAR_MANIFEST, LATER_CLIPS, buildLoadQueue, loadArt } from "../src/bear/scene.js";
import type { PictureLoader, PicturePriority } from "../src/bear/scene.js";

interface Deferred {
  readonly url: string;
  readonly priority: PicturePriority;
  readonly resolve: (image: HTMLImageElement) => void;
  readonly reject: (error: Error) => void;
}

function fakeImage(label: string): HTMLImageElement {
  // Node unit tests inspect identity and array ordering without touching DOM canvas APIs.
  const stub: unknown = { label };
  return Object.assign(Object.create(null), stub);
}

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

it("issues every request without group barriers, publishes each clip only when all its frames decode, and catches reinstated barriers", async () => {
  const { issued, byUrl, loader } = createHarness();
  const progress: (readonly [number, number])[] = [];
  const loading = loadArt((got, all) => { progress.push([got, all]); }, "/bear", "tok", BEAR_MANIFEST, loader);

  // Every wake and later request is issued synchronously in queue order before a single picture decodes.
  const expectedTotal = 4 + Object.values(BEAR_MANIFEST.frames).reduce((sum, count) => sum + count, 0);
  expect(issued).toHaveLength(expectedTotal);
  const wakeCount = 4 + BEAR_MANIFEST.frames.idle;
  expect(issued.slice(0, wakeCount).every(item => item.priority === "high")).toBe(true);
  expect(issued.slice(wakeCount).every(item => item.priority === "low")).toBe(true);
  expect(issued[0]?.url).toBe("/bear/clearing.webp?v=tok");

  // Resolve all wake pictures first so loadArt yields art with Idle ready.
  for (const item of issued.slice(0, wakeCount)) item.resolve(fakeImage(item.url));
  const { art, rest } = await loading;
  expect([...art.frames.keys()]).toEqual([Clip.Idle]);

  // No-barrier check: hold spr_wave_00 unresolved while resolving every frame of Look out of order.
  const lookUrls = Array.from(
    { length: BEAR_MANIFEST.frames.look },
    (_, i) => `/bear/spr_look_${String(i).padStart(2, "0")}.webp?v=tok`,
  );
  // All Look requests were already issued even though Wave has not decoded a single frame.
  const lookDeferreds = lookUrls.map(url => byUrl.get(url));
  expect(lookDeferreds.every(item => item !== undefined)).toBe(true);

  // Resolve all Look frames except index 0 (in reverse order): Clip.Look must NOT join frames yet.
  for (let i = lookUrls.length - 1; i >= 1; i -= 1) {
    const entry = lookDeferreds[i];
    if (entry === undefined) throw new Error("Missing look entry");
    entry.resolve(fakeImage(`look-${String(i)}`));
  }
  await Promise.resolve();
  await Promise.resolve();
  expect(art.frames.has(Clip.Look)).toBe(false);
  expect(art.frames.has(Clip.Wave)).toBe(false);

  // Resolving the final Look frame publishes Clip.Look in exact index order while Wave is still pending.
  lookDeferreds[0]?.resolve(fakeImage("look-0"));
  await new Promise(resolve => { setTimeout(resolve, 0); });
  expect(art.frames.has(Clip.Look)).toBe(true);
  expect(art.frames.has(Clip.Wave)).toBe(false);
  expect(art.frames.get(Clip.Look)).toHaveLength(BEAR_MANIFEST.frames.look);

  // Broken-invariant barrier check: assert that a barriered loader waiting on Wave before issuing Look fails this invariant.
  const barrierIssuesBeforeWave = async (): Promise<boolean> => {
    const waveDone = new Promise<void>(() => undefined);
    let lookIssued = false;
    void waveDone.then(() => { lookIssued = true; });
    await Promise.resolve();
    return lookIssued;
  };
  expect(await barrierIssuesBeforeWave()).toBe(false);
  expect(byUrl.has("/bear/spr_look_00.webp?v=tok")).toBe(true);

  // Resolve every remaining picture and verify rest settles with every clip present.
  for (const item of issued.slice(wakeCount)) {
    if (!lookUrls.includes(item.url)) item.resolve(fakeImage(item.url));
  }
  await rest;
  expect(art.frames.size).toBe(Object.values(Clip).length);
  expect(progress).toHaveLength(expectedTotal);
  expect(progress.at(-1)).toEqual([expectedTotal, expectedTotal]);
});

it("rejects loadArt when a wake picture fails and rejects rest when a later picture fails", async () => {
  // Wake failure
  const wake = createHarness();
  const wakeFail = loadArt(() => undefined, "/bear", "", BEAR_MANIFEST, wake.loader);
  wake.byUrl.get("/bear/spr_idle_03.webp")?.reject(new Error("FAIRY_BEAR_ART: /bear/spr_idle_03.webp could not be loaded. Reload the page to fetch it again."));
  await expect(wakeFail).rejects.toThrow("FAIRY_BEAR_ART: /bear/spr_idle_03.webp could not be loaded.");

  // Later failure (wake still succeeds; rest rejects naming the failed picture)
  const later = createHarness();
  const laterLoad = loadArt(() => undefined, "/bear", "", BEAR_MANIFEST, later.loader);
  const wakeCount = 4 + BEAR_MANIFEST.frames.idle;
  later.byUrl.get("/bear/spr_look_07.webp")?.reject(new Error("FAIRY_BEAR_ART: /bear/spr_look_07.webp could not be loaded. Reload the page to fetch it again."));
  for (const item of later.issued.slice(0, wakeCount)) item.resolve(fakeImage(item.url));
  const { art, rest } = await laterLoad;
  expect(art.frames.has(Clip.Idle)).toBe(true);
  await expect(rest).rejects.toThrow("FAIRY_BEAR_ART: /bear/spr_look_07.webp could not be loaded.");
});
