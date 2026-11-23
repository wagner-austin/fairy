/** The visible character must be painted assets, not geometric stand-ins. */
import { Container, Graphics, Sprite } from "pixi.js";
import { expect, it } from "vitest";

import { startFairy } from "../../src/app.js";
import { PLATE_URL } from "../../src/main.js";
import { applyPose } from "../../src/puppet/rig.js";

/** Read the actual rendered display tree, including every joint's children. */
function descendants(root: Container): readonly Container[] {
  return [root, ...root.children.flatMap(descendants)];
}

it("renders the fairy from painted sprites and keeps her head aligned while blinking", async () => {
  const box = document.createElement("div");
  box.style.cssText = "position:fixed;inset:0;width:1600px;height:720px";
  document.body.appendChild(box);
  let clock = 1;
  const fairy = await startFairy({ element: box, plateUrl: PLATE_URL, now: () => clock });
  try {
    const pieces = descendants(fairy.rig.root);
    expect(pieces.filter((piece) => piece instanceof Graphics)).toHaveLength(0);
    const painted = pieces.filter((piece) => piece instanceof Sprite);
    expect(painted.length).toBeGreaterThanOrEqual(6);
    // Art-bible working height is 300px; allow the illustrated cut edges,
    // but reject native-size pieces or an undersized assembled character.
    expect(fairy.rig.root.getBounds().height).toBeGreaterThan(280);
    expect(fairy.rig.root.getBounds().height).toBeLessThan(330);
    for (const piece of painted) {
      expect(piece.texture.source.width).toBeGreaterThanOrEqual(1536);
      expect(piece.texture.source.height).toBeGreaterThanOrEqual(1024);
    }
    const before = fairy.rig.head.getBounds();
    clock = 4.075;
    fairy.frame();
    const during = fairy.rig.head.getBounds();
    expect(during.width).toBeCloseTo(before.width, 6);
    expect(during.height).toBeCloseTo(before.height, 6);
    expect(fairy.rig.head.scale.y).toBe(1);
    expect(fairy.rig.openFace.alpha).toBeCloseTo(0, 9);
    expect(fairy.rig.closedFace.alpha).toBeCloseTo(1, 9);
    // At maximum wave the hand must remain visible, in front of the hair.
    // These local points are measured from the painted hand and hair silhouettes.
    applyPose(fairy.rig, { x: 800, y: 560 }, {
      hoverY: 0, wingAngle: 0, headTilt: 0.2, armRaise: 1, blink: 0,
    });
    expect(fairy.rig.root.children.at(-1)).toBe(fairy.rig.waveArm);
    expect(fairy.rig.waveArm.toGlobal({ x: 16, y: 70 }).x)
      .toBeGreaterThan(fairy.rig.head.toGlobal({ x: 55, y: -50 }).x);
    expect(fairy.rig.openFace.alpha).toBe(1);
    expect(fairy.rig.closedFace.alpha).toBe(0);
  } finally {
    fairy.destroy();
    box.remove();
  }
});
