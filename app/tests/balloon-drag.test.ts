import { readFileSync } from "node:fs";
import { expect, it } from "vitest";
import { HeartTether, clampHeartPosition, clampStagePoint, withinAttachRadius } from "../src/balloons/drag.js";
import type { BearDropTarget, BodySize, StageBounds } from "../src/balloons/drag.js";
import { clearingLayout } from "../src/balloons/layout.js";
import { balloonManifest } from "../src/balloons/manifest.js";
import { BalloonWorld } from "../src/balloons/physics.js";
import { ROPE_SEGMENTS } from "../src/balloons/string.js";
import { BEAR_ATTACH_RADIUS, bearAttachPoint } from "../src/bear/layout.js";
import { Posture } from "../src/bear/director.js";
import { block, fixture, heartBlock } from "./balloons-fixture.js";

const STAGE: StageBounds = { width: 1600, height: 720 };
const HEART_SIZE: BodySize = { width: 140, height: 180 };

function stepWorld(world: BalloonWorld, seconds: number): void {
  const steps = Math.round(seconds * 120);
  for (let i = 0; i < steps; i += 1) world.advance(1 / 120);
}

function realWorld(wind = 1): BalloonWorld {
  const manifest = clearingLayout(balloonManifest.parse(
    JSON.parse(readFileSync(new URL("../../assets/balloons/sprites.json", import.meta.url), "utf8")),
  ));
  return new BalloonWorld(manifest, wind);
}

it("clamps finite stage and heart coordinates, rejects non-finite points, and evaluates bear attach radius fail-closed", () => {
  expect(clampStagePoint({ x: -25, y: 900 }, STAGE)).toEqual({ x: 0, y: 720 });
  expect(clampStagePoint({ x: 2000, y: -10 }, STAGE)).toEqual({ x: 1600, y: 0 });
  expect(clampStagePoint({ x: 400, y: 300 }, STAGE)).toEqual({ x: 400, y: 300 });
  expect(() => clampStagePoint({ x: Number.NaN, y: 100 }, STAGE)).toThrow("FAIRY_BALLOON_POINT");
  expect(() => clampStagePoint({ x: 100, y: Infinity }, STAGE)).toThrow("FAIRY_BALLOON_POINT");

  expect(clampHeartPosition({ x: -40, y: 700 }, HEART_SIZE, STAGE)).toEqual({ x: 0, y: 540 });
  expect(clampHeartPosition({ x: 1580, y: -20 }, HEART_SIZE, STAGE)).toEqual({ x: 1460, y: 0 });
  expect(clampHeartPosition({ x: 500, y: 200 }, HEART_SIZE, STAGE)).toEqual({ x: 500, y: 200 });
  expect(() => clampHeartPosition({ x: Number.NaN, y: 100 }, HEART_SIZE, STAGE)).toThrow("FAIRY_BALLOON_POINT");
  expect(() => clampHeartPosition({ x: 100, y: -Infinity }, HEART_SIZE, STAGE)).toThrow("FAIRY_BALLOON_POINT");

  const center = { x: 620, y: 506 };
  expect(withinAttachRadius({ x: 620, y: 506 }, center, 160)).toBe(true);
  expect(withinAttachRadius({ x: 780, y: 506 }, center, 160)).toBe(true);
  expect(withinAttachRadius({ x: 780.5, y: 506 }, center, 160)).toBe(false);
  expect(withinAttachRadius({ x: 620, y: 506 }, center, 0)).toBe(false);
  expect(withinAttachRadius({ x: 620, y: 506 }, center, -10)).toBe(false);
  expect(withinAttachRadius({ x: 620, y: 506 }, center, Number.NaN)).toBe(false);
});

