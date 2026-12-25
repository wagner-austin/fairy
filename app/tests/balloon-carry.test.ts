import { readFileSync } from "node:fs";
import { expect, it } from "vitest";
import { letterContact } from "../src/balloons/contacts.js";
import { clearingLayout } from "../src/balloons/layout.js";
import { balloonManifest } from "../src/balloons/manifest.js";
import { bounds } from "../src/balloons/rotation.js";
import { BalloonString, ROPE_SEGMENTS, STRING_REST_LENGTH } from "../src/balloons/string.js";
import { BalloonWorld } from "../src/balloons/physics.js";
import { bearBox, pawStagePoint } from "../src/bear/layout.js";
import { Clip } from "../src/bear/manifest.js";
import type { Manifest } from "../src/bear/manifest.js";
import { block, fixture, heartBlock } from "./balloons-fixture.js";

function stepWorld(world: BalloonWorld, seconds: number): void {
  const steps = Math.round(seconds * 120);
  for (let i = 0; i < steps; i++) world.advance(1 / 120);
}

it("models a curved swaying soft string that reaches bear grip space and pins cleanly to a held paw", () => {
  const rope = new BalloonString({ x: 800, y: 260 });
  for (let i = 0; i < 180; i++) rope.step(1 / 120, { x: 800, y: 260 }, i / 120, null);
  const freePoints = rope.points();
  expect(freePoints).toHaveLength(11);
  const head = freePoints[0];
  const tail = freePoints.at(-1);
  if (head === undefined || tail === undefined) throw new Error("Missing endpoints");
  expect(head).toEqual({ x: 800, y: 260 });
  expect(tail.y).toBeGreaterThan(450);
  // Soft rope deviates laterally from the straight vertical chord between head and tail.
  const maxBend = Math.max(...freePoints.slice(1, -1).map(pt => Math.abs(pt.x - head.x)));
  expect(maxBend).toBeGreaterThan(2);
  expect(rope.reachableFrom(tail.x, tail.y)).toBe(true);
  expect(rope.reachableFrom(100, 480)).toBe(false);
  expect(rope.reachableFrom(tail.x, 100)).toBe(false);

  const paw = { x: 740, y: 470 };
  for (let i = 0; i < 60; i++) rope.step(1 / 120, { x: 760, y: 250 }, 2 + i / 120, paw);
  const heldSpline = rope.spline();
  expect(heldSpline.head).toEqual({ x: 760, y: 250 });
  expect(heldSpline.tail).toEqual(paw);
  expect(heldSpline.curves).toHaveLength(9);
});

it("drifts the free heart laterally with modest amplitude and handles heartless worlds safely", () => {
  const heartless = new BalloonWorld(fixture([block("01_H", 200)]));
  expect(heartless.rope).toBeNull();
  expect(heartless.heartBody()).toBeNull();
  expect(heartless.heartKnotPoint()).toBeNull();
  expect(heartless.canAcquire(200, 450)).toBe(false);
  heartless.beginAcquire();
  heartless.attachHeart({ x: 200, y: 450 });
  heartless.updateCarriedPaw({ x: 210, y: 450 });
  heartless.releaseHeart();
  expect(heartless.tapDown(1, { x: 10, y: 10 })).toBe("none");
  expect(heartless.brushRope({ x: 0, y: 0 }, { x: 20, y: 0 })).toBe(false);
  expect(heartless.heartState).toBe("free");
  expect(heartless.status()).toEqual({
    heart: "free",
    scattered: "0",
    heartX: "",
    heartY: "",
    stringX: "",
    stringY: "",
    anchorX: "",
    anchorY: "",
    looseX: "",
    looseY: "",
  });

  const drifting = new BalloonWorld(fixture([block("01_H", 120), heartBlock("16_HEART", 700, 80)]), 1);
  const heart = drifting.heartBody();
  if (heart === null) throw new Error("Missing heart");
  let minX = heart.x;
  let maxX = heart.x;
  for (let i = 0; i < 1800; i++) {
    drifting.advance(1 / 120);
    minX = Math.min(minX, heart.x);
    maxX = Math.max(maxX, heart.x);
  }
  expect(maxX - minX).toBeGreaterThan(20);
  expect(maxX - minX).toBeLessThan(130);
});

