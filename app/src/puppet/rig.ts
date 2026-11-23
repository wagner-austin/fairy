/**
 * The cut-out puppet: her pieces, pinned at their joints, and how a pose moves them.
 *
 * Each piece is its own display object hung from the joint it turns about,
 * the way a paper puppet's pieces are pinned, so a pose only sets a
 * rotation, a position or a scale and never redraws anything. Until her
 * pieces are painted the pieces are flat shapes in the plate's measured
 * palette (docs/ART_BIBLE.md, section 4) with a darker cut edge; a painted
 * piece replaces a shape and keeps its joint.
 *
 * Her origin is the point between her feet. She stands 300 px tall from it,
 * the art bible's working height (section 6), and her pieces are laid out
 * upward from it, so y is negative everywhere on her.
 */

import { Container, Graphics } from "pixi.js";

import type { Pose } from "./motion.js";

/** The plate's tones the placeholder pieces are cut from. */
export const PAPER = {
  wing: 0xf9efed,
  dress: 0xe2b9b5,
  skin: 0xf6e4db,
  hair: 0xbea892,
  edge: 0xc2b4b1,
  eye: 0x6e5a5a,
} as const;

/** Her height from her feet to the top of her hair, in stage pixels. */
export const FAIRY_HEIGHT = 300;

/** Where her neck is, the joint her head turns about. */
export const NECK = { x: 0, y: -190 } as const;

/** Where her right shoulder is, the joint her waving arm turns about. */
export const WAVE_SHOULDER = { x: 28, y: -180 } as const;

/** Where her wings are pinned to her back. */
export const WING_ROOT = { x: 0, y: -175 } as const;

/** How far up her waving arm turns at the height of a wave, in radians. */
export const ARM_LIFT = 2.4;

/** How far her eyelids shut her eyes at the height of a blink. */
export const BLINK_SHUT = 0.9;

/** Her pieces, each hung from its joint. */
export interface Rig {
  /** Everything of her; its position is her feet's. */
  readonly root: Container;
  /** The wings on her left, turned about their root. */
  readonly leftWings: Container;
  /** The wings on her right, turned about their root. */
  readonly rightWings: Container;
  /** Her head with her hair and face, turned about her neck. */
  readonly head: Container;
  /** Her two eyes, squashed to blink. */
  readonly eyes: readonly Container[];
  /** Her right arm, which waves, turned about her shoulder. */
  readonly waveArm: Container;
}

/** One piece's shape and its cut edge. */
function piece(draw: (shape: Graphics) => Graphics, color: number, alpha = 1): Graphics {
  return draw(new Graphics()).fill({ color, alpha }).stroke({ width: 2, color: PAPER.edge });
}

/** A pair of wings, an upper and a lower, reaching out to one side. */
function wings(side: 1 | -1): Container {
  const pair = new Container();
  pair.position.set(WING_ROOT.x, WING_ROOT.y);
  pair.addChild(
    piece((s) => s.ellipse(side * 55, -40, 58, 34), PAPER.wing, 0.75),
    piece((s) => s.ellipse(side * 42, 22, 38, 22), PAPER.wing, 0.75),
  );
  return pair;
}

/** An arm hanging from a shoulder. */
function arm(shoulder: { readonly x: number; readonly y: number }): Container {
  const limb = new Container();
  limb.position.set(shoulder.x, shoulder.y);
  limb.addChild(piece((s) => s.roundRect(-6, 0, 12, 70, 6), PAPER.skin));
  return limb;
}

/**
 * Cut and pin her pieces.
 *
 * @returns Her pieces, standing in her idle pose with her feet at the origin.
 */
export function buildRig(): Rig {
  const root = new Container();
  const leftWings = wings(-1);
  const rightWings = wings(1);

  const legs = piece((s) => s.roundRect(-14, -45, 10, 45, 4).roundRect(4, -45, 10, 45, 4), PAPER.skin);
  const dress = piece((s) => s.poly([-14, -190, 14, -190, 58, -40, -58, -40]), PAPER.dress);
  const stillArm = arm({ x: -WAVE_SHOULDER.x, y: WAVE_SHOULDER.y });
  const waveArm = arm(WAVE_SHOULDER);

  const head = new Container();
  head.position.set(NECK.x, NECK.y);
  const eyes = [-15, 15].map((x) => {
    const eye = new Container();
    eye.position.set(x, -45);
    eye.addChild(new Graphics().ellipse(0, 0, 5, 7).fill({ color: PAPER.eye }));
    return eye;
  });
  head.addChild(
    piece((s) => s.ellipse(0, -55, 52, 50), PAPER.hair),
    piece((s) => s.circle(0, -45, 42), PAPER.skin),
    ...eyes,
  );

  root.addChild(leftWings, rightWings, legs, stillArm, dress, waveArm, head);
  return { root, leftWings, rightWings, head, eyes, waveArm };
}

/**
 * Set every joint to a pose.
 *
 * @param rig - Her pieces.
 * @param feet - Where her feet rest on the stage when she is not lifted.
 * @param at - The pose.
 */
export function applyPose(rig: Rig, feet: { readonly x: number; readonly y: number }, at: Pose): void {
  rig.root.position.set(feet.x, feet.y + at.hoverY);
  rig.leftWings.rotation = -at.wingAngle;
  rig.rightWings.rotation = at.wingAngle;
  rig.head.rotation = at.headTilt;
  rig.waveArm.rotation = -ARM_LIFT * at.armRaise;
  for (const eye of rig.eyes) {
    eye.scale.y = 1 - BLINK_SHUT * at.blink;
  }
}
