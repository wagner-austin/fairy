// Linear blend skinning microbenchmark: the per-frame CPU work a PixiJS
// MeshSimple rig would do in TypeScript (4 bone influences per vertex,
// 2D affine bone matrices, result written into a Float32Array).
// Usage: node lbs-bench.mjs <vertices> <bones> <frames>
const [vertices, bones, frames] = process.argv.slice(2).map(Number);
const rest = new Float32Array(vertices * 2);
const out = new Float32Array(vertices * 2);
const boneIdx = new Uint16Array(vertices * 4);
const weight = new Float32Array(vertices * 4);
const mat = new Float32Array(bones * 6);
let seed = 12345;
const rnd = () => { seed = (seed * 1103515245 + 12345) & 0x7fffffff; return seed / 0x7fffffff; };
for (let v = 0; v < vertices; v++) {
  rest[v * 2] = rnd() * 1000; rest[v * 2 + 1] = rnd() * 1000;
  let sum = 0;
  for (let k = 0; k < 4; k++) { boneIdx[v * 4 + k] = Math.floor(rnd() * bones); const w = rnd(); weight[v * 4 + k] = w; sum += w; }
  for (let k = 0; k < 4; k++) weight[v * 4 + k] /= sum;
}
function pose(t) {
  for (let b = 0; b < bones; b++) {
    const a = Math.sin(t + b) * 0.3, c = Math.cos(a), s = Math.sin(a);
    mat.set([c, s, -s, c, Math.sin(t * 0.7 + b) * 5, Math.cos(t * 0.5 + b) * 5], b * 6);
  }
}
function skin() {
  for (let v = 0; v < vertices; v++) {
    const x = rest[v * 2], y = rest[v * 2 + 1];
    let ox = 0, oy = 0;
    for (let k = 0; k < 4; k++) {
      const w = weight[v * 4 + k]; const m = boneIdx[v * 4 + k] * 6;
      ox += w * (mat[m] * x + mat[m + 2] * y + mat[m + 4]);
      oy += w * (mat[m + 1] * x + mat[m + 3] * y + mat[m + 5]);
    }
    out[v * 2] = ox; out[v * 2 + 1] = oy;
  }
}
for (let f = 0; f < 200; f++) { pose(f / 24); skin(); }
const t0 = process.hrtime.bigint();
for (let f = 0; f < frames; f++) { pose(f / 24); skin(); }
const ms = Number(process.hrtime.bigint() - t0) / 1e6;
let check = 0; for (let i = 0; i < out.length; i++) check += out[i];
console.log(JSON.stringify({ node: process.version, arch: process.arch, vertices, bones, frames, msPerFrame: +(ms / frames).toFixed(4), checksum: Math.round(check) }));