it("runs heart free -> acquiring -> carried -> returning -> free with recapture cooldown and poke release", () => {
  const world = new BalloonWorld(fixture([block("01_H", 150, 120), heartBlock("16_HEART", 700, 100)]), 1);
  const heart = world.heartBody();
  if (heart === null) throw new Error("Missing heart");
  stepWorld(world, 0.5);
  expect(world.heartState).toBe("free");
  expect(world.canAcquire(750, 380)).toBe(true);
  expect(world.canAcquire(100, 380)).toBe(false);

  // Acquiring state can be released by poking the heart before contact.
  world.beginAcquire();
  world.beginAcquire(); // idempotent while acquiring
  expect(world.heartState).toBe("acquiring");
  expect(world.canAcquire(750, 380)).toBe(false);
  stepWorld(world, 0.2);
  world.pointer(9, { x: heart.x + 50, y: heart.y + 50 }); // finger push ignores acquiring heart
  world.release(9);
  expect(world.tapDown(1, { x: heart.x + 50, y: heart.y + 50 })).toBe("grabbed-heart");
  expect(world.release(1, null, { x: heart.x + 50, y: heart.y + 50 }, true)).toBe("released-heart");
  expect(world.heartState).toBe("returning");
  stepWorld(world, 4.5);
  expect(world.heartState).toBe("free");
  expect(world.canAcquire(750, 380)).toBe(true);

  // Full acquire -> attach -> drag -> tap release -> cooldown prevents immediate recapture.
  world.beginAcquire();
  world.attachHeart({ x: 750, y: 390 });
  expect(world.heartState).toBe("carried");
  world.updateCarriedPaw({ x: 520, y: 390 });
  stepWorld(world, 1.5);
  expect(heart.x).toBeLessThan(560);
  // Tapping empty space while carrying does not release the heart.
  expect(world.tapDown(2, { x: 20, y: 1100 })).toBe("none");
  expect(world.heartState).toBe("carried");
  // Poking (short tap + release) the carried heart releases it once and starts cooldown.
  expect(world.tapDown(3, { x: heart.x + 50, y: heart.y + 50 })).toBe("grabbed-heart");
  expect(world.release(3, null, { x: heart.x + 50, y: heart.y + 50 }, true)).toBe("released-heart");
  expect(world.heartState).toBe("returning");
  expect(world.canAcquire(750, 380)).toBe(false);
  stepWorld(world, 2.5);
  expect(world.heartState).toBe("free");
  const tailDuringCooldown = world.rope?.points().at(-1);
  if (tailDuringCooldown === undefined) throw new Error("Missing rope tail");
  expect(world.canAcquire(tailDuringCooldown.x, tailDuringCooldown.y)).toBe(false); // still inside 4s cooldown
  stepWorld(world, 2.0);
  const tailAfterCooldown = world.rope?.points().at(-1);
  if (tailAfterCooldown === undefined) throw new Error("Missing rope tail");
  expect(world.canAcquire(tailAfterCooldown.x, tailAfterCooldown.y)).toBe(true);
  expect(world.status().heartX).not.toBe("");
});

