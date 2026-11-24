import { createWorld } from "./world.js";
import { bindControls } from "./input.js";

export async function startTrial(doc: Document): Promise<() => void> {
  const canvas = doc.querySelector("canvas");
  const button = doc.querySelector("button");
  const status = doc.querySelector("output");
  if (!(canvas instanceof HTMLCanvasElement) || !(button instanceof HTMLButtonElement) || status === null) {
    throw new Error("FAIRY_TRIAL_MARKUP: The character study needs its canvas, outfit button and status output.");
  }
  const world = await createWorld(canvas);
  const unbind = bindControls(world, button);
  status.textContent = "Tap the floor to walk · Double-tap to run · Tap her to say hello";
  const start = performance.now();
  world.renderer.setAnimationLoop(() => { world.render((performance.now() - start) / 1000); });
  return () => {
    world.renderer.setAnimationLoop(null);
    unbind();
    world.dispose();
  };
}
