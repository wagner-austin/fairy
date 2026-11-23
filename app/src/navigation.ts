/** Renderer-independent travel: retarget from the current position, never teleport. */
export interface Point {
  readonly x: number;
  readonly y: number;
}

export interface Flight {
  readonly from: Point;
  readonly to: Point;
  readonly start: number;
  readonly duration: number;
}

/** Keep the complete hovering character inside the room's visible stage. */
export function destination(point: Point): Point {
  return { x: Math.max(150, Math.min(1450, point.x)), y: Math.max(330, Math.min(640, point.y)) };
}

/** Ease into and out of a flight, measured in stage pixels and seconds. */
export function position(flight: Flight, time: number): Point {
  const progress = Math.max(0, Math.min(1, (time - flight.start) / flight.duration));
  const eased = progress * progress * (3 - 2 * progress);
  return {
    x: flight.from.x + (flight.to.x - flight.from.x) * eased,
    y: flight.from.y + (flight.to.y - flight.from.y) * eased,
  };
}

/** Plan a new flight from wherever the previous one currently is. */
export function travel(flight: Flight, target: Point, time: number): Flight {
  const from = position(flight, time);
  const to = destination(target);
  return { from, to, start: time, duration: Math.max(0.1, Math.hypot(to.x - from.x, to.y - from.y) / 180) };
}