it("scatters letters persistently on carried-heart impact and restores only the tapped letter", () => {
  // Include heart both after (letterA, letterB) and before (heartFirst) to exercise both pair orderings and above/below kicks.
  const a = block("01_H", 440, 120, 0);
  const b = block("02_A", 440, 260, 1);
  const heart = heartBlock("16_HEART", 700, 160);
  const world = new BalloonWorld(fixture([a, b, heart]), 0);
  const [bodyA, bodyB, bodyH] = world.bodies;
  if (!bodyA || !bodyB || !bodyH) throw new Error("Missing bodies");

  // Carry the heart directly through both letters (one above heart center, one below).
  world.beginAcquire();
  world.attachHeart({ x: 700, y: 440 });
  for (let x = 700; x >= 340; x -= 12) {
    world.updateCarriedPaw({ x, y: 465 });
    stepWorld(world, 0.05);
  }
  expect(bodyA.mode).toBe("scattered");
  expect(bodyB.mode).toBe("scattered");
  expect(world.scatteredCount).toBe(2);

  // Release the heart so letters rest undisturbed; they must stay displaced without any home spring or timer.
  world.releaseHeart();
  stepWorld(world, 5);
  const settledA = { x: bodyA.x, y: bodyA.y };
  const settledB = { x: bodyB.x, y: bodyB.y };
  expect(Math.hypot(settledA.x - a.x, settledA.y - a.y)).toBeGreaterThan(20);
  expect(Math.hypot(settledB.x - b.x, settledB.y - b.y)).toBeGreaterThan(20);
  stepWorld(world, 30);
  expect(bodyA.mode).toBe("scattered");
  expect(bodyB.mode).toBe("scattered");
  expect(Math.hypot(bodyA.x - settledA.x, bodyA.y - settledA.y)).toBeLessThan(2);
  expect(Math.hypot(bodyB.x - settledB.x, bodyB.y - settledB.y)).toBeLessThan(2);
  for (const body of [bodyA, bodyB]) {
    expect(body.x).toBeGreaterThanOrEqual(11);
    expect(body.y).toBeGreaterThanOrEqual(11);
    expect(body.x + body.letter.width).toBeLessThanOrEqual(1200 - 11);
    expect(body.y + body.letter.height).toBeLessThanOrEqual(1200 - 11);
  }

  // Tap ONLY letter A to restore it; letter B must remain scattered.
  expect(world.status().looseX).not.toBe("");
  expect(world.tapDown(10, { x: bodyA.x + 50, y: bodyA.y + 50 })).toBe("restored-letter");
  expect(bodyA.mode).toBe("returning");
  expect(bodyB.mode).toBe("scattered");
  // Finger push on a returning letter does not derail it.
  world.pointer(11, { x: bodyA.x + 50, y: bodyA.y + 50 });
  world.release(11);
  stepWorld(world, 4);
  expect(bodyA.mode).toBe("home");
  expect(Math.hypot(bodyA.x - a.x, bodyA.y - a.y)).toBeLessThan(8);
  expect(bodyB.mode).toBe("scattered");

  // Collisions involving a scattered letter separate cleanly without home-spring sliding.
  bodyA.x = bodyB.x - 90;
  bodyA.y = bodyB.y;
  stepWorld(world, 0.2);
  expect(Math.hypot(bodyA.vx, bodyA.vy)).toBeLessThan(220);
  bodyB.x = bodyA.x - 90;
  stepWorld(world, 0.2);
  expect(Math.hypot(bodyB.vx, bodyB.vy)).toBeLessThan(220);
  stepWorld(world, 4);

  // Restored letter A resumes ordinary finger spring-back behavior.
  expect(world.tapDown(12, { x: bodyA.x + 20, y: bodyA.y + 50 })).toBe("pushed");
  stepWorld(world, 0.25);
  expect(Math.hypot(bodyA.x - a.x, bodyA.y - a.y)).toBeGreaterThan(2);
  world.release(12);
  stepWorld(world, 6);
  expect(Math.hypot(bodyA.x - a.x, bodyA.y - a.y)).toBeLessThan(1.5);

  // Also test heart listed before letter in manifest (carriedA branch) and nearest-scattered tie-break.
  const reversed = new BalloonWorld(fixture([heartBlock("16_HEART", 500, 160), block("01_H", 540, 170), block("02_A", 590, 170)]), 0);
  const [revH, revA, revB] = reversed.bodies;
  if (!revH || !revA || !revB) throw new Error("Missing reversed bodies");
  reversed.beginAcquire();
  reversed.attachHeart({ x: 560, y: 455 });
  stepWorld(reversed, 0.4);
  expect(revA.mode).toBe("scattered");
  revB.mode = "scattered";
  revB.x = revA.x + 30;
  revB.y = revA.y;
  // Tapping closer to revA restores revA even when revB is also inside finger reach (and vice versa).
  const reversedA = new BalloonWorld(fixture([block("01_H", 500, 170), block("02_A", 530, 170)]), 0);
  const [firstA, secondB] = reversedA.bodies;
  if (!firstA || !secondB) throw new Error("Missing tie-break bodies");
  firstA.mode = "scattered";
  secondB.mode = "scattered";
  expect(reversedA.tapDown(14, { x: 525, y: 220 })).toBe("restored-letter");
  expect(firstA.mode).toBe("returning");
  expect(secondB.mode).toBe("scattered");
  // Tapping closer to revB restores revB, not revA.
  expect(reversed.tapDown(13, { x: revB.x + 80, y: revB.y + 50 })).toBe("restored-letter");
  expect(revB.mode).toBe("returning");
  expect(revA.mode).toBe("scattered");
});

