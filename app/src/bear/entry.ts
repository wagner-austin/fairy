/**
 * The bear's page: a rendered stuffed bear standing in a painted clearing.
 *
 * Tap him and he waves. Tap anywhere else and he walks until he stands under
 * the tap. Left alone he breathes and now and then looks round.
 */
import { Director } from "./director.js";
import { GROUND, backingScale, stagePoint, touchesBear } from "./layout.js";
import { Scene, loadArt } from "./scene.js";

/** The longest gap between two display frames that is played out in full, in milliseconds; a longer one is a pause. */
const LONGEST_FRAME = 250;

/**
 * Start the bear's page.
 *
 * @param doc - The page: it holds the canvas he is drawn on and an output for the hint.
 * @returns A function that stops the page and lets go of its listeners.
 * @throws Error `FAIRY_BEAR_MARKUP` when the page has no canvas or no output, and whatever loading the art throws.
 */
export async function startBear(doc: Document): Promise<() => void> {
  const canvas = doc.querySelector("canvas");
  const output = doc.querySelector("output");
  if (!(canvas instanceof HTMLCanvasElement) || output === null) throw new Error("FAIRY_BEAR_MARKUP: A canvas and an output are required.");
  const art = await loadArt();
  const director = new Director(art.manifest, GROUND);
  const scene = new Scene(canvas, art, director);
  const fit = (): void => { scene.resize(backingScale(canvas.getBoundingClientRect().height, window.devicePixelRatio)); };
  const show = (seconds: number): void => {
    scene.draw(seconds);
    canvas.dataset.clip = director.shot.clip;
    canvas.dataset.picture = String(director.shot.picture);
    canvas.dataset.facing = director.facing;
    canvas.dataset.x = String(Math.round(director.x));
  };
  fit();
  show(0);
  output.textContent = "Tap the bear to say hello. Tap the ground and he walks there.";
  output.className = "ready"; // the page's style lets a ready hint fade out by itself
  const tap = (event: PointerEvent): void => {
    const point = stagePoint(event.clientX, event.clientY, canvas.getBoundingClientRect());
    if (touchesBear(point, director.x)) director.greet();
    else director.walkTo(point.x);
    output.hidden = true;
  };
  canvas.addEventListener("pointerdown", tap);
  window.addEventListener("resize", fit);
  const tick = 1000 / art.manifest.fps;
  let previous: number | null = null;
  let elapsed = 0;
  let owed = 0;
  let request = 0;
  const animate = (now: number): void => {
    const delta = previous === null ? 0 : Math.min(now - previous, LONGEST_FRAME);
    previous = now;
    elapsed += delta;
    owed += delta;
    for (; owed >= tick; owed -= tick) director.step();
    show(elapsed / 1000);
    request = requestAnimationFrame(animate);
  };
  request = requestAnimationFrame(animate);
  return (): void => {
    cancelAnimationFrame(request);
    canvas.removeEventListener("pointerdown", tap);
    window.removeEventListener("resize", fit);
  };
}
