import { readFileSync } from "node:fs";
import { expect, it } from "vitest";
import { HeartTether, clampStagePoint, withinAttachRadius } from "../src/balloons/drag.js";
import type { BearDropTarget, StageBounds } from "../src/balloons/drag.js";
import { clearingLayout } from "../src/balloons/layout.js";
import { balloonManifest } from "../src/balloons/manifest.js";
import { BalloonWorld } from "../src/balloons/physics.js";
import { ROPE_SEGMENTS } from "../src/balloons/string.js";
import { BEAR_ATTACH_RADIUS, bearAttachPoint } from "../src/bear/layout.js";
import { Posture } from "../src/bear/director.js";

const STAGE: StageBounds = { width: 1600, height: 720 };

function stepWorld(world: BalloonWorld, seconds: number): void {
  const steps = Math.round(seconds * 120);
  for (let i = 0; i < steps; i += 1) world.advance(1 / 120);
}

function realWorld(): BalloonWorld {
  const manifest = clearingLayout(balloonManifest.parse(
    JSON.parse(readFileSync(new URL("../../assets/balloons/sprites.json", import.meta.url), "utf8")),
  ));
  return new BalloonWorld(manifest, 1);
}

it("clamps finite stage coordinates, rejects non-finite points, and evaluates bear attach radius fail-closed", () => {
  expect(clampStagePoint({ x: -25, y: 900 }, STAGE)).toEqual({ x: 0, y: 720 });
  expect(clampStagePoint({ x: 2000, y: -10 }, STAGE)).toEqual({ x: 1600, y: 0 });
  expect(clampStagePoint({ x: 400, y: 300 }, STAGE)).toEqual({ x: 400, y: 300 });
  expect(() => clampStagePoint({ x: Number.NaN, y: 100 }, STAGE)).toThrow("FAIRY_BALLOON_POINT");
  expect(() => clampStagePoint({ x: 100, y: Infinity }, STAGE)).toThrow("FAIRY_BALLOON_POINT");

  const center = { x: 620, y: 506 };
  expect(withinAttachRadius({ x: 620, y: 506 }, center, 160)).toBe(true);
  expect(withinAttachRadius({ x: 780, y: 506 }, center, 160)).toBe(true);
  expect(withinAttachRadius({ x: 780.5, y: 506 }, center, 160)).toBe(false);
  expect(withinAttachRadius({ x: 620, y: 506 }, center, 0)).toBe(false);
  expect(withinAttachRadius({ x: 620, y: 506 }, center, -10)).toBe(false);
  expect(withinAttachRadius({ x: 620, y: 506 }, center, Number.NaN)).toBe(false);
});

