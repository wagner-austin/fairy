/**
 * Companion descriptor validation, immutable registry behavior, stage backing
 * scale, and static single-rAF / zero-species-conditional guards.
 */
import { existsSync, readdirSync, readFileSync } from "node:fs";
import { expect, it } from "vitest";

import { BEAR_COMPANION, BEAR_COMPANION_ID, BEAR_DESCRIPTOR, DEFAULT_COMPANIONS } from "../src/companions/bear.js";
import { LONGEST_FRAME, stageBackingScale } from "../src/companions/engine.js";
import { CompanionRegistry, parseCompanionDescriptor } from "../src/companions/registry.js";
import type { CompanionEntry, CompanionRuntime } from "../src/companions/registry.js";

function noopRuntime(): Promise<CompanionRuntime> {
  return Promise.resolve({
    loaded: Promise.resolve(),
    resize: (): void => {},
    stepAndDraw: (): void => {},
    onPointerDown: (): void => {},
    onPointerMove: (): void => {},
    onPointerRelease: (): void => {},
    onPause: (): void => {},
    dispose: (): void => {},
  });
}

it("registers only the validated bear descriptor in DEFAULT_COMPANIONS", () => {
  expect(BEAR_COMPANION_ID).toBe("bear");
  expect(LONGEST_FRAME).toBe(250);
  expect(DEFAULT_COMPANIONS.list()).toEqual([BEAR_DESCRIPTOR]);
  expect(DEFAULT_COMPANIONS.get("bear")).toEqual(BEAR_COMPANION);
  expect(BEAR_DESCRIPTOR).toEqual({
    id: "bear",
    assetRoot: "/bear",
    defaultTheme: "woodland",
    stageHeight: 720,
    balloons: { enabled: true, assetRoot: "/balloons" },
  });
});

it("validates strict companion descriptors and fails closed on invalid or unknown fields", () => {
  const validNoBalloons = parseCompanionDescriptor({
    id: "synthetic-owl",
    assetRoot: "/synthetic-owl",
    defaultTheme: "dusk",
    stageHeight: 1080,
    balloons: { enabled: false },
  });
  expect(validNoBalloons.balloons).toEqual({ enabled: false });

  expect(() => parseCompanionDescriptor(null)).toThrow("FAIRY_COMPANION_DESCRIPTOR:");
  expect(() => parseCompanionDescriptor("bear")).toThrow("FAIRY_COMPANION_DESCRIPTOR:");
  expect(() => parseCompanionDescriptor({ ...validNoBalloons, audio: { enabled: false } })).toThrow("FAIRY_COMPANION_DESCRIPTOR:");
  expect(() => parseCompanionDescriptor({ ...validNoBalloons, id: "Owl" })).toThrow("FAIRY_COMPANION_DESCRIPTOR: id:");
  expect(() => parseCompanionDescriptor({ ...validNoBalloons, assetRoot: "relative/path" })).toThrow("FAIRY_COMPANION_DESCRIPTOR: assetRoot:");
  expect(() => parseCompanionDescriptor({ ...validNoBalloons, assetRoot: "/trailing/" })).toThrow("FAIRY_COMPANION_DESCRIPTOR: assetRoot:");
  expect(() => parseCompanionDescriptor({ ...validNoBalloons, assetRoot: "/double//slash" })).toThrow("FAIRY_COMPANION_DESCRIPTOR: assetRoot:");
  expect(() => parseCompanionDescriptor({ ...validNoBalloons, defaultTheme: "" })).toThrow("FAIRY_COMPANION_DESCRIPTOR: defaultTheme:");
  expect(() => parseCompanionDescriptor({ ...validNoBalloons, stageHeight: 0 })).toThrow("FAIRY_COMPANION_DESCRIPTOR: stageHeight:");
  expect(() => parseCompanionDescriptor({ ...validNoBalloons, stageHeight: 720.5 })).toThrow("FAIRY_COMPANION_DESCRIPTOR: stageHeight:");
  expect(() => parseCompanionDescriptor({ ...validNoBalloons, stageHeight: 9000 })).toThrow("FAIRY_COMPANION_DESCRIPTOR: stageHeight:");
  expect(() => parseCompanionDescriptor({ ...validNoBalloons, balloons: { enabled: true } })).toThrow("FAIRY_COMPANION_DESCRIPTOR:");
  expect(() => parseCompanionDescriptor({ ...validNoBalloons, balloons: { enabled: false, assetRoot: "/balloons" } })).toThrow("FAIRY_COMPANION_DESCRIPTOR:");
});

it("keeps CompanionRegistry immutable and refuses duplicate or unknown ids", () => {
  const owl: CompanionEntry = {
    descriptor: parseCompanionDescriptor({
      id: "synthetic-owl",
      assetRoot: "/synthetic-owl",
      defaultTheme: "dusk",
      stageHeight: 1080,
      balloons: { enabled: false },
    }),
    mount: noopRuntime,
  };
  const extended = DEFAULT_COMPANIONS.withCompanion(owl);
  expect(DEFAULT_COMPANIONS.list().map(item => item.id)).toEqual(["bear"]);
  expect(extended.list().map(item => item.id)).toEqual(["bear", "synthetic-owl"]);
  expect(extended.get("synthetic-owl").descriptor).toEqual(owl.descriptor);

  expect(() => DEFAULT_COMPANIONS.get("synthetic-owl")).toThrow('FAIRY_COMPANION_UNKNOWN: Unknown companion "synthetic-owl".');
  expect(() => new CompanionRegistry([BEAR_COMPANION, BEAR_COMPANION])).toThrow('FAIRY_COMPANION_DUPLICATE: Duplicate companion "bear".');
  expect(() => extended.withCompanion(owl)).toThrow('FAIRY_COMPANION_DUPLICATE: Duplicate companion "synthetic-owl".');
});

it("computes clamped backing scale for any companion stage height", () => {
  expect(stageBackingScale(720, 1, 720)).toBe(1);
  expect(stageBackingScale(1080, 1, 1080)).toBe(1);
  expect(stageBackingScale(540, 3, 1080)).toBeCloseTo(1.5, 12);
  expect(stageBackingScale(1440, 3, 720)).toBe(2);
  expect(stageBackingScale(0, 2, 1080)).toBe(1);
});

it("keeps a single requestAnimationFrame owner in engine.ts, deletes bear/entry.ts, and keeps registry/engine free of species conditionals", () => {
  const srcRoot = new URL("../src/", import.meta.url);
  expect(existsSync(new URL("bear/entry.ts", srcRoot))).toBe(false);

  const rafOwners: string[] = [];
  for (const dir of ["bear", "companions"]) {
    const dirUrl = new URL(`${dir}/`, srcRoot);
    for (const file of readdirSync(dirUrl)) {
      if (!file.endsWith(".ts")) continue;
      const text = readFileSync(new URL(file, dirUrl), "utf8");
      if (/\brequestAnimationFrame\s*\(/.test(text)) rafOwners.push(`${dir}/${file}`);
    }
  }
  expect(rafOwners).toEqual(["companions/engine.ts"]);

  for (const sharedFile of ["companions/registry.ts", "companions/engine.ts"]) {
    const text = readFileSync(new URL(sharedFile, srcRoot), "utf8");
    expect(text, sharedFile).not.toMatch(/["']bear["']/);
    expect(text, sharedFile).not.toMatch(/from\s+["']\.\.?\/companions\/bear\.js["']/);
    expect(text, sharedFile).not.toMatch(/from\s+["']\.\.\/bear\/(director|layout|manifest|scene)\.js["']/);
  }
});