it("projects bear frame boxes and carry paw anchors into stage coordinates", () => {
  const anchor = { u: 0.65, v: 0.42 };
  const manifest: Manifest = {
    fps: 12, frameHeightsPerBear: 1.1417, frameAspect: 1.25, groundInFrame: 0.9389,
    walkAdvance: Array.from({ length: 12 }, () => 0.04), turnAdvance: [0], stopAdvance: [0],
    frames: {
      idle: 16, look: 20, wave: 24, turnR: 1, turnL: 1, stopR: 1, stopL: 1, walkR: 12, walkL: 12,
      sitDown: 10, standUp: 12, sitIdle: 12, sitLookL: 16, sitLookR: 16, sitFeet: 16, sitPat: 20, sitWave: 20,
      grabR: 8, grabL: 8, carryWalkR: 12, carryWalkL: 12, carryTurnR: 1, carryTurnL: 1,
      carryStopR: 1, carryStopL: 1, carryIdle: 12, carryRelease: 8,
    },
    pawAnchors: {
      grabR: Array.from({ length: 8 }, () => anchor),
      grabL: Array.from({ length: 8 }, () => anchor),
      carryWalkR: Array.from({ length: 12 }, () => anchor),
      carryWalkL: Array.from({ length: 12 }, () => anchor),
      carryTurnR: [anchor], carryTurnL: [anchor], carryStopR: [anchor], carryStopL: [anchor],
      carryIdle: Array.from({ length: 12 }, () => anchor),
      carryRelease: Array.from({ length: 8 }, () => anchor),
    },
    gripEvents: { grabContactFrame: 5, releaseFrame: 2 },
  };
  const box = bearBox(1000, manifest, 1);
  expect(box.width).toBeCloseTo(box.height * 1.25, 6);
  expect(pawStagePoint(1000, manifest, { clip: Clip.Idle, picture: 0, travel: 0 })).toBeNull();
  const paw = pawStagePoint(1000, manifest, { clip: Clip.GrabRight, picture: 5, travel: 0 });
  expect(paw).toEqual({ x: box.x + anchor.u * box.width, y: box.y + anchor.v * box.height });
});

it("attaches the cord to the visible heart collider tip and pulls the buoyant heart through taut string tension", () => {
  const realManifest = clearingLayout(balloonManifest.parse(
    JSON.parse(readFileSync(new URL("../../assets/balloons/sprites.json", import.meta.url), "utf8")),
  ));
  const world = new BalloonWorld(realManifest, 0);
  const heart = world.heartBody();
  const knot0 = world.heartKnotPoint();
  const ropeHead0 = world.rope?.points()[0];
  if (heart === null || knot0 === null || ropeHead0 === undefined) throw new Error("Missing real heart");
  // Cord head matches visible bottom tip of 15_HEART (opaque foil ends ~0.890, never floating at 0.93).
  expect(ropeHead0).toEqual(knot0);
  const fracY = (knot0.y - heart.y) / heart.letter.height;
  expect(fracY).toBeGreaterThan(0.86);
  expect(fracY).toBeLessThan(0.892);

  // Start with slack cord: buoyancy lifts the heart upward without rigid teleportation until taut.
  const startY = heart.y;
  world.beginAcquire();
  world.attachHeart({ x: knot0.x, y: knot0.y + STRING_REST_LENGTH - 55 });
  stepWorld(world, 0.15);
  expect(heart.y).toBeLessThan(startY - 3);

  // Pull the paw left: inextensible taut string pulls the heart left and tilts it trailing behind (+angle in Canvas2D).
  const targetPaw = { x: knot0.x - 240, y: knot0.y + STRING_REST_LENGTH - 15 };
  world.updateCarriedPaw(targetPaw);
  stepWorld(world, 0.5);
  const knotLeft = world.heartKnotPoint();
  const ropeLeft = world.rope?.points()[0];
  if (knotLeft === null || ropeLeft === undefined) throw new Error("Missing carried knot");
  expect(heart.vx).toBeLessThan(-40);
  expect(heart.angle).toBeGreaterThan(0.02);
  expect(ropeLeft).toEqual(knotLeft);
  expect(Math.hypot(knotLeft.x - targetPaw.x, knotLeft.y - targetPaw.y)).toBeLessThanOrEqual(STRING_REST_LENGTH + 2);

  // When the paw stays still, the inverted buoyant pendulum settles smoothly overhead above the paw.
  stepWorld(world, 3.0);
  const knotSettled = world.heartKnotPoint();
  if (knotSettled === null) throw new Error("Missing settled knot");
  expect(Math.abs(knotSettled.x - targetPaw.x)).toBeLessThan(18);
  expect(knotSettled.y).toBeLessThan(targetPaw.y - STRING_REST_LENGTH * 0.9);
});

