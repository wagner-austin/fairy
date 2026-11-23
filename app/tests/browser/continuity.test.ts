/** Motion and interaction must hold in rendered pixels, not just pose numbers. */
import { expect, it } from "vitest";
import { commands } from "vitest/browser";
import { startFairy } from "../../src/app.js";
import { PLATE_URL } from "../../src/main.js";
import { applyPose } from "../../src/puppet/rig.js";

it("keeps the painted crown identical through every part of a blink", async () => {
  const box = document.createElement("div");
  box.style.cssText = "position:fixed;inset:0;width:824px;height:384px";
  document.body.appendChild(box);
  const fairy = await startFairy({ element: box, plateUrl: PLATE_URL, now: () => 0 });
  fairy.app.ticker.stop();
  try {
    const crown = (blink: number): Uint8ClampedArray => {
      applyPose(fairy.rig, { x: 800, y: 560 }, {
        hoverY: 0, wingAngle: 0, headTilt: 0, armRaise: 0, blink,
      });
      const { pixels, width, height } = fairy.app.renderer.extract.pixels(fairy.rig.head);
      // Top quarter is flowers and hair, safely above the eyes on the authored atlas.
      return new Uint8ClampedArray(pixels.slice(0, width * Math.floor(height / 4) * 4));
    };
    const baseline = crown(0);
    expect(baseline.some((value) => value !== 0)).toBe(true);
    for (const blink of [0.25, 0.5, 0.75, 1]) {
      const actual = crown(blink);
      expect(actual.length).toBe(baseline.length);
      expect(actual.every((value, index) => value === baseline[index])).toBe(true);
    }
  } finally {
    fairy.destroy();
    box.remove();
  }
});

it("moves both rendered wing joints through a beat and boosts them after a real tap", async () => {
  const box = document.createElement("div");
  box.style.cssText = "position:fixed;inset:0;width:824px;height:384px";
  document.body.appendChild(box);
  let clock = 1 / 12; // sin(2*pi*3*t) = 1.
  const fairy = await startFairy({ element: box, plateUrl: PLATE_URL, now: () => clock });
  try {
    expect(fairy.rig.leftWings.rotation).toBeCloseTo(-0.25, 9);
    expect(fairy.rig.rightWings.rotation).toBeCloseTo(0.25, 9);
    clock = 0.25; // sin(2*pi*3*t) = -1.
    fairy.frame();
    expect(fairy.rig.leftWings.rotation).toBeCloseTo(0.25, 9);
    expect(fairy.rig.rightWings.rotation).toBeCloseTo(-0.25, 9);
    clock = 1 + 1 / 12 - 0.6;
    await commands.touchTap(412, 238);
    clock = 1 + 1 / 12;
    fairy.frame();
    expect(fairy.rig.leftWings.rotation).toBeCloseTo(-0.45, 9);
    expect(fairy.rig.rightWings.rotation).toBeCloseTo(0.45, 9);
  } finally {
    fairy.destroy();
    box.remove();
  }
});

it("flies to a room tap, retargets without teleporting, and reacts to a tap on her", async () => {
  const box = document.createElement("div");
  box.style.cssText = "position:fixed;inset:0;width:824px;height:384px";
  document.body.appendChild(box);
  let clock = 10;
  const fairy = await startFairy({ element: box, plateUrl: PLATE_URL, now: () => clock });
  try {
    // x=600 CSS is x=1165.05 stage; y=300 is y=569.71 stage.
    await commands.touchTap(600, 300);
    clock = 11;
    fairy.frame();
    const midway = fairy.rig.root.x;
    expect(midway).toBeGreaterThan(800);
    expect(midway).toBeLessThan(600 / 0.515);
    await commands.touchTap(300, 300);
    fairy.frame();
    expect(fairy.rig.root.x).toBeCloseTo(midway, 6);
    clock = 15; // hover is exactly zero at 15 seconds.
    fairy.frame();
    expect(fairy.rig.root.x).toBeCloseTo(300 / 0.515, 6);
    expect(fairy.rig.root.y).toBeCloseTo((300 - 6.6) / 0.515, 6);
    await commands.touchTap(300, 245);
    expect(fairy.input().lastTapAt).toBe(15);
    clock = 15.2;
    await commands.touchTap(300, 245);
    expect(fairy.input().lastTapAt).toBe(15); // Finish the reaction, as Zamanda does.
  } finally {
    fairy.destroy();
    box.remove();
  }
});

it("changes the room lighting and window atmosphere while she idles", async () => {
  const box = document.createElement("div");
  box.style.cssText = "position:fixed;inset:0;width:824px;height:384px";
  document.body.appendChild(box);
  let clock = 10;
  const fairy = await startFairy({ element: box, plateUrl: PLATE_URL, now: () => clock });
  fairy.app.ticker.stop();
  try {
    const plate = fairy.stage.children[0];
    expect(plate).toBeDefined();
    if (plate === undefined) throw new Error("TEST_ROOM_ABSENT");
    const before = fairy.app.renderer.extract.pixels(plate).pixels;
    clock = 14;
    fairy.frame();
    const after = fairy.app.renderer.extract.pixels(plate).pixels;
    expect(after.some((value, index) => value !== before[index])).toBe(true);
  } finally {
    fairy.destroy();
    box.remove();
  }
});