it("enforces HeartTether single-owner rules for body/string drag, tap release only on pointerup, clamping, and cancel", () => {
  const tether = new HeartTether();
  const bearCenter = bearAttachPoint(620, Posture.Standing);
  const paw = { x: 525, y: 553 };
  const target: BearDropTarget = { center: bearCenter, radius: BEAR_ATTACH_RADIUS, canAttach: true, paw };

  expect(tether.mode).toBe("free");
  expect(tether.anchorPoint).toBeNull();
  expect(tether.isHeldByBear).toBe(false);
  expect(tether.moveDrag(1, { x: 300, y: 300 }, STAGE)).toBe(false);
  expect(tether.endDrag(1, { x: 100, y: 100 }, HEART_SIZE, STAGE, target)).toBe("none");
  expect(tether.cancelAllDrags({ x: 100, y: 100 }, HEART_SIZE, STAGE)).toBe("none");
  expect(tether.releaseFromBear()).toBe(false);
  tether.finishReturn();
  tether.guideAcquiringPaw(paw);
  tether.updateCarriedPaw(paw);

  // Grab string from free, ignore secondary pointer grabs/moves/releases, attach using final pointerup dropPoint.
  expect(tether.grabString(1, 8, { x: 1380, y: 450 }, STAGE)).toBe(true);
  expect(tether.mode).toBe("dragging");
  expect(tether.grabString(2, 6, { x: 1380, y: 400 }, STAGE)).toBe(false);
  expect(tether.grabBody(2, { x: 1380, y: 200 }, { x: 1310, y: 110 }, STAGE)).toBe(false);
  expect(tether.moveDrag(2, { x: 500, y: 500 }, STAGE)).toBe(false);
  expect(tether.endDrag(2, { x: 1310, y: 110 }, HEART_SIZE, STAGE, target, bearCenter, [], true)).toBe("none");
  expect(tether.mode).toBe("dragging");
  expect(tether.moveDrag(1, { x: 1384, y: 452 }, STAGE)).toBe(true); // < 12px threshold
  expect(tether.moveDrag(1, { x: 1200, y: 450 }, STAGE)).toBe(true); // >= 12px threshold
  expect(tether.endDrag(1, { x: 1130, y: 150 }, HEART_SIZE, STAGE, target, bearCenter, [], true)).toBe("attached");
  expect(tether.mode).toBe("carried");
  expect(tether.isHeldByBear).toBe(true);
  expect(tether.anchorPoint).toBeNull();

  // Short tap on carried heart body releases home ONLY when allowTapRelease = true (actual pointerup).
  expect(tether.grabBody(3, { x: 525, y: 260 }, { x: 455, y: 170 }, STAGE)).toBe(true);
  // Cancel / lostpointercapture (allowTapRelease = false, dropTarget = null) NEVER releases home; anchors clamped.
  expect(tether.endDrag(3, { x: 455, y: 170 }, HEART_SIZE, STAGE, null, null, [], false)).toBe("anchored");
  expect(tether.mode).toBe("anchored");
  expect(tether.anchorPoint).toEqual({ x: 455, y: 170 });
  // Idempotent follow-up lostpointercapture does nothing.
  expect(tether.endDrag(3, { x: 455, y: 170 }, HEART_SIZE, STAGE, target, bearCenter, [], true)).toBe("none");

  // Re-attach via extraAttachPoints (body held above bear while hanging tail enters bear radius).
  expect(tether.grabBody(4, { x: 540, y: 240 }, { x: 470, y: 150 }, STAGE)).toBe(true);
  expect(tether.endDrag(4, { x: 470, y: 150 }, HEART_SIZE, STAGE, target, { x: 560, y: 240 }, [{ x: 560, y: 500 }], true)).toBe("attached");
  expect(tether.mode).toBe("carried");

  // Actual pointerup short tap on carried heart body releases home.
  expect(tether.grabBody(5, { x: 525, y: 260 }, { x: 455, y: 170 }, STAGE)).toBe(true);
  expect(tether.endDrag(5, { x: 455, y: 170 }, HEART_SIZE, STAGE, target, { x: 528, y: 262 }, [], true)).toBe("released-heart");
  expect(tether.mode).toBe("returning");
  tether.finishReturn();
  expect(tether.mode).toBe("free");

  // Moving >= 12px on final pointerup of a carried heart body counts as drag, not tap release, and canAttach=false fails closed.
  tether.attachToPaw(paw);
  expect(tether.grabBody(6, { x: 525, y: 260 }, { x: 455, y: 170 }, STAGE)).toBe(true);
  expect(tether.endDrag(6, { x: 455, y: 170 }, HEART_SIZE, STAGE, { ...target, canAttach: false }, { x: 545, y: 260 }, [], true)).toBe("anchored");
  expect(tether.mode).toBe("anchored");
  expect(tether.anchorPoint).toEqual({ x: 475, y: 170 });

  // cancelAllDrags clamps body anchors by heart dimensions and string anchors by heart top-left.
  expect(tether.grabBody(7, { x: 1550, y: 690 }, { x: 1520, y: 650 }, STAGE)).toBe(true);
  expect(tether.cancelAllDrags({ x: 1520, y: 650 }, HEART_SIZE, STAGE)).toBe("anchored");
  expect(tether.anchorPoint).toEqual({ x: 1460, y: 540 });

  expect(tether.grabString(8, 9, { x: 1550, y: 690 }, STAGE)).toBe(true);
  expect(tether.cancelAllDrags({ x: -30, y: 610 }, HEART_SIZE, STAGE)).toBe("anchored");
  expect(tether.anchorPoint).toEqual({ x: 0, y: 540 });
});

