import type { BalloonManifest, Letter } from "./manifest.js";

const LEFT = 72;
const ROW_TOP = 56;
const ROW_STEP = 148;
const LETTER_HEIGHT = 128;
const LETTER_GAP = 7;
const HEART_GAP = 28;
const HEART_TOP = 33;
const HEART_SCALE = 1.24;

/** Left-aligned declared letter rows with any declared heart to their right. */
export function clearingLayout(source: BalloonManifest): BalloonManifest {
  const letters: Letter[] = [];
  const rowIndices = [...new Set(source.letters
    .filter((item): item is Extract<Letter, { readonly role: "letter" }> => item.role === "letter")
    .map(item => item.row))].sort((a, b) => a - b);
  for (const [line, row] of rowIndices.entries()) {
    let left = LEFT;
    const top = ROW_TOP + line * ROW_STEP;
    for (const item of source.letters) {
      if (item.role !== "letter" || item.row !== row) continue;
      const scale = LETTER_HEIGHT / item.height;
      letters.push(place(item, left, top, scale));
      left += item.width * scale + LETTER_GAP;
    }
  }
  const right = letters.reduce((max, item) => Math.max(max, item.x + item.width), LEFT);
  let heartLeft = right + HEART_GAP;
  for (const item of source.letters) {
    if (item.role !== "heart") continue;
    const placed = place(item, heartLeft, HEART_TOP, HEART_SCALE);
    letters.push(placed);
    heartLeft += placed.width + HEART_GAP;
  }
  return { ...source, stageWidth: 1600, stageHeight: 720, letters };
}

function place(letter: Letter, x: number, y: number, scale: number): Letter {
  return { ...letter, x, y, width: letter.width * scale, height: letter.height * scale,
    colliders: letter.colliders.map(box => ({ x: box.x * scale, y: box.y * scale,
      width: box.width * scale, height: box.height * scale })) };
}
