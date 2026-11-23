/**
 * Painted paper pieces pinned at measured joints in the character atlas.
 *
 * Six 512px cells share one GPU texture. Each is authored larger than its
 * stage size. Both faces use the same frame and pivot: blinking crossfades
 * eyelids without squashing the head or moving the hair.
 */
import { Container, Rectangle, Sprite, Texture } from "pixi.js";

import type { Pose } from "./motion.js";

/** The atlas ships beside the page and background plate. */
export const CHARACTER_URL = "/character.png";

/** The head's neck joint relative to the feet. */
export const NECK = { x: 0, y: -190 } as const;

/** Shoulder measured on the body painting, beneath the sleeve. */
export const WAVE_SHOULDER = { x: 16, y: -182 } as const;

/** The two wing pairs attach behind the upper back. */
export const WING_ROOT = { x: 0, y: -175 } as const;

/** Her arm's rotation at the peak of the existing wave. */
export const ARM_LIFT = 1.9;

/** One articulated character, with painted open and closed face layers. */
export interface Rig {
  readonly root: Container;
  readonly leftWings: Container;
  readonly rightWings: Container;
  readonly head: Container;
  readonly openFace: Sprite;
  readonly closedFace: Sprite;
  readonly waveArm: Container;
}

/**
 * Cut one authored cell from the shared atlas and pin its painted joint.
 *
 * @param atlas - Loaded source texture.
 * @param column - Cell column, from the left.
 * @param row - Cell row, from the top.
 * @param joint - Pivot measured in cell pixels on the painting.
 * @param scale - Reduction from authored pixels to stage pixels.
 * @returns A sprite with its joint at the origin.
 */
function cut(
  atlas: Texture,
  column: number,
  row: number,
  joint: { readonly x: number; readonly y: number },
  scale: number,
): Sprite {
  const sprite = new Sprite(new Texture({
    source: atlas.source,
    frame: new Rectangle(column * 512, row * 512, 512, 512),
  }));
  sprite.pivot.set(joint.x, joint.y);
  sprite.scale.set(scale);
  return sprite;
}

/**
 * Assemble the character's painted pieces, rear wings first.
 *
 * @param atlas - The real six-cell character texture, loaded before drawing.
 * @returns Her articulated layers, with feet at the origin.
 */
export function buildRig(atlas: Texture): Rig {
  const root = new Container();
  // Atlas padding must not turn the entire room into a touch target.
  root.hitArea = new Rectangle(-105, -310, 210, 320);
  const leftWings = new Container();
  const rightWings = new Container();
  leftWings.position.set(WING_ROOT.x, WING_ROOT.y);
  rightWings.position.set(WING_ROOT.x, WING_ROOT.y);
  leftWings.addChild(cut(atlas, 0, 1, { x: 459, y: 294 }, 0.32));
  rightWings.addChild(cut(atlas, 1, 1, { x: 53, y: 294 }, 0.32));

  const body = cut(atlas, 0, 0, { x: 258, y: 499 }, 0.42);
  const waveArm = new Container();
  waveArm.position.set(WAVE_SHOULDER.x, WAVE_SHOULDER.y);
  const arm = cut(atlas, 2, 1, { x: 249, y: 64 }, 0.17);
  arm.scale.x = -0.17;
  waveArm.addChild(arm);

  const head = new Container();
  head.position.set(NECK.x, NECK.y);
  const openFace = cut(atlas, 1, 0, { x: 256, y: 447 }, 0.25);
  const closedFace = cut(atlas, 2, 0, { x: 256, y: 447 }, 0.25);
  closedFace.alpha = 0;
  head.addChild(openFace, closedFace);
  root.addChild(leftWings, rightWings, body, head, waveArm);
  return { root, leftWings, rightWings, head, openFace, closedFace, waveArm };
}

/** Set the painted joints and eyelids to the deterministic motion pose. */
export function applyPose(rig: Rig, feet: { readonly x: number; readonly y: number }, at: Pose): void {
  rig.root.position.set(feet.x, feet.y + at.hoverY);
  rig.leftWings.rotation = -at.wingAngle;
  rig.rightWings.rotation = at.wingAngle;
  rig.head.rotation = at.headTilt;
  rig.waveArm.rotation = -ARM_LIFT * at.armRaise;
  rig.openFace.alpha = 1 - at.blink;
  rig.closedFace.alpha = at.blink;
}