it("drags by heart body or string, leaves anchored string hanging and swaying freely, attaches near bear, and re-drags from both states", () => {
  const world = realWorld(1);
  const rope = world.rope;
  const heart = world.heartBody();
  if (rope === null || heart === null) throw new Error("Missing real heart");
  stepWorld(world, 0.3);

  const bearCenter = bearAttachPoint(620, Posture.Standing);
  const paw = { x: 525, y: 553 };
  const bearTarget: BearDropTarget = { center: bearCenter, radius: BEAR_ATTACH_RADIUS, canAttach: true, paw };

  // Letters still push normally and empty space returns none.
  expect(world.tapDown(2, { x: 110, y: 100 })).toBe("pushed");
  expect(world.heartState).toBe("free");
  expect(world.release(2)).toBe("none");
  expect(world.tapDown(3, { x: 100, y: 650 })).toBe("none");
  expect(world.heartState).toBe("free");

  // 1) Grab the heart BODY directly from free state and drag it to open meadow -> anchors at drop spot.
  const heartCenter0 = { x: heart.x + heart.letter.width / 2, y: heart.y + heart.letter.height / 2 };
  expect(world.tapDown(10, heartCenter0)).toBe("grabbed-heart");
  expect(world.heartState).toBe("dragging");

  // Secondary pointer touching body, string, moving over dragged heart, or releasing cannot hijack or push pointer 10.
  expect(world.tapDown(11, heartCenter0)).toBe("none");
  const midWhileDrag = rope.points()[6];
  if (midWhileDrag === undefined) throw new Error("Missing mid node");
  expect(world.tapDown(12, midWhileDrag)).toBe("none");
  world.pointer(12, heartCenter0);
  stepWorld(world, 0.05);
  expect(world.release(12, bearTarget, bearCenter, true)).toBe("none");
  expect(world.heartState).toBe("dragging");

  const bodyDrop = { x: 1080, y: 290 };
  world.pointer(10, bodyDrop);
  stepWorld(world, 0.45);
  expect(world.release(10, bearTarget, bodyDrop, true)).toBe("anchored");
  expect(world.heartState).toBe("anchored");
  expect(world.anchorPoint).not.toBeNull();
  expect(Math.abs(Number(world.status().anchorX) - bodyDrop.x)).toBeLessThan(6);
  expect(Math.abs(Number(world.status().anchorY) - bodyDrop.y)).toBeLessThan(6);

  // Anchored balloon stays near drop anchor, is not auto-acquired, and its loose string hangs and sways under gravity.
  expect(world.canAcquire(bodyDrop.x, bodyDrop.y + 200)).toBe(false);
  stepWorld(world, 1.2);
  const knotAfterDrop = world.heartKnotPoint();
  if (knotAfterDrop === null) throw new Error("Missing anchored knot");
  const tail1 = rope.tailPoint();
  expect(rope.spline().held).toBe(false);
  expect(tail1.y).toBeGreaterThan(knotAfterDrop.y + 180);
  expect(Math.abs(heart.x + heart.letter.width / 2 - bodyDrop.x)).toBeLessThan(30);
  // Loose string sways horizontally under breeze rather than staying frozen in mid-air.
  let minTailX = tail1.x;
  let maxTailX = tail1.x;
  for (let i = 0; i < 240; i += 1) {
    world.advance(1 / 120);
    const tail = rope.tailPoint();
    minTailX = Math.min(minTailX, tail.x);
    maxTailX = Math.max(maxTailX, tail.x);
  }
  expect(maxTailX - minTailX).toBeGreaterThan(5);
  expect(world.heartState).toBe("anchored");
  expect(Math.abs(heart.x + heart.letter.width / 2 - bodyDrop.x)).toBeLessThan(30);

  // 2) Re-drag from anchored state by the STRING to another open spot: tail drops freely under gravity after release.
  const anchoredNode = rope.points()[7];
  if (anchoredNode === undefined) throw new Error("Missing anchored string node");
  expect(world.tapDown(13, anchoredNode)).toBe("grabbed-string");
  expect(world.heartState).toBe("dragging");
  // Pull string sideways and upward so the tail is lifted during drag.
  const liftedStringPoint = { x: 940, y: 280 };
  world.pointer(13, liftedStringPoint);
  stepWorld(world, 0.4);
  const heartCenterBeforeRelease = { x: heart.x + heart.letter.width / 2, y: heart.y + heart.letter.height / 2 };
  expect(world.release(13, bearTarget, liftedStringPoint, true)).toBe("anchored");
  expect(world.heartState).toBe("anchored");
  stepWorld(world, 1.0);
  const knotAfterStringDrop = world.heartKnotPoint();
  if (knotAfterStringDrop === null) throw new Error("Missing knot after string drop");
  // Heart stays where it was when released, while the loose string hangs down below the knot (not pinned at y=280!).
  expect(Math.abs(heart.x + heart.letter.width / 2 - heartCenterBeforeRelease.x)).toBeLessThan(25);
  expect(rope.tailPoint().y).toBeGreaterThan(knotAfterStringDrop.y + 180);

  // 3) Re-drag from anchored state by the BODY so the hanging string lands in the bear's attach radius -> attaches smoothly.
  const anchoredHeartCenter = { x: heart.x + heart.letter.width / 2, y: heart.y + heart.letter.height / 2 };
  expect(world.tapDown(14, anchoredHeartCenter)).toBe("grabbed-heart");
  world.pointer(14, { x: 580, y: 360 });
  stepWorld(world, 0.6);
  const tipBeforeAttach = rope.tailPoint();
  const knotBeforeAttach = world.heartKnotPoint();
  if (knotBeforeAttach === null) throw new Error("Missing knot before attach");
  expect(world.release(14, bearTarget, { x: 580, y: 360 }, true)).toBe("attached");
  expect(world.heartState).toBe("carried");
  expect(world.anchorPoint).toBeNull();
  world.advance(1 / 120);
  expect(Math.hypot(rope.tailPoint().x - tipBeforeAttach.x, rope.tailPoint().y - tipBeforeAttach.y)).toBeLessThan(1);
  const knotAfterOneStep = world.heartKnotPoint();
  if (knotAfterOneStep === null) throw new Error("Missing knot after attach");
  expect(Math.hypot(knotAfterOneStep.x - knotBeforeAttach.x, knotAfterOneStep.y - knotBeforeAttach.y)).toBeLessThan(20);
  stepWorld(world, 0.4);
  expect(rope.spline().held).toBe(true);
  expect(rope.tailPoint()).toEqual(paw);

  // 4) Re-drag from attached (carried) state by the BODY to open meadow -> anchors cleanly.
  const carriedHeartCenter = { x: heart.x + heart.letter.width / 2, y: heart.y + heart.letter.height / 2 };
  expect(world.tapDown(15, carriedHeartCenter)).toBe("grabbed-heart");
  expect(world.heartState).toBe("dragging");
  world.pointer(15, { x: 300, y: 230 });
  stepWorld(world, 0.4);
  expect(world.release(15, bearTarget, { x: 300, y: 230 }, true)).toBe("anchored");
  expect(world.heartState).toBe("anchored");
  expect(Math.abs(Number(world.status().anchorX) - 300)).toBeLessThan(6);

  // 5) Re-drag from anchored state by STRING back onto the bear, then cancel on body drag without dropPoint.
  const tailNode = rope.points()[ROPE_SEGMENTS];
  if (tailNode === undefined) throw new Error("Missing tail node");
  expect(world.tapDown(16, tailNode)).toBe("grabbed-string");
  world.pointer(16, { x: 620, y: 520 });
  stepWorld(world, 0.4);
  expect(world.release(16, bearTarget, { x: 620, y: 520 }, true)).toBe("attached");
  expect(world.heartState).toBe("carried");
  stepWorld(world, 0.3);
  const carriedBody2 = { x: heart.x + heart.letter.width / 2, y: heart.y + heart.letter.height / 2 };
  expect(world.tapDown(17, carriedBody2)).toBe("grabbed-heart");
  // pointercancel (no dropTarget, no dropPoint, allowTapRelease = false) anchors instead of releasing home.
  expect(world.release(17)).toBe("anchored");
  expect(world.heartState).toBe("anchored");
}, 15000);

