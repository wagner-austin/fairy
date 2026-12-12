import { afterEach, expect, it } from "vitest";
import { userEvent } from "vitest/browser";
import { wireFullscreenToggle } from "../../src/bear/fullscreen.js";

afterEach(async (): Promise<void> => {
  if (document.fullscreenElement !== null) await document.exitFullscreen();
  await userEvent.cleanup();
  document.body.innerHTML = "";
});

it("enters and exits native fullscreen when clicking the top-right fullscreen chip", async (): Promise<void> => {
  document.body.innerHTML = "<button id=\"fs-toggle\" type=\"button\" aria-label=\"Fullscreen\">FS</button>";
  wireFullscreenToggle(document);
  const button = document.getElementById("fs-toggle");
  if (!(button instanceof HTMLButtonElement)) throw new Error("Missing #fs-toggle button");
  expect(button.hidden).toBe(false);
  await userEvent.click(button);
  await expect.poll(() => document.fullscreenElement).toBe(document.documentElement);
  await userEvent.click(button);
  await expect.poll(() => document.fullscreenElement).toBeNull();
});

it("hides the fullscreen chip in a document where fullscreen is disallowed", (): void => {
  const frame = document.createElement("iframe");
  frame.allow = "fullscreen 'none'";
  document.body.append(frame);
  const doc = frame.contentDocument;
  if (doc === null) throw new Error("Missing iframe document");
  const button = doc.body.appendChild(doc.createElement("button"));
  button.id = "fs-toggle";
  expect(doc.fullscreenEnabled).toBe(false);
  wireFullscreenToggle(doc);
  expect(button.hidden).toBe(true);
  frame.remove();
});

it("leaves native fullscreen untouched when no fullscreen chip is present", (): void => {
  document.body.innerHTML = "";
  wireFullscreenToggle(document);
  expect(document.getElementById("fs-toggle")).toBeNull();
  expect(document.fullscreenElement).toBeNull();
});
