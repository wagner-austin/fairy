/** Decode the environment rendered by Reels' original mushroom-fairy compositor. */
export interface Environment {
  readonly video: HTMLVideoElement;
  readonly frame: HTMLCanvasElement;
  dispose(): void;
}

export async function loadEnvironment(url = "/storybook/environment.webm", frame = document.createElement("canvas")): Promise<Environment> {
  const c = frame.getContext("2d", { willReadFrequently: true });
  if (c === null) throw new Error("FAIRY_STUDY_FILM_CANVAS: The environment requires a two-dimensional canvas.");
  const video = document.createElement("video");
  video.muted = true;
  video.loop = true;
  video.playsInline = true;
  video.preload = "auto";
  video.hidden = true;
  let request = 0;
  const capture = (_now: number, metadata: VideoFrameCallbackMetadata): void => {
    const snapshot = new VideoFrame(video);
    c.drawImage(snapshot, 0, 0); snapshot.close();
    video.dataset.frameTime = String(metadata.mediaTime);
    request = video.requestVideoFrameCallback(capture);
  };
  // Register before loading so even a cached first frame cannot pass us.
  // loadeddata and seeked can precede a frame becoming drawable under load.
  const firstFrame = new Promise<void>(resolve => {
    request = video.requestVideoFrameCallback((now, metadata) => {
      frame.width = video.videoWidth; frame.height = video.videoHeight;
      capture(now, metadata); resolve();
    });
  });
  await new Promise<void>((resolve, reject) => {
    video.onloadeddata = (): void => { video.onloadeddata = null; video.onerror = null; resolve(); };
    video.onerror = (): void => { video.cancelVideoFrameCallback(request); video.onloadeddata = null; video.onerror = null; reject(new Error("FAIRY_STUDY_FILM: The Reels environment could not be decoded.")); };
    video.src = url;
  });
  await firstFrame;
  return { video, frame, dispose: (): void => { video.pause(); video.cancelVideoFrameCallback(request); video.remove(); } };
}
