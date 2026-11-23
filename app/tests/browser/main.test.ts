/** The page's entry in real Chromium: it starts in #fairy and refuses a page without one. */

import { describe, expect, it } from "vitest";

import { ROOT_ID, main } from "../../src/main.js";

describe("the entry", () => {
  it("refuses a page with no #fairy element by name", async () => {
    await expect(main(document)).rejects.toThrow(/^FAIRY_ROOT_MISSING: the page has no #fairy element$/);
  });

  it("starts the fairy in #fairy", async () => {
    const root = document.createElement("div");
    root.id = ROOT_ID;
    root.style.cssText = "position:fixed;inset:0";
    document.body.appendChild(root);
    await main(document);
    expect(root.querySelector("canvas")).not.toBeNull();
  });
});
