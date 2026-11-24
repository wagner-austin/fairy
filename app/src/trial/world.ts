import {
  AmbientLight, CircleGeometry, DirectionalLight, DoubleSide,
  Group, Mesh, MeshBasicMaterial, OrthographicCamera, Scene, SRGBColorSpace,
  Sprite, Texture, TextureLoader, WebGLRenderer,
} from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { assembleCharacter, wear } from "../character/rig.js";
import type { Character } from "../character/rig.js";
import { perform } from "../character/performance.js";
import type { Performance } from "../character/performance.js";
import { dressFairy } from "./decor.js";
import type { Decor } from "./decor.js";

export interface World {
  readonly scene: Scene;
  readonly camera: OrthographicCamera;
  readonly renderer: WebGLRenderer;
  readonly character: Character;
  readonly performance: Performance;
  readonly shadow: Mesh;
  readonly lamp: DirectionalLight;
  readonly motes: Group;
  readonly decor: Decor;
  render: (time: number) => void;
  dispose: () => void;
}

/** Load the shipped GLBs, not reconstructed test geometry. Failures propagate. */
export async function createWorld(canvas: HTMLCanvasElement): Promise<World> {
  const loader = new GLTFLoader();
  const [head, hair, home, garden, motions, plate, atlas, fabric, leaves] = await Promise.all([
    loader.loadAsync("/rose3d/head.glb"), loader.loadAsync("/rose3d/hair.glb"),
    loader.loadAsync("/rose3d/home.glb"), loader.loadAsync("/rose3d/garden.glb"),
    loader.loadAsync("/rose3d/motions.glb"), new TextureLoader().loadAsync("/plate.png"),
    new TextureLoader().loadAsync("/character.png"), new TextureLoader().loadAsync("/rose3d/home-fabric.png"),
    new TextureLoader().loadAsync("/rose3d/foliage.png"),
  ]);
  plate.colorSpace = SRGBColorSpace;
  atlas.colorSpace = SRGBColorSpace;
  fabric.colorSpace = SRGBColorSpace;
  fabric.flipY = false;
  leaves.colorSpace = SRGBColorSpace;
  home.scene.traverse((node) => {
    if (node instanceof Mesh && !Array.isArray(node.material)) node.material.map = fabric;
  });
  const character = assembleCharacter(head.scene, hair.scene, [home.scene, garden.scene], motions.scene, motions.animations);
  character.root.scale.setScalar(170);
  wear(character, 0);
  const scene = new Scene();
  scene.background = plate;
  scene.add(character.root);
  scene.add(new AmbientLight(0xe4c1df, 2));
  const lamp = new DirectionalLight(0xffdb9d, 2.5);
  lamp.position.set(-400, 550, 500);
  scene.add(lamp);
  const rim = new DirectionalLight(0xaabdf0, 1.6);
  rim.position.set(0, 300, -450);
  scene.add(rim);
  const camera = new OrthographicCamera(-800, 800, 360, -360, 1, 4000);
  camera.position.set(0, 1000, 2000);
  camera.lookAt(0, 220, 0);
  scene.add(camera);
  const decor = dressFairy(character, atlas, camera, document.createElement("canvas"), leaves);
  const shadow = new Mesh(new CircleGeometry(1, 48), new MeshBasicMaterial({ color: 0x281521, transparent: true, opacity: 0.35, depthWrite: false }));
  shadow.rotation.x = -Math.PI / 2;
  shadow.scale.set(55, 28, 1);
  shadow.position.y = 0.5;
  scene.add(shadow);
  const motes = new Group();
  const material = new MeshBasicMaterial({ color: 0xffdc82, transparent: true, opacity: 0.8, side: DoubleSide, depthWrite: false });
  for (let index = 0; index < 18; index += 1) {
    const mote = new Mesh(new CircleGeometry(1.5, 8), material.clone());
    mote.position.set(-250 + index * 29, 170 + (index % 5) * 48, -140);
    motes.add(mote);
  }
  scene.add(motes);
  const renderer = new WebGLRenderer({ canvas, antialias: true, alpha: false });
  renderer.setPixelRatio(1);
  renderer.setSize(1600, 720, false);
  const performance = perform(character);
  let previous = 0;
  return {
    scene, camera, renderer, character, performance, shadow, lamp, motes, decor,
    render(time): void {
      camera.getWorldDirection(performance.attention.direction).negate();
      performance.step(Math.max(0, time - previous));
      previous = time;
      decor.animate(time, performance.lift);
      const height = character.root.position.y;
      shadow.scale.set(55 + height * 0.18, 28 + height * 0.09, 1);
      shadow.material.opacity = 0.35 / (1 + height / 65);
      shadow.position.x = character.root.position.x;
      shadow.position.z = character.root.position.z;
      lamp.intensity = 2.5 + 0.45 * Math.sin(time * 1.7) + 0.12 * Math.sin(time * 4.1);
      motes.children.forEach((mote, index) => {
        mote.position.x = -250 + index * 29 + Math.sin(time * 0.5 + index) * 18;
        mote.position.y = 170 + (index % 5) * 48 + Math.sin(time * 0.7 + index * 2) * 12;
        mote.lookAt(camera.position);
      });
      renderer.render(scene, camera);
    },
    dispose(): void {
      performance.mixer.stopAllAction();
      scene.traverse((node) => {
        if (node instanceof Mesh || node instanceof Sprite) {
          if (node instanceof Mesh) node.geometry.dispose();
          const materials = Array.isArray(node.material) ? node.material : [node.material];
          materials.forEach((entry) => {
            for (const value of Object.values(entry)) if (value instanceof Texture) value.dispose();
            entry.dispose();
          });
        }
      });
      plate.dispose();
      renderer.dispose();
    },
  };
}
