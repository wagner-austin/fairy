/**
 * The bear's page: a rendered stuffed bear standing in a painted clearing.
 *
 * Tap him and he waves. Tap anywhere else and he walks until he stands under
 * the tap. Left alone he breathes and now and then looks round.
 *
 * The page's poster already shows him standing. He wakes, and can be tapped,
 * as soon as the scenery and his breathing have arrived; his other actions
 * follow, and the page says how many of his pictures are here until all are.
 */
import { Director } from "./director.js";
import { GROUND, backingScale, stagePoint, touchesBear } from "./layout.js";
import { Scene, loadArt } from "./scene.js";

/** The longest gap between two display frames that is played out in full, in milliseconds; a longer one is a pause. */
const LONGEST_FRAME = 250;

/** The bear's page, running. */
export interface Bear {
  /** Stops the page and lets go of its listeners. */
  readonly dispose: () => void;
  /** Settles once every picture of him has arrived, and rejects with `FAIRY_BEAR_ART` naming the first that could not be loaded. */
  readonly loaded: Promise<void>;
}

/**
 * Start the bear's page.
 *
 * @param doc - The page: it holds the canvas he is drawn on, an output for the hint and a progress bar for his arriving pictures.
 * @returns The running page, once he is awake.
 * @throws Error `FAIRY_BEAR_MARKUP` when the page lacks one of the three, and whatever loading the scenery and his breathing throws.
 */
export async function startBear(doc: Document): Promise<Bear> {
  const canvas = doc.querySelector("canvas");
  const output = doc.querySelector("output");
  const meter = doc.querySelector("progress");
  if (!(canvas instanceof HTMLCanvasElement) || output === null || meter === null) throw new Error("FAIRY_BEAR_MARKUP: A canvas, an output and a progress bar are required.");
  let awake = false;
  let count = "";
  const { art, rest } = await loadArt((got, all) => {
    count = `${String(got)} of ${String(all)}`;
    meter.max = all;
    meter.value = got;
    meter.hidden = got === all;
    if (!awake) output.textContent = `Waking the bear: ${count} pictures`;
  });
  awake = true;
  const director = new Director(art.manifest, GROUND, clip => art.frames.has(clip));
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
  let tapped = false;
  const tap = (event: PointerEvent): void => {
    const point = stagePoint(event.clientX, event.clientY, canvas.getBoundingClientRect());
    if (touchesBear(point, director.x)) director.greet();
    else director.walkTo(point.x);
    tapped = true;
    output.className = "";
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
    for (; owed >= tick; owed -= tick) {
      director.step();
      // A tap he cannot answer yet is answered in words, until its pictures are here.
      if (tapped) {
        output.textContent = `His pictures for that are still arriving: ${count}.`;
        output.hidden = !director.waits;
      }
    }
    show(elapsed / 1000);
    request = requestAnimationFrame(animate);
  };
  request = requestAnimationFrame(animate);
  return {
    dispose: (): void => {
      cancelAnimationFrame(request);
      canvas.removeEventListener("pointerdown", tap);
      window.removeEventListener("resize", fit);
    },
    loaded: rest,
  };
}
