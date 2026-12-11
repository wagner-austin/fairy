import type { BalloonManifest, Letter } from "./manifest.js";

/** Two left-aligned lines with a heart spanning their combined height. */
export function clearingLayout(source: BalloonManifest): BalloonManifest {
  const letters: Letter[] = [];
  const rows: readonly (readonly [number, number, number])[] = [[0, 5, 60], [5, 13, 218]];
  for (const [start, end, top] of rows) {
    let left = 110;
    for (const letter of source.letters.slice(start, end)) {
      const scale = 135 / letter.height;
      letters.push(place(letter, left, top, scale));
      left += letter.width * scale + 9;
    }
  }
  const heart = source.letters.find(letter => letter.id === "14_HEART");
  if (heart !== undefined) {
    const right = Math.max(...letters.map(letter => letter.x + letter.width));
    letters.push(place(heart, right + 32, 48, 1.38));
  }
  return { ...source, stageWidth: 1600, stageHeight: 720, letters };
}

function place(letter: Letter, x: number, y: number, scale: number): Letter {
  return { ...letter, x, y, width: letter.width * scale, height: letter.height * scale,
    colliders: letter.colliders.map(box => ({ x: box.x * scale, y: box.y * scale,
      width: box.width * scale, height: box.height * scale })) };
}
