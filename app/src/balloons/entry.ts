import { BalloonScene, loadBalloons } from "./scene.js";
import type { BalloonArt } from "./scene.js";

export interface Balloons { readonly scene: BalloonScene; readonly dispose: () => void }

/** One page lifecycle, including captured multitouch, cancellation and suspension. */
export async function startBalloons(doc: Document, win: Window,
  load: () => Promise<BalloonArt> = () => loadBalloons("balloons")): Promise<Balloons> {
  const canvas = doc.querySelector("canvas");
  const output = doc.querySelector("output");
  if (canvas === null || output === null) throw new Error("BALLOON_MARKUP: Canvas and output required");
  const art = await load();
  const scene = new BalloonScene(canvas, art);
  const fit = (): void => { scene.resize(win.innerWidth, win.innerHeight, win.devicePixelRatio); scene.draw(); };
  fit();
  output.textContent = "Touch or swipe the letters. They gently float home.";
  canvas.dataset.ready = "true";
  const fingers = new Set<number>();
  const move = (event: PointerEvent): void => {
    if (!fingers.has(event.pointerId)) return;
    const box = canvas.getBoundingClientRect();
    scene.world.pointer(event.pointerId, {
      x: (event.clientX - box.left) * art.manifest.stageWidth / box.width,
      y: (event.clientY - box.top) * art.manifest.stageHeight / box.height,
    });
    output.hidden = true;
    scene.draw();
  };
  const down = (event: PointerEvent): void => {
    if (event.button !== 0) return;
    fingers.add(event.pointerId);
    canvas.setPointerCapture(event.pointerId);
    move(event);
  };
  const up = (event: PointerEvent): void => {
    fingers.delete(event.pointerId);
    scene.world.release(event.pointerId);
  };
  let previous: number | null = null;
  let request = 0;
  const pause = (): void => { fingers.clear(); scene.world.releaseAll(); previous = null; };
  const frame = (now: number): void => {
    // Browsers suspend animation frames in hidden tabs; visibility resets the clock.
    if (previous !== null) scene.world.advance((now - previous) / 1000);
    previous = now;
    scene.draw();
    request = win.requestAnimationFrame(frame);
  };
  canvas.addEventListener("pointerdown", down);
  canvas.addEventListener("pointermove", move);
  canvas.addEventListener("pointerup", up);
  canvas.addEventListener("pointercancel", up);
  canvas.addEventListener("lostpointercapture", up);
  win.addEventListener("resize", fit);
  win.addEventListener("blur", pause);
  doc.addEventListener("visibilitychange", pause);
  request = win.requestAnimationFrame(frame);
  const dispose = (): void => {
    win.cancelAnimationFrame(request);
    pause();
    canvas.removeEventListener("pointerdown", down);
    canvas.removeEventListener("pointermove", move);
    canvas.removeEventListener("pointerup", up);
    canvas.removeEventListener("pointercancel", up);
    canvas.removeEventListener("lostpointercapture", up);
    win.removeEventListener("resize", fit);
    win.removeEventListener("blur", pause);
    doc.removeEventListener("visibilitychange", pause);
    win.removeEventListener("pagehide", dispose);
  };
  win.addEventListener("pagehide", dispose, { once: true });
  return { scene, dispose };
}
