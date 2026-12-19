/** The bear page's records: written as one line, read back exactly, and nothing else read as one. */
import { readFileSync } from "node:fs";
import { expect, it } from "vitest";

import { Happening, UNREPORTED, connectionOf, decodeReport, encodeReport } from "../src/bear/report.js";
import type { Report } from "../src/bear/report.js";

// A record as the S23 on its side would send it when he wakes, typed in by hand.
const AWAKE: Report = {
  page: "/bear.html?from=phone", visit: "0b9c2f6e-7a51-4c1d-9a54-3f2d1c7e8a90", happening: Happening.Awake, sinceOpen: 8552,
  arrived: 20, pictures: 88, width: 824, height: 384, pixelRatio: 3.75, connection: "4g", message: "",
};
// The same record's line, written out by hand in the order the interface lists its keys.
const LINE = "{\"page\":\"/bear.html?from=phone\",\"visit\":\"0b9c2f6e-7a51-4c1d-9a54-3f2d1c7e8a90\",\"happening\":\"awake\",\"sinceOpen\":8552,\"arrived\":20,\"pictures\":88,\"width\":824,\"height\":384,\"pixelRatio\":3.75,\"connection\":\"4g\",\"message\":\"\"}";

it("writes a record as one line of JSON and reads that line back as the record", () => {
  expect(encodeReport(AWAKE)).toBe(LINE);
  expect(decodeReport(LINE)).toEqual(AWAKE);
  expect(LINE).not.toContain("\n");
});

it("reads back every record it writes, whatever the record holds", () => {
  // A small generator, so the records differ from seed to seed and repeat exactly.
  for (let seed = 1; seed <= 200; seed += 1) {
    let state = seed * 2654435761 % 4294967296;
    const next = (): number => { state = (state * 1664525 + 1013904223) % 4294967296; return state / 4294967296; };
    const whole = (most: number): number => Math.floor(next() * (most + 1));
    const words = (most: number): string => Array.from({ length: whole(most) }, () => String.fromCodePoint(32 + whole(0x2ff))).join("");
    const pictures = whole(1024);
    const happenings = Object.values(Happening);
    const report: Report = {
      page: words(512), visit: words(64), happening: happenings[whole(happenings.length - 1)] ?? Happening.Opened, sinceOpen: whole(86_400_000),
      arrived: whole(pictures), pictures, width: whole(32_768), height: whole(32_768), pixelRatio: 0.25 + next() * 15.75,
      connection: words(32), message: words(2048),
    };
    const line = encodeReport(report);
    expect(line, `seed ${String(seed)}`).not.toContain("\n");
    expect(decodeReport(line), `seed ${String(seed)}`).toEqual(report);
  }
});

it("refuses a line that is not a record, naming what is wrong with it", () => {
  const altered = (change: Readonly<Record<string, unknown>>): string => JSON.stringify({ ...AWAKE, ...change });
  for (const line of ["null", "[]", "7", "\"awake\""]) expect(() => decodeReport(line), line).toThrow("FAIRY_REPORT: A record must be an object.");
  expect(() => decodeReport("{")).toThrow(SyntaxError);
  expect(() => decodeReport(altered({ battery: 0.4 }))).toThrow("FAIRY_REPORT: battery is not part of a record.");
  for (const happening of ["asleep", 3, null]) expect(() => decodeReport(altered({ happening })), String(happening)).toThrow("FAIRY_REPORT: happening must be one of the page's happenings.");
  for (const [key, most] of [["page", 512], ["visit", 64], ["connection", 32], ["message", 2048]] as const) {
    for (const value of [7, null, "x".repeat(most + 1)]) expect(() => decodeReport(altered({ [key]: value })), key).toThrow(`FAIRY_REPORT: ${key} must be text of at most ${String(most)} characters.`);
    expect(decodeReport(altered({ [key]: "x".repeat(most) }))[key]).toBe("x".repeat(most));
  }
  for (const [key, most] of [["sinceOpen", 86_400_000], ["pictures", 1024], ["width", 32_768], ["height", 32_768]] as const) {
    for (const value of [-1, 0.5, most + 1, "7", null, Number.NaN]) expect(() => decodeReport(altered({ [key]: value })), key).toThrow(`FAIRY_REPORT: ${key} must be a whole number from 0 to ${String(most)}.`);
    expect(decodeReport(altered({ [key]: most }))[key]).toBe(most);
  }
  for (const arrived of [-1, 0.5, 1025, "7"]) expect(() => decodeReport(altered({ arrived })), String(arrived)).toThrow("FAIRY_REPORT: arrived must be a whole number from 0 to 1024.");
  // More pictures arrived than there are.
  expect(() => decodeReport(altered({ arrived: 89 }))).toThrow("FAIRY_REPORT: arrived must not pass pictures.");
  expect(decodeReport(altered({ arrived: 88 })).arrived).toBe(88);
  for (const pixelRatio of [0, -1, 16.5, "2", null]) expect(() => decodeReport(altered({ pixelRatio })), String(pixelRatio)).toThrow("FAIRY_REPORT: pixelRatio must be a number above 0 and at most 16.");
  expect(decodeReport(altered({ pixelRatio: 16 })).pixelRatio).toBe(16);
  // A key left out is refused as the kind of value it should have held.
  const short = Object.fromEntries(Object.entries(AWAKE).filter(([key]) => key !== "message"));
  expect(() => decodeReport(JSON.stringify(short))).toThrow("FAIRY_REPORT: message must be text of at most 2048 characters.");
});

it("reads the connection a browser reports, and says so when it reports none", () => {
  expect(connectionOf({ connection: { effectiveType: "3g", downlink: 1.4 } })).toBe("3g");
  // Safari and Firefox have no connection at all; the others are shapes no browser is known to give.
  for (const browser of [{}, { connection: null }, { connection: "4g" }, { connection: {} }, { connection: { effectiveType: 4 } }]) expect(connectionOf(browser), JSON.stringify(browser)).toBe(UNREPORTED);
});

it("wires the reportSink only in moonstone markup and strips it in build-hosted", () => {
  const sinkCall = "openBear(document, window, { reportSink: '/api/client-log' });";
  for (const pagePath of ["static/bear.html", "static/index.html"]) {
    const html = readFileSync(pagePath, "utf8");
    expect(html, pagePath).toContain(sinkCall);
  }
  const makefile = readFileSync("Makefile", "utf8");
  expect(makefile).toContain("import('./src/hosted/stamp.ts').then(m => m.runStampCli(process.argv.slice(1)))");
  const stamper = readFileSync("src/hosted/stamp.ts", "utf8");
  expect(stamper).toContain('hostedBearHtml.includes("reportSink") || hostedBearHtml.includes("/api/client-log")');
});
