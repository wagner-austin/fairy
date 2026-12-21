/** The clearing's layout: a touch lands where it was made, on him or off him, and the canvas holds the pixels its screen needs. */
import { readFileSync } from "node:fs";
import { expect, it } from "vitest";

import { Posture } from "../src/bear/director.js";
import { BEAR_ATTACH_RADIUS, BEAR_HEIGHT, BEHIND, FRONT, GROUND, GROUND_Y, backingScale, bearAttachPoint, carryPawPoint, idleCarryPawPoint, pawStagePoint, stagePoint, touchesBear } from "../src/bear/layout.js";
import { Clip, decodeManifest } from "../src/bear/manifest.js";
import { STAGE_HEIGHT, STAGE_WIDTH } from "../src/stage.js";

it("turns a touch on the canvas into a stage point at any size and place", () => {
  // The stage one to one at the window's corner.
  expect(stagePoint(400, 180, { left: 0, top: 0, width: 1600, height: 720 })).toEqual({ x: 400, y: 180 });
  // The S23's landscape page: the stage 824 wide and 370.8 tall, 6.6 down.
  const middle = stagePoint(412, 192, { left: 0, top: 6.6, width: 824, height: 370.8 });
  expect(middle.x).toBeCloseTo(800, 9);
  expect(middle.y).toBeCloseTo(360, 9);
  // A phone held upright: the stage 412 wide, 332.3 down the page.
  const corner = stagePoint(412, 332.3 + 185.4, { left: 0, top: 332.3, width: 412, height: 185.4 });
  expect(corner.x).toBeCloseTo(1600, 9);
  expect(corner.y).toBeCloseTo(720, 9);
});

it("counts a touch as on the bear from just under his feet to just over his ears, and not beside him", () => {
  // He is 320 tall and about 0.7 of that across his arms: his ears are at 352 and his belly near 530.
  expect([BEAR_HEIGHT, GROUND_Y]).toEqual([320, 672]);
  for (const x of [620, 520, 720]) {
    expect(touchesBear({ x, y: 530 }, 620), `belly ${String(x)}`).toBe(true);
    expect(touchesBear({ x, y: 345 }, 620), `ears ${String(x)}`).toBe(true);
    expect(touchesBear({ x, y: 685 }, 620), `feet ${String(x)}`).toBe(true);
  }
  for (const point of [{ x: 620, y: 330 }, { x: 620, y: 695 }, { x: 500, y: 530 }, { x: 740, y: 530 }]) expect(touchesBear(point, 620), JSON.stringify(point)).toBe(false);
  // He is found where he stands, not where he started.
  expect(touchesBear({ x: 620, y: 530 }, 1200)).toBe(false);
  expect(touchesBear({ x: 1200, y: 530 }, 1200)).toBe(true);
});

it("draws one canvas pixel for each stage pixel on the touchscreen and up to two on a denser screen", () => {
  // The touchscreen: 720 pixels tall, one device pixel each.
  expect(backingScale(720, 1)).toBe(1);
  // The S23 on its side: 370.8 CSS pixels tall at 3.75 device pixels each is 1390.5 device pixels.
  expect(backingScale(370.8, 3.75)).toBeCloseTo(1390.5 / 720, 12);
  // A denser or larger screen still gets two, and a small window or a canvas not yet laid out gets one.
  expect(backingScale(1440, 3)).toBe(2);
  expect(backingScale(185.4, 1)).toBe(1);
  expect(backingScale(0, 3.75)).toBe(1);
});

it("keeps him and everything round him on the stage", () => {
  expect([STAGE_WIDTH, STAGE_HEIGHT]).toEqual([1600, 720]);
  expect(GROUND.bearHeight).toBe(BEAR_HEIGHT);
  expect(GROUND.left).toBeLessThan(GROUND.start);
  expect(GROUND.start).toBeLessThan(GROUND.right);
  // Half his width inside either edge, so his whole body stays on the stage wherever he walks.
  expect(GROUND.left).toBeGreaterThanOrEqual(BEAR_HEIGHT * 0.36);
  expect(GROUND.right).toBeLessThanOrEqual(STAGE_WIDTH - BEAR_HEIGHT * 0.36);
  expect(GROUND_Y).toBeLessThan(STAGE_HEIGHT);
  for (const cutout of [...BEHIND, ...FRONT]) {
    expect(cutout.x).toBeGreaterThan(0);
    expect(cutout.x).toBeLessThan(STAGE_WIDTH);
    expect(cutout.period).toBeGreaterThan(0);
  }
  // What stands behind him is rooted above his feet's line, and what stands in front below it.
  for (const cutout of BEHIND) expect(cutout.y).toBeLessThanOrEqual(GROUND_Y);
  for (const cutout of FRONT) expect(cutout.y).toBeGreaterThan(GROUND_Y);
});

it("computes posture-aware bear attach centers and carry paw fallbacks cleanly", () => {
  expect(BEAR_ATTACH_RADIUS).toBe(160);
  const standing = bearAttachPoint(620, Posture.Standing);
  const sitting = bearAttachPoint(620, Posture.Sitting);
  expect(standing.x).toBe(620);
  expect(sitting.x).toBe(620);
  expect(sitting.y).toBeGreaterThan(standing.y);

  const manifest = decodeManifest(JSON.parse(readFileSync(new URL("../static/bear/sprites.json", import.meta.url), "utf8")));
  const idlePaw = idleCarryPawPoint(620, manifest);
  expect(carryPawPoint(620, manifest, { clip: Clip.Idle, picture: 0, travel: 0 })).toEqual(idlePaw);
  const walkShot = { clip: Clip.CarryWalkRight, picture: 3, travel: 0 };
  expect(carryPawPoint(620, manifest, walkShot)).toEqual(pawStagePoint(620, manifest, walkShot));
  const emptyCarry = { ...manifest, pawAnchors: { ...manifest.pawAnchors, carryIdle: [] } };
  expect(() => idleCarryPawPoint(620, emptyCarry)).toThrow("FAIRY_BEAR_PAW_ANCHOR");
});
