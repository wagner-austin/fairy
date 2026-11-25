import { loadPaintings, Scene } from "./scene.js";

export async function startStorybook(doc: Document): Promise<() => void> {
  const canvas = doc.querySelector("canvas");
  const button = doc.querySelector("button");
  const output = doc.querySelector("output");
  if (!(canvas instanceof HTMLCanvasElement) || !(button instanceof HTMLButtonElement) || output === null) throw new Error("FAIRY_STUDY_MARKUP: Canvas, greeting button and output are required.");
  button.disabled = true;
  const paintings = await loadPaintings();
  const scene = new Scene(canvas, paintings);
  scene.draw(0);
  doc.body.append(paintings.environment);
  await paintings.environment.play();
  button.disabled = false;
  const tap = (): void => { scene.sequence.tap(); };
  canvas.addEventListener("pointerdown", tap);
  button.addEventListener("click", tap);
  let previous: number | null = null;
  let elapsed = 0;
  let request = 0;
  const animate = (now: number): void => {
    const delta = previous === null ? 0 : Math.min(now - previous, 100);
    previous = now;
    elapsed += delta;
    scene.sequence.step(delta);
    scene.draw(elapsed / 1000);
    canvas.dataset.moment = scene.sequence.moment;
    canvas.dataset.frame = String(scene.sequence.pose.frame);
    output.textContent = "Tap to catch her attention";
    request = requestAnimationFrame(animate);
  };
  request = requestAnimationFrame(animate);
  return (): void => { cancelAnimationFrame(request); canvas.removeEventListener("pointerdown", tap); button.removeEventListener("click", tap); paintings.environment.pause(); paintings.environment.remove(); };
}