it("enforces HeartTether single-owner state machine rules for attach, anchor, re-drag, secondary pointer, and cancel", () => {
  const tether = new HeartTether();
  const bearCenter = bearAttachPoint(620, Posture.Standing);
  const paw = { x: 525, y: 553 };
  const target: BearDropTarget = { center: bearCenter, radius: BEAR_ATTACH_RADIUS, canAttach: true, paw };

  expect(tether.mode).toBe("free");
  expect(tether.anchorPoint).toBeNull();
  expect(tether.isHeldByBear).toBe(false);
  expect(tether.moveDrag(1, { x: 300, y: 300 }, STAGE)).toBe(false);
  expect(tether.endDrag(1, STAGE, target)).toBe("none");
  expect(tether.cancelAllDrags(STAGE)).toBe("none");
  expect(tether.releaseFromBear()).toBe(false);
  tether.finishReturn();
  tether.guideAcquiringPaw(paw);
  tether.updateCarriedPaw(paw);

  // Grab from free, ignore secondary pointer grab/move/release, attach using final pointerup dropPoint (not stale move).
  expect(tether.grabString(1, 8, { x: 1380, y: 450 }, STAGE)).toBe(true);
  expect(tether.mode).toBe("dragging");
  expect(tether.grabString(2, 6, { x: 1380, y: 400 }, STAGE)).toBe(false);
  expect(tether.moveDrag(2, { x: 500, y: 500 }, STAGE)).toBe(false);
  expect(tether.endDrag(2, STAGE, target, bearCenter)).toBe("none");
  expect(tether.mode).toBe("dragging");
  // Stale move is far away, but pointerup dropPoint is right on the bear -> attaches!
  expect(tether.moveDrag(1, { x: 1200, y: 450 }, STAGE)).toBe(true);
  expect(tether.endDrag(1, STAGE, target, bearCenter)).toBe("attached");
  expect(tether.mode).toBe("carried");
  expect(tether.isHeldByBear).toBe(true);
  expect(tether.anchorPoint).toBeNull();

  // Re-drag from carried, release when canAttach is false -> fails closed to anchored!
  expect(tether.grabString(3, 6, { x: 525, y: 460 }, STAGE)).toBe(true);
  expect(tether.mode).toBe("dragging");
  expect(tether.endDrag(3, STAGE, { ...target, canAttach: false }, bearCenter)).toBe("anchored");
  expect(tether.mode).toBe("anchored");
  expect(tether.anchorPoint).toEqual(bearCenter);

  // Re-drag from anchored, pointercancel (null target) followed by lostpointercapture anchors once and never re-drops or attaches.
  expect(tether.grabString(4, 7, bearCenter, STAGE)).toBe(true);
  expect(tether.moveDrag(4, { x: 625, y: 510 }, STAGE)).toBe(true);
  expect(tether.endDrag(4, STAGE, null)).toBe("anchored");
  expect(tether.anchorPoint).toEqual({ x: 625, y: 510 });
  expect(tether.endDrag(4, STAGE, target, bearCenter)).toBe("none");
  expect(tether.mode).toBe("anchored");
  expect(tether.anchorPoint).toEqual({ x: 625, y: 510 });

  // cancelAllDrags while dragging anchors safely at the last clamped drag point.
  expect(tether.grabString(5, 9, { x: 1700, y: -20 }, STAGE)).toBe(true);
  expect(tether.cancelAllDrags(STAGE)).toBe("anchored");
  expect(tether.anchorPoint).toEqual({ x: 1600, y: 0 });
});

