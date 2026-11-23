/** The bundle's entry, loaded as the page loads it: into a page that has #fairy. */

import { expect, it } from "vitest";

it("starts the fairy as the module loads", async () => {
  const root = document.createElement("div");
  root.id = "fairy";
  root.style.cssText = "position:fixed;inset:0";
  document.body.appendChild(root);
  await import("../../src/entry.js");
  expect(root.querySelector("canvas")).not.toBeNull();
});
