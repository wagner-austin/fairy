import { z } from "zod";

const positive = z.number().positive().finite();
const coordinate = z.number().nonnegative().finite();
const rectangle = z.object({ x: coordinate, y: coordinate, width: positive, height: positive }).strict().readonly();
const sprite = {
  id: z.string().regex(/^\d{2}_[A-Z]+$/),
  image: z.string().regex(/^sprites\/\d{2}_[A-Z]+\.png$/),
  x: coordinate, y: coordinate, width: positive, height: positive,
  colliders: z.array(rectangle).min(1).max(2000).readonly(),
};
const letterItem = z.object({ ...sprite, role: z.literal("letter"), row: z.number().int().nonnegative() }).strict().readonly();
const heartItem = z.object({ ...sprite, role: z.literal("heart"), row: z.null() }).strict().readonly();
const letter = z.discriminatedUnion("role", [letterItem, heartItem]).refine(value => value.colliders.every(box =>
  box.x + box.width <= value.width && box.y + box.height <= value.height), "Collider outside sprite");

/** The studio owns this layout; coordinates are logical pixels, PNGs are 2x. */
export const balloonManifest = z.object({
  version: z.literal(1), stageWidth: positive, stageHeight: positive,
  pixelRatio: z.literal(2), letters: z.array(letter).min(1).max(32).readonly(),
}).strict().readonly().refine(value => new Set(value.letters.map(item => item.id)).size === value.letters.length,
  "Duplicate letter id").refine(value => value.letters.every(item =>
  item.x + item.width <= value.stageWidth && item.y + item.height <= value.stageHeight), "Sprite outside stage");

export type BalloonManifest = z.infer<typeof balloonManifest>;
export type Letter = BalloonManifest["letters"][number];
export type Rectangle = Letter["colliders"][number];