it("grabs only on the string, anchors outside bear radius, attaches inside radius, and re-drags from both states in BalloonWorld", () => {
  const world = realWorld();
  const rope = world.rope;
  const heart = world.heartBody();
  if (rope === null || heart === null) throw new Error("Missing real heart");
  stepWorld(world, 0.3);

  const bearCenter = bearAttachPoint(620, Posture.Standing);
  const paw = { x: 525, y: 553 };
  const bearTarget: BearDropTarget = { center: bearCenter, radius: BEAR_ATTACH_RADIUS, canAttach: true, paw };

  // Grab only on the string: tapping heart body, a letter, or empty space never enters dragging.
  expect(world.tapDown(1, { x: heart.x + heart.letter.width / 2, y: heart.y + heart.letter.height / 2 })).toBe("pushed");
  expect(world.heartState).toBe("free");
  expect(world.release(1, bearTarget, bearCenter)).toBe("none");
  expect(world.tapDown(2, { x: 110, y: 100 })).toBe("pushed");
  expect(world.heartState).toBe("free");
  expect(world.release(2)).toBe("none");
  expect(world.tapDown(3, { x: 100, y: 650 })).toBe("none");
  expect(world.heartState).toBe("free");

  // Grab the string and drop outside bear attach radius -> anchors and stays anchored without drifting home.
  const stringMid = rope.points()[6];
  if (stringMid === undefined) throw new Error("Missing rope node 6");
  expect(world.tapDown(10, stringMid)).toBe("grabbed-string");
  expect(world.heartState).toBe("dragging");

  // Secondary pointer tapping the string or releasing cannot hijack or end pointer 10's drag.
  expect(world.tapDown(11, stringMid)).toBe("none");
  expect(world.release(11, bearTarget, bearCenter)).toBe("none");
  expect(world.heartState).toBe("dragging");

  const firstAnchor = { x: 1080, y: 520 };
  world.pointer(10, firstAnchor);
  stepWorld(world, 0.4);
  expect(world.release(10, bearTarget, firstAnchor)).toBe("anchored");
  expect(world.heartState).toBe("anchored");
  expect(world.anchorPoint).toEqual(firstAnchor);
  expect(world.status().anchorX).toBe("1080");
  expect(world.status().anchorY).toBe("520");
  // Anchored balloon is not auto-acquired by a walking bear and stays anchored over time.
  expect(world.canAcquire(firstAnchor.x, firstAnchor.y)).toBe(false);
  stepWorld(world, 12);
  expect(world.heartState).toBe("anchored");
  expect(rope.spline().held).toBe(false);
  expect(Math.hypot(rope.tailPoint().x - firstAnchor.x, rope.tailPoint().y - firstAnchor.y)).toBeLessThan(1);
  expect(Math.abs(heart.x + heart.letter.width / 2 - firstAnchor.x)).toBeLessThan(40);
  // Tapping the anchored heart body pushes it without entering dragging or un-anchoring.
  expect(world.tapDown(12, { x: heart.x + heart.letter.width / 2, y: heart.y + heart.letter.height / 2 })).toBe("pushed");
  expect(world.heartState).toBe("anchored");
  expect(world.release(12)).toBe("none");

  // Re-drag from anchored state to a new anchor point.
  const anchoredNode = rope.points()[7];
  if (anchoredNode === undefined) throw new Error("Missing anchored rope node");
  const secondAnchor = { x: 960, y: 480 };
  expect(world.tapDown(13, anchoredNode)).toBe("grabbed-string");
  expect(world.heartState).toBe("dragging");
  world.pointer(13, secondAnchor);
  stepWorld(world, 0.3);
  expect(world.release(13, bearTarget, secondAnchor)).toBe("anchored");
  expect(world.anchorPoint).toEqual(secondAnchor);

  // Re-drag from anchored state into bear attach radius -> attaches smoothly without teleporting tail or knot.
  const secondNode = rope.points()[ROPE_SEGMENTS];
  if (secondNode === undefined) throw new Error("Missing rope tail");
  expect(world.tapDown(14, secondNode)).toBe("grabbed-string");
  world.pointer(14, { x: 640, y: 580 });
  stepWorld(world, 0.8);
  const tipBeforeAttach = rope.tailPoint();
  const knotBeforeAttach = world.heartKnotPoint();
  if (knotBeforeAttach === null) throw new Error("Missing knot before attach");
  expect(world.release(14, bearTarget, { x: 640, y: 580 })).toBe("attached");
  expect(world.heartState).toBe("carried");
  expect(world.anchorPoint).toBeNull();
  world.advance(1 / 120);
  const tipAfterOneStep = rope.tailPoint();
  const knotAfterOneStep = world.heartKnotPoint();
  if (knotAfterOneStep === null) throw new Error("Missing knot after attach");
  expect(Math.hypot(tipAfterOneStep.x - tipBeforeAttach.x, tipAfterOneStep.y - tipBeforeAttach.y)).toBeLessThan(1);
  expect(Math.hypot(knotAfterOneStep.x - knotBeforeAttach.x, knotAfterOneStep.y - knotBeforeAttach.y)).toBeLessThan(4);
  stepWorld(world, 0.4);
  expect(rope.spline().held).toBe(true);
  expect(rope.tailPoint()).toEqual(paw);

  // Re-drag from attached (carried) state to an open anchor spot.
  const carriedNode = rope.points()[6];
  if (carriedNode === undefined) throw new Error("Missing carried rope node");
  const thirdAnchor = { x: 320, y: 510 };
  expect(world.tapDown(15, carriedNode)).toBe("grabbed-string");
  expect(world.heartState).toBe("dragging");
  world.pointer(15, thirdAnchor);
  stepWorld(world, 0.3);
  expect(world.release(15, bearTarget, thirdAnchor)).toBe("anchored");
  expect(world.heartState).toBe("anchored");
  expect(world.anchorPoint).toEqual(thirdAnchor);
});
