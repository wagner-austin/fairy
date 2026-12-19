/**
 * What the bear's page tells the place it was served from.
 *
 * A page on a phone fails where nobody can see it: the operator opened this
 * one on mobile data, saw the clearing and no bear, and nothing recorded
 * whether it was slow or broken. So the page sends one short record when it
 * opens, when its poster is up, when he wakes, when all his art is here, when
 * it is left, and for every error, each with how long the page had been open
 * and how many of his pictures had arrived. The records go to the page's own
 * origin at `/api/client-log`, the path the corvis stack's pages already
 * report to, where the server keeps each as a line.
 */

/** Where the page's own origin takes a record. */
export const REPORT_PATH = "/api/client-log";

/** What a browser that does not report its connection is recorded as. */
export const UNREPORTED = "unreported";

/** What happened on the page. */
export enum Happening { Opened = "opened", Poster = "poster", Awake = "awake", Whole = "whole", Left = "left", Failed = "failed" }

/** One record, as it is sent. */
export interface Report {
  /** The page's path and query. */
  readonly page: string;
  /** One opening of the page, the same on every record it sends. */
  readonly visit: string;
  readonly happening: Happening;
  /** Whole milliseconds since the page was opened. */
  readonly sinceOpen: number;
  /** How many of his pictures had arrived, and how many there are; both nothing until the manifest has said. */
  readonly arrived: number;
  readonly pictures: number;
  /** The window's size in CSS pixels, and the screen's device pixels for each. */
  readonly width: number;
  readonly height: number;
  readonly pixelRatio: number;
  /** The connection the browser reports, as `4g` or `3g`, or `unreported`. */
  readonly connection: string;
  /** The error's message when something failed, and nothing otherwise. */
  readonly message: string;
}

const KEYS = ["page", "visit", "happening", "sinceOpen", "arrived", "pictures", "width", "height", "pixelRatio", "connection", "message"] as const;

/**
 * Write a record as the one line that is sent.
 *
 * @param report - The record.
 * @returns Its JSON, the keys in the order the interface lists them.
 */
export function encodeReport(report: Report): string {
  return JSON.stringify(Object.fromEntries(KEYS.map(key => [key, report[key]])));
}

function text(record: ReadonlyMap<string, unknown>, key: string, most: number): string {
  const value = record.get(key);
  if (typeof value !== "string" || value.length > most) throw new Error(`FAIRY_REPORT: ${key} must be text of at most ${String(most)} characters.`);
  return value;
}

function count(record: ReadonlyMap<string, unknown>, key: string, most: number): number {
  const value = record.get(key);
  if (typeof value !== "number" || !Number.isInteger(value) || value < 0 || value > most) throw new Error(`FAIRY_REPORT: ${key} must be a whole number from 0 to ${String(most)}.`);
  return value;
}

/**
 * Read a record back from the line that was sent.
 *
 * @param line - The line.
 * @returns The record.
 * @throws Error `FAIRY_REPORT` naming the first thing about the line that is not a record's.
 */
export function decodeReport(line: string): Report {
  const parsed: unknown = JSON.parse(line);
  if (typeof parsed !== "object" || parsed === null || Array.isArray(parsed)) throw new Error("FAIRY_REPORT: A record must be an object.");
  const record = new Map<string, unknown>(Object.entries(parsed));
  for (const key of record.keys()) if (!KEYS.some(known => known === key)) throw new Error(`FAIRY_REPORT: ${key} is not part of a record.`);
  const happening = Object.values(Happening).find(known => known === record.get("happening"));
  if (happening === undefined) throw new Error("FAIRY_REPORT: happening must be one of the page's happenings.");
  const pixelRatio = record.get("pixelRatio");
  if (typeof pixelRatio !== "number" || !(pixelRatio > 0 && pixelRatio <= 16)) throw new Error("FAIRY_REPORT: pixelRatio must be a number above 0 and at most 16.");
  const report = {
    page: text(record, "page", 512), visit: text(record, "visit", 64), happening,
    sinceOpen: count(record, "sinceOpen", 86_400_000), arrived: count(record, "arrived", 1024), pictures: count(record, "pictures", 1024),
    width: count(record, "width", 32_768), height: count(record, "height", 32_768), pixelRatio,
    connection: text(record, "connection", 32), message: text(record, "message", 2048),
  };
  if (report.arrived > report.pictures) throw new Error("FAIRY_REPORT: arrived must not pass pictures.");
  return report;
}

/**
 * The connection a browser reports.
 *
 * @param browser - The browser's `navigator`, which holds a `connection` only in some browsers.
 * @returns Its effective type, as `4g`, or `unreported`.
 */
export function connectionOf(browser: object): string {
  if (!("connection" in browser)) return UNREPORTED;
  const link = browser.connection;
  if (typeof link !== "object" || link === null || !("effectiveType" in link) || typeof link.effectiveType !== "string") return UNREPORTED;
  return link.effectiveType;
}

export class Reporter {
  /**
   * @param win - The page's window: its clock, size, address and beacon.
   * @param meter - The bar that holds how many of his pictures have arrived; its `max` is 1 until the manifest has said how many there are.
   * @param visit - A name for this opening of the page.
   * @param sink - The origin path that receives each beacon line.
   */
  constructor(
    private readonly win: Window,
    private readonly meter: HTMLProgressElement,
    private readonly visit: string,
    private readonly sink = REPORT_PATH,
  ) {}

  /**
   * Send one record. The browser queues it and the page goes on: nothing here waits for the server or hears from it.
   *
   * @param happening - What happened.
   * @param message - The error's message when something failed; cut to the 2048 characters a record carries.
   */
  tell(happening: Happening, message = ""): void {
    const known = this.meter.max > 1;
    const report: Report = {
      page: `${this.win.location.pathname}${this.win.location.search}`.slice(0, 512), visit: this.visit, happening,
      sinceOpen: Math.round(this.win.performance.now()),
      arrived: known ? this.meter.value : 0, pictures: known ? this.meter.max : 0,
      width: this.win.innerWidth, height: this.win.innerHeight, pixelRatio: this.win.devicePixelRatio,
      connection: connectionOf(this.win.navigator), message: message.slice(0, 2048),
    };
    this.win.navigator.sendBeacon(this.sink, encodeReport(report));
  }
}
