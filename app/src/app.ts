/**
 * The page: one PixiJS canvas filling the window, the stage fitted inside it,
 * the home plate behind and the puppet in front.
 *
 * The stage is drawn at the screen's own pixel density, so a phone at 3.75
 * device pixels per CSS pixel draws it sharp rather than enlarging a small
 * picture. A tap on her starts a wave. Full screen and landscape are the web
 * app manifest's (static/manifest.webmanifest), so a phone that adds the
 * page to its home screen opens it that way.
 */

import { Application, Assets, Container, Rectangle, Sprite, type FederatedPointerEvent, type Texture } from "pixi.js";

import { pose, waveProgress, type PuppetInput } from "./puppet/motion.js";
import { position, travel, type Flight } from "./navigation.js";
import { animateAtmosphere, buildAtmosphere } from "./atmosphere.js";
import { applyPose, buildRig, CHARACTER_URL, type Rig } from "./puppet/rig.js";
import { fitStage, STAGE_HEIGHT, STAGE_WIDTH } from "./stage.js";

/** Where her feet rest when she is not lifted: the middle of her stage, above the floor line. */
export const FEET = { x: 800, y: 560 } as const;

/** What the page needs from the world it runs in. */
export interface Host {
  /** The element the canvas goes into, filling it. */
  readonly element: HTMLElement;
  /** The address of the home plate. */
  readonly plateUrl: string;
  /** Seconds on a clock that only runs forward. */
  readonly now: () => number;
}

/** A running page. */
export interface Fairy {
  /** The PixiJS application drawing it. */
  readonly app: Application;
  /** The stage, scaled and placed to fit the element. */
  readonly stage: Container;
  /** Her pieces. */
  readonly rig: Rig;
  /** What she has been asked to react to, as of the last frame. */
  readonly input: () => PuppetInput;
  /** Draw one frame at the host's time. */
  readonly frame: () => void;
  /** Fit the stage to the element's current size. */
  readonly fit: () => void;
  /** Stop drawing and remove the canvas. */
  readonly destroy: () => void;
}

/**
 * Start the page in an element.
 *
 * @param host - The element, the plate's address and the clock.
 * @returns The running page.
 */
export async function startFairy(host: Host): Promise<Fairy> {
  // Missing assets must fail before allocating a renderer.
  const [plateTexture, characterTexture] = await Promise.all([
    Assets.load<Texture>(host.plateUrl),
    Assets.load<Texture>(CHARACTER_URL),
  ]);
  const app = new Application();
  await app.init({
    resizeTo: host.element,
    resolution: window.devicePixelRatio,
    autoDensity: true,
    antialias: true,
    background: 0x000000,
  });
  host.element.appendChild(app.canvas);

  const stage = new Container();
  app.stage.addChild(stage);
  const plate = new Sprite(plateTexture);
  const atmosphere = buildAtmosphere(document.createElement("canvas"));
  plate.addChild(atmosphere.root);
  stage.addChild(plate);

  const rig = buildRig(characterTexture);
  stage.addChild(rig.root);

  let input: PuppetInput = { lastTapAt: null };
  let flight: Flight = { from: FEET, to: FEET, start: host.now(), duration: 1 };
  stage.eventMode = "static";
  stage.hitArea = new Rectangle(0, 0, STAGE_WIDTH, STAGE_HEIGHT);
  stage.on("pointertap", (event: FederatedPointerEvent) => {
    flight = travel(flight, event.getLocalPosition(stage), host.now());
  });
  rig.root.eventMode = "static";
  rig.root.cursor = "pointer";
  rig.root.on("pointertap", (event: FederatedPointerEvent) => {
    event.stopPropagation();
    if (waveProgress(host.now(), input) !== null) return;
    input = { lastTapAt: host.now() };
  });

  const fit = (): void => {
    const placed = fitStage(app.screen.width, app.screen.height);
    stage.scale.set(placed.scale);
    stage.position.set(placed.offsetX, placed.offsetY);
  };
  const frame = (): void => {
    const time = host.now();
    applyPose(rig, position(flight, time), pose(time, input));
    animateAtmosphere(atmosphere, time);
  };
  app.renderer.on("resize", fit);
  fit();
  frame();
  app.ticker.add(frame);

  return {
    app,
    stage,
    rig,
    input: () => input,
    frame,
    fit,
    destroy: (): void => {
      app.destroy(true, { children: true });
      atmosphere.texture.destroy(true);
    },
  };
}
