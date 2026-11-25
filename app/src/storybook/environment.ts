/** Decode the environment rendered by Reels' original mushroom-fairy compositor. */
export async function loadEnvironment(url = "/storybook/environment.webm"): Promise<HTMLVideoElement> {
  const video = document.createElement("video");
  video.muted = true;
  video.loop = true;
  video.playsInline = true;
  video.preload = "auto";
  video.hidden = true;
  await new Promise<void>((resolve, reject) => {
    video.onloadeddata = (): void => { video.onloadeddata = null; video.onerror = null; resolve(); };
    video.onerror = (): void => { video.onloadeddata = null; video.onerror = null; reject(new Error("FAIRY_STUDY_FILM: The Reels environment could not be decoded.")); };
    video.src = url;
  });
  // Complete a decoder seek before the first canvas draw. Under load the
  // loadeddata event can precede the frame becoming available to drawImage.
  await new Promise<void>(resolve => {
    video.onseeked = (): void => { video.onseeked = null; resolve(); };
    video.currentTime = 0;
  });
  return video;
}
