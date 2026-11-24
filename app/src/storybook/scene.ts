/** A live composition of Reels paintings and the registered twelve-pose atlas. */
import { Sequence } from "./sequence.js";

export interface Paintings {
  readonly background: HTMLImageElement;
  readonly mushroom: HTMLImageElement;
  readonly rock: HTMLImageElement;
  readonly grasses: HTMLImageElement;
  readonly fairy: HTMLImageElement;
}

async function painting(name: string): Promise<HTMLImageElement> {
  const image = new Image();
  image.src = `/storybook/${name}.png`;
  await image.decode();
  return image;
}

export async function loadPaintings(): Promise<Paintings> {
  const [background, mushroom, rock, grasses, fairy] = await Promise.all([painting("background"), painting("mushroom"), painting("rock"), painting("grasses"), painting("fairy")]);
  return { background, mushroom, rock, grasses, fairy };
}

export class Scene {
  readonly sequence = new Sequence();
  private readonly context: CanvasRenderingContext2D;
  constructor(readonly canvas: HTMLCanvasElement, private readonly paintings: Paintings) {
    if (paintings.fairy.width % 4 !== 0 || paintings.fairy.height % 3 !== 0) throw new Error("FAIRY_STUDY_ATLAS: The atlas must have four columns and three rows.");
    const context = canvas.getContext("2d");
    if (context === null) throw new Error("FAIRY_STUDY_CANVAS: A two-dimensional canvas is required.");
    this.context = context;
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
    this.layer(p.mushroom, 1150, 880, 1325, 0.68, 0.99, Math.sin(seconds * 0.52) * 0.002);
    this.layer(p.rock, 400, 720, 1335);
    const shadow = c.createRadialGradient(655, 967, 2, 655, 967, 160);
    shadow.addColorStop(0, "#33251666"); shadow.addColorStop(1, "#33251600");
    c.save(); c.translate(655, 967); c.scale(1, 0.1); c.translate(-655, -967);
    c.fillStyle = shadow; c.fillRect(470, 790, 380, 350); c.restore();
    const frame = this.sequence.pose.frame;
    const size = p.fairy.width / 4;
    const height = p.fairy.height / 3;
    const breath = Math.sin(seconds * Math.PI / 2.4) * 0.7;
    c.drawImage(p.fairy, (frame % 4) * size, Math.floor(frame / 4) * height, size, height, 450, 580 - breath, 400, 400 + breath);
    c.strokeStyle = "#dcd4bd7a"; c.lineWidth = 1.1;
    for (let i = 0; i < 70; i += 1) {
      const x = (i * 137.23 + seconds * 18) % 1080;
      const y = (i * 219.7 + seconds * 220) % 1350;
      // The study's rain occupies the open left side; her shelter stays dry.
      if (x < 390 && y > 470) { c.beginPath(); c.moveTo(x, y); c.lineTo(x + 3, y + 22); c.stroke(); }
    }
    this.layer(p.grasses, 820, 250, 1400, 0.5, 1, Math.sin(seconds * 0.8) * 0.006);
  }
}