it("lets dragged and anchored hearts rest cleanly at their drop anchor in front of banner letters without collider shove-back", () => {
  // Exercise both body orderings (heart before letter and letter before heart) overlapping a fixed letter.
  const frontOrder = new BalloonWorld(fixture([heartBlock("16_HEART", 500, 160), block("01_H", 500, 160)]), 0);
  const [heartFirst, letterAfter] = frontOrder.bodies;
  if (!heartFirst || !letterAfter) throw new Error("Missing front-order bodies");
  expect(frontOrder.tapDown(1, { x: 550, y: 210 })).toBe("grabbed-heart");
  frontOrder.pointer(1, { x: 550, y: 210 });
  stepWorld(frontOrder, 0.2);
  expect(frontOrder.release(1, null, { x: 550, y: 210 }, true)).toBe("anchored");
  stepWorld(frontOrder, 2.0);
  expect(Math.hypot(heartFirst.x - 500, heartFirst.y - 160)).toBeLessThan(2);
  expect(letterAfter.mode).toBe("home");
  expect(Math.hypot(letterAfter.x - 500, letterAfter.y - 160)).toBeLessThan(2);

  // Real clearing manifest: anchoring directly overlapping the banner letters settles right on anchor.
  const world = realWorld(0);
  const heart = world.heartBody();
  if (heart === null) throw new Error("Missing real heart");
  const startCenter = { x: heart.x + heart.letter.width / 2, y: heart.y + heart.letter.height / 2 };
  expect(world.tapDown(2, startCenter)).toBe("grabbed-heart");
  const overBanner = { x: 894, y: 278 };
  world.pointer(2, overBanner);
  stepWorld(world, 0.5);
  expect(world.release(2, null, overBanner, true)).toBe("anchored");
  stepWorld(world, 3.0);
  expect(Math.hypot(heart.x + heart.letter.width / 2 - overBanner.x, heart.y + heart.letter.height / 2 - overBanner.y)).toBeLessThan(4);
  expect(world.scatteredCount).toBe(0);
}, 15000);
