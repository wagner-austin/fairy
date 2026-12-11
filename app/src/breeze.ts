/** A slow shared gust field, in stage units per second squared. */
export function breeze(seconds: number, phase: number): { readonly x: number; readonly y: number } {
  return { x: 5 * Math.sin(seconds * 0.47) + 3 * Math.sin(seconds * 0.83 + phase),
    y: 2.2 * Math.sin(seconds * 0.61 + phase * 1.7) };
}
