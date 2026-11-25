/** Seek the real decoder; a paused animation clock does not control media time. */
export async function seekEnvironment(video: HTMLVideoElement, seconds: number): Promise<void> {
  video.pause();
  await new Promise<void>(resolve => {
    video.addEventListener("seeked", () => resolve(), { once: true });
    video.currentTime = seconds;
  });
}
