/** Unit tests for the canonical clearing theme registry, winter load queue, and fail-closed invariants. */
import { describe, expect, it } from "vitest";

import { Prop } from "../src/bear/layout.js";
import { BEAR_MANIFEST, LATER_CLIPS, buildLoadQueue, loadArt } from "../src/bear/scene.js";
import type { PictureLoader } from "../src/bear/scene.js";
import {
  DEFAULT_THEMES,
  DEFAULT_THEME_ID,
  ThemeRegistry,
  WINTER_THEME,
  WOODLAND_THEME,
  resolvePlateFolder,
  themeProps,
} from "../src/bear/themes.js";
import type { ThemeSpec } from "../src/bear/themes.js";

function fakeImage(label: string): HTMLImageElement {
  const stub: unknown = { label };
  return Object.assign(Object.create(null), stub);
}

describe("clearing theme registry", () => {
  it("declares woodland and winter themes with their plates, cut-outs, and weather", () => {
    expect(DEFAULT_THEME_ID).toBe("woodland");
    expect(DEFAULT_THEMES.list().map(spec => spec.id)).toEqual(["woodland", "winter"]);
    expect(DEFAULT_THEMES.get("woodland")).toBe(WOODLAND_THEME);
    expect(DEFAULT_THEMES.get("winter")).toBe(WINTER_THEME);
    expect(themeProps(WOODLAND_THEME)).toEqual([Prop.Thicket, Prop.MossRock, Prop.Ferns]);
    expect(themeProps(WINTER_THEME)).toEqual([]);
    expect(resolvePlateFolder(WOODLAND_THEME, "/bear")).toBe("/bear");
    expect(resolvePlateFolder(WINTER_THEME, "/bear")).toBe("/winter");
    expect(resolvePlateFolder(WINTER_THEME, "/bear", "/bear")).toBe("/bear");
  });

  it("fails closed on unknown themes, duplicates, blank folders, and removing the winter plate", () => {
    expect(() => DEFAULT_THEMES.get("unknown")).toThrow('FAIRY_BEAR_THEME: Unknown theme "unknown".');
    expect(() => new ThemeRegistry([WOODLAND_THEME, WOODLAND_THEME])).toThrow(
      'FAIRY_BEAR_THEME_DUPLICATE: Duplicate theme "woodland".',
    );
    expect(() => new ThemeRegistry([{ ...WINTER_THEME, id: "  " }])).toThrow(
      "FAIRY_BEAR_THEME: Theme id must be non-empty.",
    );
    // Broken-invariant test: removing the winter plate from the registry fails.
    expect(() => new ThemeRegistry([WOODLAND_THEME, { ...WINTER_THEME, plate: "" }])).toThrow(
      'FAIRY_BEAR_THEME_PLATE: Theme "winter" is missing its plate.',
    );
    expect(() => new ThemeRegistry([WOODLAND_THEME, { ...WINTER_THEME, plateFolder: " " }])).toThrow(
      'FAIRY_BEAR_THEME_PLATE: Theme "winter" is missing its plate folder.',
    );
    expect(() => resolvePlateFolder(WINTER_THEME, "/bear", " ")).toThrow(
      'FAIRY_BEAR_THEME_PLATE: Plate folder for theme "winter" must be non-empty.',
    );
    expect(() => resolvePlateFolder(WOODLAND_THEME, " ")).toThrow(
      'FAIRY_BEAR_THEME_PLATE: Plate folder for theme "woodland" must be non-empty.',
    );
    const withoutWinter = new ThemeRegistry([WOODLAND_THEME]);
    expect(() => withoutWinter.get("winter")).toThrow('FAIRY_BEAR_THEME: Unknown theme "winter".');
  });

  it("queues winter with its plate and zero summer cut-outs, and supports a synthetic theme with no other edit", async () => {
    const totalFrames = Object.values(BEAR_MANIFEST.frames).reduce((sum, count) => sum + count, 0);
    const winterQueue = buildLoadQueue(BEAR_MANIFEST, WINTER_THEME);
    expect(winterQueue).toHaveLength(1 + totalFrames);
    expect(winterQueue[0]).toEqual({
      kind: "plate",
      name: "winter-clearing",
      folder: "/winter",
      priority: "high",
    });
    expect(winterQueue.some(item => item.kind === "prop")).toBe(false);

    const hostedQueue = buildLoadQueue(BEAR_MANIFEST, WINTER_THEME, "/bear", "/bear");
    expect(hostedQueue[0]).toEqual({
      kind: "plate",
      name: "winter-clearing",
      folder: "/bear",
      priority: "high",
    });

    const synthetic: ThemeSpec = {
      id: "aurora-synthetic",
      plate: "aurora-plate",
      plateFolder: "/aurora",
      cutouts: {
        behind: [{ prop: Prop.MossRock, height: 180, pivotX: 0.5, pivotY: 0.95, x: 900, y: 660, sway: 0, period: 1, mirrored: false }],
        front: [],
      },
      createWeather: () => ({ drawBack: (): void => {}, drawMid: (): void => {}, drawFront: (): void => {} }),
    };
    const extended = DEFAULT_THEMES.withTheme(synthetic);
    const urls: string[] = [];
    const loader: PictureLoader = async url => {
      urls.push(url);
      return fakeImage(url);
    };
    const { art, rest } = await loadArt(() => undefined, "/bear", "abc", BEAR_MANIFEST, loader, {
      theme: "aurora-synthetic",
      themes: extended,
    });
    await rest;
    expect(art.theme.id).toBe("aurora-synthetic");
    expect(urls[0]).toBe("/aurora/aurora-plate.webp?v=abc");
    expect(urls[1]).toBe("/bear/mossrock.webp?v=abc");
    expect(urls.some(u => u.includes("thicket") || u.includes("ferns") || u.includes("/clearing.webp"))).toBe(false);
    expect(art.props.size).toBe(1);
    expect(art.props.has(Prop.MossRock)).toBe(true);
    expect(art.frames.size).toBe(1 + LATER_CLIPS.length);
  });
});
