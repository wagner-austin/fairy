/** Seek the real decoder; a paused animation clock does not control media time. */
import type { Environment } from "../../src/storybook/environment.js";
export async function seekEnvironment(environment: Environment, seconds: number): Promise<void> {
  const video = environment.video;
  video.pause();
  // WebM stores millisecond timestamps for this 24 fps source. Check the
  // captured frame, since currentTime can lead or lag the compositor.
  const target = Math.round(Math.floor(seconds * 24) * 1000 / 24) / 1000;
  if (Number(video.dataset.frameTime) === target && video.currentTime === seconds) return;
  await new Promise<void>(resolve => {
    if (Number(video.dataset.frameTime) === target) video.addEventListener("seeked", () => resolve(), { once: true });
    else {
      const presented = (_now: number, metadata: VideoFrameCallbackMetadata): void => {
        if (Math.abs(metadata.mediaTime - target) < 0.001) resolve();
        else video.requestVideoFrameCallback(presented);
      };
      video.requestVideoFrameCallback(presented);
    }
    video.currentTime = seconds;
  });
}
