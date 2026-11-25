/** A live composition of Reels paintings and the registered twelve-pose atlas. */
import { Sequence } from "./sequence.js";
import { drawFigure } from "./figure.js";
import { Weather } from "./rain.js";
import { mushroomAngle, mushroomPlace, rockPlace } from "./surface.js";

export interface Paintings {
  readonly background: HTMLImageElement;
  readonly mushroom: HTMLImageElement;
  readonly rock: HTMLImageElement;
  readonly grasses: HTMLImageElement;
  readonly fairy: HTMLImageElement;
  readonly expressions: HTMLImageElement;
}

async function painting(name: string): Promise<HTMLImageElement> {
  const image = new Image();
  image.src = `/storybook/${name}.png`;
  await image.decode();
  return image;
}

export async function loadPaintings(): Promise<Paintings> {
  const [background, mushroom, rock, grasses, fairy, expressions] = await Promise.all([painting("background"), painting("mushroom"), painting("rock"), painting("grasses"), painting("turns-v2"), painting("expressions")]);
  return { background, mushroom, rock, grasses, fairy, expressions };
}

export class Scene {
  readonly sequence = new Sequence();
  private readonly context: CanvasRenderingContext2D;
  private readonly weather: Weather;
  constructor(readonly canvas: HTMLCanvasElement, private readonly paintings: Paintings) {
    if (paintings.fairy.width % 4 !== 0 || paintings.fairy.height % 3 !== 0) throw new Error("FAIRY_STUDY_ATLAS: The atlas must have four columns and three rows.");
    if (paintings.expressions.width !== 1536 || paintings.expressions.height !== 1024) throw new Error("FAIRY_STUDY_EXPRESSIONS: Facial landmarks require the 1536 by 1024 expression sheet.");
    const context = canvas.getContext("2d");
    if (context === null) throw new Error("FAIRY_STUDY_CANVAS: A two-dimensional canvas is required.");
    this.context = context;
    this.weather = new Weather(paintings.mushroom, paintings.rock);
    canvas.width = 1080;
    canvas.height = 1350;
  }

  private layer(image: HTMLImageElement, height: number, x: number, y: number, px = 0.5, py = 1, angle = 0): void {
    const c = this.context;
    const width = height * image.width / image.height;
    c.save(); c.translate(x, y); c.rotate(angle);
    c.drawImage(image, -width * px, -height * py, width, height); c.restore();
  }

  draw(seconds: number): void {
    const c = this.context;
    const p = this.paintings;
    c.drawImage(p.background, 40, 35, p.background.width - 80, p.background.height - 70, 0, 0, 1080, 1350);
    c.fillStyle = `rgba(255,224,151,${String(0.035 + Math.sin(seconds * 0.35) * 0.025)})`;
    c.fillRect(0, 0, 1080, 1350);
    this.weather.background(c, seconds);
    const cap = mushroomPlace; const rock = rockPlace;
    this.layer(p.mushroom, cap.height, cap.x, cap.y, cap.px, cap.py, mushroomAngle(seconds));
    this.layer(p.rock, rock.height, rock.x, rock.y, rock.px, rock.py);
    this.weather.runoff(c, seconds);
    const shadow = c.createRadialGradient(655, 967, 2, 655, 967, 160);
    shadow.addColorStop(0, "#33251666"); shadow.addColorStop(1, "#33251600");
    c.save(); c.translate(655, 967); c.scale(1, 0.1); c.translate(-655, -967);
    c.fillStyle = shadow; c.fillRect(470, 790, 380, 350); c.restore();
    const frame = this.sequence.pose.frame;
    drawFigure(c, p.fairy, p.expressions, frame, seconds, this.sequence.headTransition);
    this.weather.foreground(c, seconds);
    this.layer(p.grasses, 820, 250, 1400, 0.5, 1, Math.sin(seconds * 0.8) * 0.006);
  }
}
