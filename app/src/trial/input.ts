import { Plane, Raycaster, Vector2, Vector3 } from "three";
import { wear } from "../character/rig.js";
import type { World } from "./world.js";
import { Pace } from "../character/movement.js";

/** Resolve a touch through the same camera that draws the character and floor. */
export function interact(world: World, clientX: number, clientY: number, pace = Pace.Walk): boolean {
  const bounds = world.renderer.domElement.getBoundingClientRect();
  const pointer = new Vector2((clientX - bounds.left) / bounds.width * 2 - 1, -(clientY - bounds.top) / bounds.height * 2 + 1);
  const ray = new Raycaster();
  world.scene.updateMatrixWorld(true);
  ray.setFromCamera(pointer, world.camera);
  const hits = ray.intersectObject(world.character.root, true).filter((hit) => {
    let object = hit.object;
    while (object.parent !== null) {
      if (!object.visible) return false;
      object = object.parent;
    }
    return true;
  });
  if (hits.length > 0) world.performance.react();
  else {
    const point = ray.ray.intersectPlane(new Plane(new Vector3(0, 1, 0), 0), new Vector3());
    if (point !== null) { world.performance.move(point, pace); return true; }
  }
  return false;
}

export function bindControls(world: World, outfit: HTMLButtonElement): () => void {
  const canvas = world.renderer.domElement;
  let selected = 0;
  let lastTap = -Infinity;
  const lastPoint = new Vector2();
  function touch(event: PointerEvent): void {
    const point = new Vector2(event.clientX, event.clientY);
    const running = event.timeStamp - lastTap < 320 && point.distanceTo(lastPoint) < 32;
    const floor = interact(world, event.clientX, event.clientY, running ? Pace.Run : Pace.Walk);
    lastTap = floor && !running ? event.timeStamp : -Infinity;
    lastPoint.copy(point);
  }
  function change(): void {
    selected = (selected + 1) % world.character.outfits.length;
    wear(world.character, selected);
    outfit.textContent = selected === 0 ? "Garden outfit" : "Home outfit";
  }
  canvas.addEventListener("pointerup", touch);
  outfit.addEventListener("click", change);
  return () => {
    canvas.removeEventListener("pointerup", touch);
    outfit.removeEventListener("click", change);
  };
}
