/** The bear page's shipped art is the art its provenance record describes, file for file. */
import { createHash } from "node:crypto";
import { readFileSync, readdirSync } from "node:fs";

import { expect, it } from "vitest";

import { Clip, decodeManifest } from "../src/bear/manifest.js";

const FOLDER = "static/bear";

function sha256(bytes: Buffer | string): string {
  return createHash("sha256").update(bytes).digest("hex");
}

/** One entry of provenance.json, as its named text fields. */
function entry(name: string): ReadonlyMap<string, unknown> {
  const record: unknown = JSON.parse(readFileSync(`${FOLDER}/provenance.json`, "utf8"));
  if (typeof record !== "object" || record === null) throw new Error("provenance.json must hold an object");
  const found: unknown = new Map<string, unknown>(Object.entries(record)).get(name);
  if (typeof found !== "object" || found === null) throw new Error(`provenance.json has no ${name}`);
  return new Map<string, unknown>(Object.entries(found));
}

it("ships the painted clearing, its master and its prompt exactly as recorded", () => {
  const master = entry("clearing-master");
  expect(sha256(readFileSync(`${FOLDER}/clearing-master.png`))).toBe(master.get("sha256"));
  expect(sha256(readFileSync(`${FOLDER}/clearing-prompt.txt`))).toBe(master.get("promptSha256"));
  expect(sha256(readFileSync(`${FOLDER}/clearing.webp`))).toBe(entry("clearing").get("sha256"));
});

it("ships every picture the manifest names, no other, and all of them as recorded", () => {
  const sprites = entry("sprites");
  const manifest = decodeManifest(JSON.parse(readFileSync(`${FOLDER}/sprites.json`, "utf8")));
  expect(sha256(readFileSync(`${FOLDER}/sprites.json`))).toBe(sprites.get("manifestSha256"));
  const named = Object.values(Clip).flatMap(clip => Array.from({ length: manifest.frames[clip] }, (_, index) => `spr_${clip}_${String(index).padStart(2, "0")}.webp`));
  const shipped = readdirSync(FOLDER).filter(name => name.startsWith("spr_")).sort();
  expect(shipped).toEqual([...named].sort());
  expect(shipped.length).toBe(sprites.get("frames"));
  const lines = shipped.map(name => `${sha256(readFileSync(`${FOLDER}/${name}`))}  ${name}\n`).join("");
  expect(sha256(lines)).toBe(sprites.get("framesSha256"));
  // Nothing else is in the folder: the plate, its master and prompts, the cut-outs, the poster, the manifest, this record, and the pictures.
  expect(readdirSync(FOLDER).filter(name => !name.startsWith("spr_")).sort()).toEqual(["clearing-master.png", "clearing-prompt.txt", "clearing.webp", "ferns.webp", "mossrock.webp", "poster.webp", "provenance.json", "scenery-prompts.txt", "sprites.json", "thicket.webp"]);
});

it("ships the cut-outs as recorded, each made from its archived source painting, and the poster as recorded", () => {
  const promptsSha = sha256(readFileSync(`${FOLDER}/scenery-prompts.txt`));
  for (const name of ["thicket", "mossrock", "ferns"]) {
    const cutout = entry(name);
    expect(sha256(readFileSync(`${FOLDER}/${name}.webp`)), name).toBe(cutout.get("sha256"));
    expect(cutout.get("promptSha256"), name).toBe(promptsSha);
    expect(cutout.get("source"), name).toBe(`../../../assets/bear-sources/${name}.png`);
    expect(sha256(readFileSync(`../assets/bear-sources/${name}.png`)), name).toBe(cutout.get("sourceSha256"));
  }
  expect(sha256(readFileSync(`${FOLDER}/poster.webp`))).toBe(entry("poster").get("sha256"));
});

it("wakes him on under four megabytes: the poster, the scenery, the manifest and his breathing", () => {
  const manifest = decodeManifest(JSON.parse(readFileSync(`${FOLDER}/sprites.json`, "utf8")));
  const first = ["poster.webp", "clearing.webp", "thicket.webp", "mossrock.webp", "ferns.webp", "sprites.json", ...Array.from({ length: manifest.frames.idle }, (_, index) => `spr_idle_${String(index).padStart(2, "0")}.webp`)];
  const bytes = first.reduce((sum, name) => sum + readFileSync(`${FOLDER}/${name}`).length, 0);
  // What a phone on mobile data fetches before he first moves. The whole of his art is more than three times this.
  expect(bytes).toBeLessThan(4_000_000);
  expect(readdirSync(FOLDER).filter(name => name.endsWith(".webp")).reduce((sum, name) => sum + readFileSync(`${FOLDER}/${name}`).length, 0)).toBeGreaterThan(3 * bytes);
});

it("ships the winter master, prompt, derived plates, and winter poster exactly as recorded", () => {
  const winterDir = "static/winter";
  const record: unknown = JSON.parse(readFileSync(`${winterDir}/provenance.json`, "utf8"));
  if (typeof record !== "object" || record === null) throw new Error("winter provenance.json must hold an object");
  const entries = new Map<string, unknown>(Object.entries(record));
  const field = (section: string, key: string): unknown => {
    const found = entries.get(section);
    if (typeof found !== "object" || found === null) throw new Error(`winter provenance.json has no ${section}`);
    return new Map<string, unknown>(Object.entries(found)).get(key);
  };
  expect(sha256(readFileSync(`${winterDir}/winter-clearing-master.jpg`))).toBe(field("master", "sha256"));
  expect(sha256(readFileSync(`${winterDir}/winter-clearing-prompt.txt`))).toBe(field("master", "promptSha256"));
  expect(sha256(readFileSync(`${winterDir}/winter-clearing.webp`))).toBe(field("clearing", "sha256"));
  expect(sha256(readFileSync(`${winterDir}/winter-clearing-tv.webp`))).toBe(field("clearingTv", "sha256"));
  expect(sha256(readFileSync(`${winterDir}/winter-clearing-tv-blur.webp`))).toBe(field("clearingTvBlur", "sha256"));
  expect(sha256(readFileSync(`${winterDir}/winter-poster.webp`))).toBe(field("poster", "sha256"));
  expect(readdirSync(winterDir).sort()).toEqual([
    "provenance.json",
    "winter-clearing-master.jpg",
    "winter-clearing-prompt.txt",
    "winter-clearing-tv-blur.webp",
    "winter-clearing-tv.webp",
    "winter-clearing.webp",
    "winter-poster.webp",
  ]);
  // Winter wakes on even fewer bytes than woodland (no summer cut-outs).
  const manifest = decodeManifest(JSON.parse(readFileSync(`${FOLDER}/sprites.json`, "utf8")));
  const winterWakeBytes = readFileSync(`${winterDir}/winter-poster.webp`).length
    + readFileSync(`${winterDir}/winter-clearing.webp`).length
    + Array.from({ length: manifest.frames.idle }, (_, index) => readFileSync(`${FOLDER}/spr_idle_${String(index).padStart(2, "0")}.webp`).length)
      .reduce((sum, n) => sum + n, 0);
  expect(winterWakeBytes).toBeLessThan(4_000_000);
});