it("lets users grab and pull the free rope to tug the heart, guides acquiring, and eases smoothly into the paw without snapping", () => {
  const realManifest = clearingLayout(balloonManifest.parse(
    JSON.parse(readFileSync(new URL("../../assets/balloons/sprites.json", import.meta.url), "utf8")),
  ));
  const world = new BalloonWorld(realManifest, 0);
  const rope = world.rope;
  const heart = world.heartBody();
  if (rope === null || heart === null) throw new Error("Missing real heart rope");
  stepWorld(world, 0.2);

  // Calling guideAcquiringPaw outside acquiring mode is a safe no-op.
  world.guideAcquiringPaw({ x: 1200, y: 500 });

  // Grab the lower free rope directly and drag it left and down: XPBD tether tension pulls the heart along.
  const freeNodes = rope.points();
  const grabNode = freeNodes[8];
  if (grabNode === undefined) throw new Error("Missing rope node 8");
  const startHeartX = heart.x;
  expect(world.tapDown(7, grabNode)).toBe("grabbed-string");
  const dragged = { x: grabNode.x - 190, y: grabNode.y + 40 };
  world.pointer(7, dragged);
  stepWorld(world, 0.5);
  const pulledKnot = world.heartKnotPoint();
  if (pulledKnot === null) throw new Error("Missing pulled knot");
  expect(heart.x).toBeLessThan(startHeartX - 30);
  expect(Math.hypot(pulledKnot.x - dragged.x, pulledKnot.y - dragged.y)).toBeLessThanOrEqual(8 * (STRING_REST_LENGTH / ROPE_SEGMENTS) + 3);
  expect(world.release(7)).toBe("anchored");
  // Reset back to free via heartless-style return path by attaching and releasing to test acquiring flow below.
  world.attachHeart(dragged);
  world.releaseHeart();
  stepWorld(world, 4.5);
  expect(world.heartState).toBe("free");

  // Acquiring guides the lower rope smoothly toward the reaching paw before contact.
  const reachPaw = { x: grabNode.x - 90, y: grabNode.y - 20 };
  world.beginAcquire();
  world.guideAcquiringPaw(reachPaw);
  const beforeGuide = rope.points()[ROPE_SEGMENTS];
  stepWorld(world, 0.25);
  const afterGuide = rope.points()[ROPE_SEGMENTS];
  if (beforeGuide === undefined || afterGuide === undefined) throw new Error("Missing rope tail");
  expect(Math.hypot(afterGuide.x - reachPaw.x, afterGuide.y - reachPaw.y)).toBeLessThan(
    Math.hypot(beforeGuide.x - reachPaw.x, beforeGuide.y - reachPaw.y),
  );

  // On initial contact, the string eases smoothly from its current tip into the paw instead of jumping in 1 substep.
  const tipBeforeAttach = rope.tailPoint();
  const offsetPaw = { x: tipBeforeAttach.x - 45, y: tipBeforeAttach.y - 10 };
  world.attachHeart(offsetPaw);
  world.advance(1 / 120);
  const tipAfterOneStep = rope.tailPoint();
  expect(Math.hypot(tipAfterOneStep.x - tipBeforeAttach.x, tipAfterOneStep.y - tipBeforeAttach.y)).toBeLessThan(1);
  stepWorld(world, 0.35);
  expect(rope.tailPoint()).toEqual(offsetPaw);

  // Grabbing a carried rope detaches into interactive drag and can re-attach when released on the bear.
  const midNode = rope.points()[5];
  if (midNode === undefined) throw new Error("Missing mid node");
  expect(world.tapDown(9, midNode)).toBe("grabbed-string");
  expect(world.heartState).toBe("dragging");
  world.pointer(9, { x: midNode.x + 28, y: midNode.y });
  stepWorld(world, 0.1);
  expect(world.release(9, { center: midNode, radius: 160, canAttach: true, paw: offsetPaw }, midNode)).toBe("attached");
  expect(world.heartState).toBe("carried");

  // Grabbing the rope while returning catches the balloon back into interactive drag.
  world.releaseHeart();
  expect(world.heartState).toBe("returning");
  stepWorld(world, 0.1);
  const returnNode = rope.points()[ROPE_SEGMENTS];
  if (returnNode === undefined) throw new Error("Missing return node");
  expect(world.tapDown(11, returnNode)).toBe("grabbed-string");
  expect(world.heartState).toBe("dragging");
  expect(world.releaseAll()).toBe("anchored");
});

