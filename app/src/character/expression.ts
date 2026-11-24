import { AnimationClip, Euler, Quaternion, QuaternionKeyframeTrack } from "three";

/** Edit joint rotation tracks on the real rig; lengths and weight bindings stay untouched. */
export function expressive(source: AnimationClip, name: string, kind: "rest" | "look" | "walk" | "run" | "fly" | "launch", relaxed: AnimationClip): AnimationClip {
  const clip = source.clone();
  clip.name = name;
  for (const track of clip.tracks) {
    if (!(track instanceof QuaternionKeyframeTrack)) continue;
    const resting = relaxed.tracks.find((candidate) => candidate.name === track.name);
    if (!(resting instanceof QuaternionKeyframeTrack)) throw new Error(`FAIRY_POSE_TRACK: Rest pose lacks ${track.name}.`);
    const reference = new Quaternion().fromArray(resting.values);
    for (const [sample, time] of track.times.entries()) {
      const index = sample * 4;
      const phase = time / clip.duration * Math.PI * 2;
      const rotation = new Quaternion().fromArray(track.values, index);
      const offset = new Euler();
      if (track.name === "Head.quaternion") {
        offset.set(0.035 * Math.sin(phase), (kind === "look" ? 0.24 : 0.055) * Math.sin(phase), 0.065 * Math.sin(phase + 0.6));
      }
      if (track.name.startsWith("upperarm") && kind === "walk") rotation.slerp(reference, 0.78);
      if (track.name.startsWith("lowerarm") && kind === "walk") rotation.slerp(reference, 0.65);
      if (kind === "run") {
        // Upright carriage and loose arms retain the leg cycle without the athletic hunch.
        if (/^(Head|neck|spine|clavicle)/.test(track.name)) rotation.slerp(reference, 0.85);
        if (/^(upperarm|lowerarm|hand)/.test(track.name)) rotation.slerp(reference, 0.65);
      }
      if (kind === "fly" || kind === "launch") {
        // Release the superhero's outstretched arms and downward gaze.
        if (/^(Head|neck|spine|clavicle|hand|index|middle|ring|pinky|thumb)/.test(track.name)) rotation.copy(reference);
        if (/^(upperarm|lowerarm)/.test(track.name)) rotation.slerp(reference, 0.75);
        if (kind === "fly") {
          if (track.name === "pelvis.quaternion") rotation.copy(reference);
          if (track.name.startsWith("thigh")) rotation.slerp(reference, 0.8);
        }
      }
      if (track.name === "spine_03.quaternion") offset.z = 0.035 * Math.sin(phase);
      if (kind === "fly") {
        if (track.name === "calf_l.quaternion") offset.y = 0.3;
        if (track.name === "foot_r.quaternion") offset.y = -0.2;
        if (track.name === "hand_l.quaternion") offset.z = 0.15;
      }
      rotation.multiply(new Quaternion().setFromEuler(offset)).normalize().toArray(track.values, index);
    }
  }
  return clip;
}
