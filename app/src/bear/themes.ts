/**
 * Canonical clearing theme registry (`woodland`, `winter`).
 *
 * Each theme declares its painted background plate, its behind/front cut-outs,
 * and its weather renderer so `Scene` and `loadArt` stay completely
 * data-driven with no per-theme dispatch branches.
 */
import { STAGE_HEIGHT, STAGE_WIDTH } from "../stage.js";
import { createSnowfield, drawSnowLayer, stepSnowfield } from "../winter/snow.js";
import { BEHIND, FRONT } from "./layout.js";
import type { Cutout, Prop } from "./layout.js";
import { drawLeaves, drawMotes } from "./scenery.js";

/** Default clearing theme used when markup omits an explicit theme (moonstone stays woodland). */
export const DEFAULT_THEME_ID = "woodland";

/** Built-in winter snowfield flake count matching `corvis-tv`. */
export const WINTER_SNOW_FLAKES = 72;

/** Weather layers drawn by a theme across one frame of `Scene.draw`. */
export interface ThemeWeather {
  /** Drawn right after the plate, behind any `behind` cut-outs, balloons, and the bear. */
  drawBack(c: CanvasRenderingContext2D, seconds: number): void;
  /** Drawn after `behind` cut-outs and before balloons and the bear. */
  drawMid(c: CanvasRenderingContext2D, seconds: number): void;
  /** Drawn after the bear, front heart balloon, and any `front` cut-outs. */
  drawFront(c: CanvasRenderingContext2D, seconds: number): void;
}

/** Cut-out placements behind and in front of the bear for one theme. */
export interface ThemeCutouts {
  readonly behind: readonly Cutout[];
  readonly front: readonly Cutout[];
}

/** One registered clearing theme. */
export interface ThemeSpec {
  readonly id: string;
  /** Plate file stem (without `.webp`), required to be non-empty. */
  readonly plate: string;
  /** Default folder holding the plate, or `null` to inherit `loadArt`'s bear folder. */
  readonly plateFolder: string | null;
  /** Behind and front cut-out placements. */
  readonly cutouts: ThemeCutouts;
  /** Factory producing a fresh per-Scene weather instance. */
  readonly createWeather: () => ThemeWeather;
}

function validateThemeSpec(spec: ThemeSpec): void {
  if (spec.id.trim() === "") {
    throw new Error("FAIRY_BEAR_THEME: Theme id must be non-empty.");
  }
  if (spec.plate.trim() === "") {
    throw new Error(`FAIRY_BEAR_THEME_PLATE: Theme "${spec.id}" is missing its plate.`);
  }
  if (spec.plateFolder !== null && spec.plateFolder.trim() === "") {
    throw new Error(`FAIRY_BEAR_THEME_PLATE: Theme "${spec.id}" is missing its plate folder.`);
  }
}

/** Unique cut-out props required by a theme, in declaration order. */
export function themeProps(spec: ThemeSpec): readonly Prop[] {
  const seen = new Set<Prop>();
  const ordered: Prop[] = [];
  for (const cutout of [...spec.cutouts.behind, ...spec.cutouts.front]) {
    if (!seen.has(cutout.prop)) {
      seen.add(cutout.prop);
      ordered.push(cutout.prop);
    }
  }
  return ordered;
}

/** Resolve the folder from which a theme's plate is fetched, failing closed on empty folders. */
export function resolvePlateFolder(
  spec: ThemeSpec,
  bearFolder: string,
  override?: string | undefined,
): string {
  const chosen = override ?? spec.plateFolder ?? bearFolder;
  if (chosen.trim() === "") {
    throw new Error(`FAIRY_BEAR_THEME_PLATE: Plate folder for theme "${spec.id}" must be non-empty.`);
  }
  return chosen;
}

function createWoodlandWeather(): ThemeWeather {
  return {
    drawBack(c: CanvasRenderingContext2D, seconds: number): void {
      drawMotes(c, seconds);
    },
    drawMid(c: CanvasRenderingContext2D, seconds: number): void {
      drawLeaves(c, seconds);
    },
    drawFront(): void {},
  };
}

function createWinterWeather(): ThemeWeather {
  const flakes = createSnowfield(WINTER_SNOW_FLAKES, STAGE_WIDTH, STAGE_HEIGHT);
  let lastSeconds = 0;
  return {
    drawBack(c: CanvasRenderingContext2D, seconds: number): void {
      const delta = seconds > lastSeconds ? seconds - lastSeconds : 0;
      lastSeconds = seconds;
      stepSnowfield(flakes, delta, seconds, STAGE_WIDTH, STAGE_HEIGHT);
      drawSnowLayer(c, flakes, "back");
    },
    drawMid(): void {},
    drawFront(c: CanvasRenderingContext2D): void {
      drawSnowLayer(c, flakes, "front");
    },
  };
}

/** Built-in woodland clearing theme (moonstone default). */
export const WOODLAND_THEME: ThemeSpec = {
  id: "woodland",
  plate: "clearing",
  plateFolder: null,
  cutouts: { behind: BEHIND, front: FRONT },
  createWeather: createWoodlandWeather,
};

/** Built-in winter clearing theme with two-layer falling snow and no summer cut-outs. */
export const WINTER_THEME: ThemeSpec = {
  id: "winter",
  plate: "winter-clearing",
  plateFolder: "/winter",
  cutouts: { behind: [], front: [] },
  createWeather: createWinterWeather,
};

/** Immutable validated registry mapping theme ids to `ThemeSpec` definitions. */
export class ThemeRegistry {
  private readonly entries: ReadonlyMap<string, ThemeSpec>;

  constructor(specs: readonly ThemeSpec[]) {
    const entries = new Map<string, ThemeSpec>();
    for (const spec of specs) {
      validateThemeSpec(spec);
      if (entries.has(spec.id)) {
        throw new Error(`FAIRY_BEAR_THEME_DUPLICATE: Duplicate theme "${spec.id}".`);
      }
      entries.set(spec.id, spec);
    }
    this.entries = entries;
  }

  /** Look up one registered theme, throwing `FAIRY_BEAR_THEME` when unknown. */
  get(id: string): ThemeSpec {
    const spec = this.entries.get(id);
    if (spec === undefined) {
      throw new Error(`FAIRY_BEAR_THEME: Unknown theme "${id}".`);
    }
    return spec;
  }

  /** All registered themes in declaration order. */
  list(): readonly ThemeSpec[] {
    return [...this.entries.values()];
  }

  /** Return a new registry adding `spec` without mutating this registry. */
  withTheme(spec: ThemeSpec): ThemeRegistry {
    return new ThemeRegistry([...this.entries.values(), spec]);
  }
}

/** Canonical theme registry shared by `loadArt`, `startCompanion`, and `openBear`. */
export const DEFAULT_THEMES: ThemeRegistry = new ThemeRegistry([WOODLAND_THEME, WINTER_THEME]);
