/** The page in real Chromium: the canvas, the fit, the plate, and a real tap on her. */

import { Sprite } from "pixi.js";
import { afterEach, describe, expect, it } from "vitest";
import { commands } from "vitest/browser";

import { FEET, startFairy, type Fairy } from "../../src/app.js";
import { PLATE_URL } from "../../src/main.js";
import { ARM_LIFT } from "../../src/puppet/rig.js";

let running: Fairy | null = null;
let clock = 0;

/** An element of a given CSS size at the iframe's top left. */
function element(width: number, height: number): HTMLElement {
  const box = document.createElement("div");
  box.style.cssText = `position:fixed;left:0;top:0;width:${String(width)}px;height:${String(height)}px`;
  document.body.appendChild(box);
  return box;
}

/** Start the page in an element of the S23 Ultra's landscape size, on the test's clock. */
async function onPhone(): Promise<{ fairy: Fairy; box: HTMLElement }> {
  const box = element(824, 384);
  const fairy = await startFairy({ element: box, plateUrl: PLATE_URL, now: () => clock });
  running = fairy;
  return { fairy, box };
}

afterEach(() => {
  running?.destroy();
  running = null;
  document.body.replaceChildren();
  clock = 0;
});

describe("the page", () => {
  it("fits the stage to the S23's landscape viewport, 824 wide and letterboxed", async () => {
    const { fairy, box } = await onPhone();
    expect(box.querySelector("canvas")).toBe(fairy.app.canvas);
    expect([fairy.app.screen.width, fairy.app.screen.height]).toEqual([824, 384]);
    expect(fairy.stage.scale.x).toBeCloseTo(0.515, 9);
    expect(fairy.stage.scale.y).toBeCloseTo(0.515, 9);
    expect(fairy.stage.position.x).toBeCloseTo(0, 9);
    expect(fairy.stage.position.y).toBeCloseTo(6.6, 9);
  });

  it("refits when the screen changes size, to the touchscreen's own 1600 x 720", async () => {
    const { fairy, box } = await onPhone();
    box.style.width = "1600px";
    box.style.height = "720px";
    fairy.app.resize();
    expect([fairy.app.screen.width, fairy.app.screen.height]).toEqual([1600, 720]);
    expect([fairy.stage.scale.x, fairy.stage.position.x, fairy.stage.position.y]).toEqual([1, 0, 0]);
  });

  it("draws the home plate at the stage's full 1600 x 720 behind her", async () => {
    const { fairy } = await onPhone();
    const [plate, puppet] = fairy.stage.children;
    expect(plate).toBeInstanceOf(Sprite);
    expect(plate instanceof Sprite && [plate.texture.width, plate.texture.height]).toEqual([1600, 720]);
    expect(puppet).toBe(fairy.rig.root);
  });

  it("stands her feet on her mark and waves when a finger taps her", async () => {
    clock = 10;
    const { fairy } = await onPhone();
    fairy.frame();
    // At 10 s her hover is sin(8 pi) = 0, so her feet are on their mark.
    expect(fairy.rig.root.position.x).toBeCloseTo(FEET.x, 9);
    expect(fairy.rig.root.position.y).toBeCloseTo(FEET.y, 9);
    expect(fairy.input()).toEqual({ lastTapAt: null });

    // Her dress, 110 px above her feet, on the phone: x 800 * 0.515 = 412,
    // y 6.6 + 450 * 0.515 = 238.35.
    await commands.touchTap(412, 238);
    expect(fairy.input()).toEqual({ lastTapAt: 10 });

    clock = 10.6;
    fairy.frame();
    expect(fairy.rig.waveArm.rotation).toBeCloseTo(-ARM_LIFT, 9);
  });

  it("does not wave at a tap on the room around her", async () => {
    clock = 10;
    const { fairy } = await onPhone();
    await commands.touchTap(60, 60);
    expect(fairy.input()).toEqual({ lastTapAt: null });
  });

  it("removes its canvas when it stops", async () => {
    const { fairy, box } = await onPhone();
    fairy.destroy();
    running = null;
    expect(box.querySelector("canvas")).toBeNull();
  });
});
