import type { BalloonManifest, Letter } from "../src/balloons/manifest.js";

export function block(id: string, x: number, y = 200, row = 0): Letter {
  return { id, image: `sprites/${id}.png`, role: "letter", row, x, y, width: 100, height: 100,
    colliders: [{ x: 0, y: 0, width: 100, height: 100 }] };
}
export function heartBlock(id = "16_HEART", x = 500, y = 100): Letter {
  return { id, image: `sprites/${id}.png`, role: "heart", row: null, x, y, width: 100, height: 100,
    colliders: [{ x: 0, y: 0, width: 100, height: 100 }] };
}
export function fixture(letters: readonly Letter[] = [block("01_H", 200), block("02_A", 320)]): BalloonManifest {
  return { version: 1, stageWidth: 1200, stageHeight: 1200, pixelRatio: 2, letters };
}