it("gives calm air-damped swipe response, mid-segment grabs, and gentle rope-to-heart coupling without bouncy whip", () => {
  const realManifest = clearingLayout(balloonManifest.parse(
    JSON.parse(readFileSync(new URL("../../assets/balloons/sprites.json", import.meta.url), "utf8")),
  ));
  const world = new BalloonWorld(realManifest, 0);
  const rope = world.rope;
  const heart = world.heartBody();
  if (rope === null || heart === null) throw new Error("Missing real heart rope");
  stepWorld(world, 0.3);

  // Tiny zero-length brush is a safe no-op; sweeping right across the rope swings it calmly and settles without bouncy ringing.
  const mid = rope.points()[6];
  const next = rope.points()[7];
  if (mid === undefined || next === undefined) throw new Error("Missing mid rope nodes");
  expect(world.brushRope(mid, mid)).toBe(false);
  expect(world.brushRope({ x: mid.x - 45, y: mid.y }, { x: mid.x + 45, y: mid.y })).toBe(true);
  let maxRight = -Infinity;
  let maxAngle = 0;
  for (let i = 0; i < 360; i++) {
    world.advance(1 / 120);
    const pts = rope.points();
    const head = pts[0];
    const tip = pts[ROPE_SEGMENTS];
    if (head === undefined || tip === undefined) throw new Error("Missing rope endpoints");
    const relX = tip.x - head.x;
    maxRight = Math.max(maxRight, relX);
    maxAngle = Math.max(maxAngle, Math.abs(heart.angle));
  }
  const settledPts = rope.points();
  const settledHead = settledPts[0];
  const settledTip = settledPts[ROPE_SEGMENTS];
  if (settledHead === undefined || settledTip === undefined) throw new Error("Missing settled endpoints");
  expect(maxRight).toBeGreaterThan(15);
  expect(Math.abs(settledTip.x - settledHead.x)).toBeLessThan(8);
  expect(maxAngle).toBeGreaterThan(0.003);

  // Mid-segment tap between two rope nodes grabs cleanly.
  const a = rope.points()[4];
  const b = rope.points()[5];
  if (a === undefined || b === undefined) throw new Error("Missing segment endpoints");
  expect(world.tapDown(21, { x: (a.x + b.x) / 2 + 12, y: (a.y + b.y) / 2 })).toBe("grabbed-string");
  expect(world.release(21)).toBe("anchored");
});

it("returns a released heart home to free even when a scattered letter sits on its home spot", () => {
  const realManifest = clearingLayout(balloonManifest.parse(
    JSON.parse(readFileSync(new URL("../../assets/balloons/sprites.json", import.meta.url), "utf8")),
  ));
  const world = new BalloonWorld(realManifest, 1);
  const heart = world.heartBody();
  const blocker = world.bodies.find(body => body.letter.role === "letter");
  if (heart === null || blocker === undefined) throw new Error("Missing real heart or letter");
  // Simulate a scattered letter left sitting on the heart's home spot against the stage edge.
  blocker.mode = "scattered";
  blocker.x = heart.letter.x - 10;
  blocker.y = heart.letter.y;
  world.beginAcquire();
  world.attachHeart({ x: 240, y: 500 });
  heart.x = 240;
  heart.y = 200;
  world.releaseHeart();
  expect(world.heartState).toBe("returning");
  stepWorld(world, 25);
  expect(world.heartState).toBe("free");
  // Once free, contacts resume and separate the overlapping letter while keeping both bodies inside the stage.
  stepWorld(world, 6);
  expect(world.heartState).toBe("free");
  expect(letterContact(heart, blocker)).toBeNull();
  expect(Math.hypot(heart.x - heart.letter.x, heart.y - heart.letter.y)).toBeLessThan(65);
  for (const body of [heart, blocker]) {
    const box = bounds(body);
    expect(box.x).toBeGreaterThanOrEqual(0);
    expect(box.y).toBeGreaterThanOrEqual(0);
    expect(box.x + box.width).toBeLessThanOrEqual(realManifest.stageWidth);
    expect(box.y + box.height).toBeLessThanOrEqual(realManifest.stageHeight);
  }
});
