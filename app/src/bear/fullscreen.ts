/**
 * Fullscreen-toggle boot: the top-right chip is the page's one way into native
 * fullscreen, matching centipede's `#fs-toggle` control. A refusal surfaces to
 * the page boundary rather than being silently swallowed.
 */

/** The part of `document` the fullscreen chip reads and drives. */
export interface FullscreenPage {
  getElementById(id: string): HTMLElement | null;
  readonly fullscreenEnabled: boolean;
  readonly fullscreenElement: Element | null;
  exitFullscreen(): Promise<void>;
  readonly documentElement: {
    requestFullscreen(options?: FullscreenOptions): Promise<void>;
  };
}

/** Bind the top-right fullscreen chip, hiding it when the browser denies fullscreen. */
export function wireFullscreenToggle(page: FullscreenPage): void {
  const fsToggle = page.getElementById("fs-toggle");
  if (fsToggle === null) return;
  fsToggle.hidden = !page.fullscreenEnabled;
  if (fsToggle.hidden) return;
  fsToggle.addEventListener("click", (): void => {
    if (page.fullscreenElement !== null) {
      void page.exitFullscreen();
      return;
    }
    void page.documentElement.requestFullscreen({ navigationUI: "hide" });
  });
}
