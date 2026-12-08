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
  // Its style reference is the archived woodland painting under assets/bear-sources/.
  expect(sha256(readFileSync("../assets/bear-sources/background.png"))).toBe(master.get("referenceSha256"));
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
  // Nothing else is in the folder: the plate, its master and prompt, the cut-outs, the poster, the manifest, this record, and the pictures.
  expect(readdirSync(FOLDER).filter(name => !name.startsWith("spr_")).sort()).toEqual(["clearing-master.png", "clearing-prompt.txt", "clearing.webp", "grasses.webp", "mushroom.webp", "poster.webp", "provenance.json", "rock.webp", "sprites.json"]);
});

it("ships the cut-outs as recorded, each made from its archived source painting, and the poster as recorded", () => {
  for (const name of ["mushroom", "rock", "grasses"]) {
    const cutout = entry(name);
    expect(sha256(readFileSync(`${FOLDER}/${name}.webp`)), name).toBe(cutout.get("sha256"));
    expect(cutout.get("source"), name).toBe(`../../../assets/bear-sources/${name}.png`);
    expect(sha256(readFileSync(`../assets/bear-sources/${name}.png`)), name).toBe(cutout.get("sourceSha256"));
  }
  expect(sha256(readFileSync(`${FOLDER}/poster.webp`))).toBe(entry("poster").get("sha256"));
});

it("wakes him on under four megabytes: the poster, the scenery, the manifest and his breathing", () => {
  const manifest = decodeManifest(JSON.parse(readFileSync(`${FOLDER}/sprites.json`, "utf8")));
  const first = ["poster.webp", "clearing.webp", "mushroom.webp", "rock.webp", "grasses.webp", "sprites.json", ...Array.from({ length: manifest.frames.idle }, (_, index) => `spr_idle_${String(index).padStart(2, "0")}.webp`)];
  const bytes = first.reduce((sum, name) => sum + readFileSync(`${FOLDER}/${name}`).length, 0);
  // What a phone on mobile data fetches before he first moves. The whole of his art is more than three times this.
  expect(bytes).toBeLessThan(4_000_000);
  expect(readdirSync(FOLDER).filter(name => name.endsWith(".webp")).reduce((sum, name) => sum + readFileSync(`${FOLDER}/${name}`).length, 0)).toBeGreaterThan(3 * bytes);
});
