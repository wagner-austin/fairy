/**
 * Strict companion descriptor schema and immutable registry.
 *
 * Every companion page (Bear today, Emma's Parker and future companions next)
 * declares only the validated fields read by the runtime today (`id`,
 * `assetRoot`, `defaultTheme`, `stageHeight`, `balloons`) and mounts through
 * one shared engine (`engine.ts`) with zero species conditionals.
 */
import { z } from "zod";

import type { BalloonArt } from "../balloons/scene.js";
import type { ThemeRegistry } from "../bear/themes.js";

const slug = z.string().regex(/^[a-z][a-z0-9-]*$/, "must be a lowercase slug");
const assetPath = z.string().regex(/^(\/[a-z0-9][a-z0-9_-]*)+$/, "must be a root-relative path without a trailing or double slash");
const stageHeight = z.number().int().positive().max(8192);

const balloonsEnabledSchema = z.object({
  enabled: z.literal(true),
  assetRoot: assetPath,
}).strict().readonly();

const balloonsDisabledSchema = z.object({
  enabled: z.literal(false),
}).strict().readonly();

const balloonsSchema = z.discriminatedUnion("enabled", [
  balloonsEnabledSchema,
  balloonsDisabledSchema,
]);

/** Strict external schema for one companion descriptor. */
export const CompanionDescriptorSchema = z.object({
  id: slug,
  assetRoot: assetPath,
  defaultTheme: slug,
  stageHeight,
  balloons: balloonsSchema,
}).strict().readonly();

/** Validated, immutable companion descriptor. */
export type CompanionDescriptor = z.infer<typeof CompanionDescriptorSchema>;

/** Context handed by the shared engine to one companion's mount factory. */
export interface CompanionMountContext {
  readonly descriptor: CompanionDescriptor;
  readonly canvas: HTMLCanvasElement;
  readonly progress: (got: number, all: number) => void;
  readonly random: () => number;
  readonly assetVersion: string;
  readonly theme?: string | undefined;
  readonly plateFolder?: string | undefined;
  readonly themes?: ThemeRegistry | undefined;
  readonly signal: AbortSignal;
}

/**
 * One mounted companion instance driven exclusively by `engine.ts`'s animation
 * loop and DOM event listeners (never its own `requestAnimationFrame` loop).
 */
export interface CompanionRuntime {
  /** Settles once every deferred asset has arrived. */
  readonly loaded: Promise<void>;
  /** Resize canvas backing store for `scale` canvas pixels per stage pixel. */
  resize(scale: number): void;
  /** Advance simulation by bounded `deltaMs` and draw at `elapsedSeconds`. */
  stepAndDraw(deltaMs: number, elapsedSeconds: number): void;
  onPointerDown(event: PointerEvent, elapsedSeconds: number): void;
  onPointerMove(event: PointerEvent): void;
  onPointerRelease(event: PointerEvent, elapsedSeconds: number): void;
  /** Release active gestures when the window blurs or hides. */
  onPause(elapsedSeconds: number): void;
  /** Optional balloon attachment hook when `descriptor.balloons.enabled` is true. */
  readonly addBalloons?: ((art: BalloonArt, elapsedSeconds: number) => void) | undefined;
  /** Release companion-owned resources on page teardown. */
  dispose(): void;
}

/** One companion registration combining its descriptor and mount factory. */
export interface CompanionEntry {
  readonly descriptor: CompanionDescriptor;
  readonly mount: (context: CompanionMountContext) => Promise<CompanionRuntime>;
}

/**
 * Validate raw input against `CompanionDescriptorSchema`, failing closed with
 * `FAIRY_COMPANION_DESCRIPTOR` on missing, invalid, or unknown keys.
 */
export function parseCompanionDescriptor(raw: unknown): CompanionDescriptor {
  const parsed = CompanionDescriptorSchema.safeParse(raw);
  if (!parsed.success) {
    const details = parsed.error.issues
      .map(issue => (issue.path.length > 0 ? `${issue.path.map(String).join(".")}: ${issue.message}` : issue.message))
      .join("; ");
    throw new Error(`FAIRY_COMPANION_DESCRIPTOR: ${details}`);
  }
  return parsed.data;
}

/** Immutable validated registry mapping companion ids to `CompanionEntry` registrations. */
export class CompanionRegistry {
  private readonly entries: ReadonlyMap<string, CompanionEntry>;

  constructor(entries: readonly CompanionEntry[]) {
    const map = new Map<string, CompanionEntry>();
    for (const entry of entries) {
      const descriptor = parseCompanionDescriptor(entry.descriptor);
      if (map.has(descriptor.id)) {
        throw new Error(`FAIRY_COMPANION_DUPLICATE: Duplicate companion "${descriptor.id}".`);
      }
      map.set(descriptor.id, { descriptor, mount: entry.mount });
    }
    this.entries = map;
  }

  /** Look up one registered companion, throwing `FAIRY_COMPANION_UNKNOWN` when absent. */
  get(id: string): CompanionEntry {
    const entry = this.entries.get(id);
    if (entry === undefined) {
      throw new Error(`FAIRY_COMPANION_UNKNOWN: Unknown companion "${id}".`);
    }
    return entry;
  }

  /** All registered companion descriptors in declaration order. */
  list(): readonly CompanionDescriptor[] {
    return [...this.entries.values()].map(entry => entry.descriptor);
  }

  /** Return a new registry adding `entry` without mutating this registry. */
  withCompanion(entry: CompanionEntry): CompanionRegistry {
    return new CompanionRegistry([...this.entries.values(), entry]);
  }
}
