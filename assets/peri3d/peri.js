// Peri in 3D, modelled from scratch: every shape here is maths (no image, scan or generated mesh is loaded).
// The pear is a turned profile pushed about like clay; the arms and legs are smooth unions of simple solids turned
// into a mesh; the face is projected onto the skin. `createPeri()` returns the model and its nine moods.
// Units: 1 = a tenth of Peri's old 1000 px drawing. She stands on y = 0, looks towards +z and is about 7.5 tall.
import * as THREE from 'three';

const { sin, cos, PI, max, min, abs, sqrt, floor, exp, hypot } = Math;
const TAU = PI * 2;
const mix = (a, b, t) => a + (b - a) * t;
const clamp = (v, a = 0, b = 1) => min(b, max(a, v));
const smooth = (a, b, v) => { const t = clamp((v - a) / (b - a)); return t * t * (3 - 2 * t); };
const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z);
const rgb = (hex) => { const c = new THREE.Color(hex); return [c.r, c.g, c.b]; };
const mixRgb = (a, b, t) => [mix(a[0], b[0], t), mix(a[1], b[1], t), mix(a[2], b[2], t)];

/* ---------- noise ---------- */
const hash = (x, y, z) => {
  let h = Math.imul(x, 374761393) + Math.imul(y, 668265263) + Math.imul(z, 2147483647 - 1274126177);
  h = Math.imul(h ^ (h >>> 13), 1274126177);
  return ((h ^ (h >>> 16)) >>> 0) / 4294967295;
};
function noise(x, y, z) {
  const X = floor(x), Y = floor(y), Z = floor(z);
  const f = (t) => t * t * t * (t * (t * 6 - 15) + 10);
  const u = f(x - X), v = f(y - Y), w = f(z - Z);
  const row = (j, k) => mix(hash(X, Y + j, Z + k), hash(X + 1, Y + j, Z + k), u);
  return mix(mix(row(0, 0), row(1, 0), v), mix(row(0, 1), row(1, 1), v), w) * 2 - 1;
}
const fbm = (x, y, z) => noise(x, y, z) * 0.6 + noise(x * 2.1 + 9, y * 2.1, z * 2.1) * 0.28 + noise(x * 4.3, y * 4.3 + 5, z * 4.3) * 0.12;

/* ---------- the pear ---------- */
// Half of her outline, from the bottom to the crown: [radius, height].
const OUTLINE = [[0, 1.0], [0.6, 1.02], [1.3, 1.26], [1.93, 1.75], [2.28, 2.35], [2.38, 3.0], [2.27, 3.75], [1.99, 4.45],
  [1.77, 5.1], [1.6, 5.7], [1.27, 6.25], [0.72, 6.6], [0, 6.71]];
const DEPTH = 0.9; // a little flatter from front to back
const profile = new THREE.CatmullRomCurve3(OUTLINE.map(([r, y]) => V(r, y, 0)), false, 'centripetal').getSpacedPoints(400);

export function radiusAt(y) {
  let lo = 0, hi = profile.length - 1;
  while (hi - lo > 1) { const m = (lo + hi) >> 1; if (profile[m].y < y) lo = m; else hi = m; }
  const a = profile[lo], b = profile[hi];
  return max(0, mix(a.x, b.x, clamp((y - a.y) / (b.y - a.y || 1))));
}

const EYE = { x: 0.92, y: 4.27, r: 0.37 };
const CHEEK = { x: 1.27, y: 3.63, r: 0.36 };
const spot = (x, y, z, c, r) => (z > 0 ? hypot(abs(x) - c.x, (y - c.y) * 1.08) / r : 9);

// How far the clay is pushed out (or in) at a point of the skin: hand-made lumps, eye sockets and cheeks.
function push(x, y, z) {
  const eye = spot(x, y, z, EYE, EYE.r);
  const cheek = spot(x, y, z, CHEEK, CHEEK.r);
  return fbm(x * 0.8, y * 0.8, z * 0.8) * 0.085 + noise(x * 3.1, y * 3.1, z * 3.1) * 0.012
    - 0.09 * (1 - smooth(0.75, 1.12, eye)) + 0.045 * smooth(0.95, 1.18, eye) * (1 - smooth(1.18, 1.6, eye))
    + 0.075 * (1 - smooth(0.55, 1.05, cheek));
}
const frontZ = (x, y, out = 0) => {
  const r = radiusAt(y);
  const z = sqrt(max(0.0001, r * r - x * x)) * DEPTH;
  return z + push(x, y, z) + out;
};

const GREEN = { base: rgb('#79ad3a'), light: rgb('#98c04a'), deep: rgb('#4a9133'), teal: rgb('#46a062'), pink: rgb('#f0646e') };
function skin(x, y, z) {
  const face = z > 0 ? 1 - smooth(1.2, 2.1, hypot(x, (y - 4) * 1.1)) : 0; // her face stays clean
  // Dabs of different clays kneaded together: soft-edged patches rather than an even gradient.
  const wx = x + noise(x, y, z + 20) * 0.7, wy = y * 1.25 + noise(x + 30, y, z) * 0.7;
  let c = mixRgb(GREEN.base, GREEN.light, smooth(-0.12, 0.32, fbm(wx * 0.8, wy * 0.8, z * 0.8 + 3)));
  c = mixRgb(c, GREEN.deep, smooth(0.08, 0.42, fbm(wx * 0.7 + 40, wy * 0.7, z * 0.7)) * 0.75);
  c = mixRgb(c, GREEN.teal, smooth(0.17, 0.42, fbm(wx * 0.75, wy * 0.75 + 70, z * 0.75)) * 0.55 * (1 - face));
  return mixRgb(c, GREEN.light, smooth(4.6, 6.6, y) * 0.25);
}

function pearGeometry(cols = 200, rows = 170) {
  const pos = [], col = [], uv = [], idx = [];
  for (let j = 0; j <= rows; j++) {
    const t = (j / rows) * 400, k = min(399, floor(t));
    const a = profile[k], b = profile[k + 1], r = mix(a.x, b.x, t - k), y0 = mix(a.y, b.y, t - k);
    const nx = b.y - a.y, ny = a.x - b.x, nl = hypot(nx, ny);
    for (let i = 0; i <= cols; i++) {
      const th = ((i % cols) / cols) * TAU - PI / 2; // the seam is at her back
      const x = r * cos(th), z = r * sin(th) * DEPTH;
      const d = push(x, y0, z);
      const px = x + (nx / nl) * cos(th) * d, py = y0 + (ny / nl) * d, pz = z + (nx / nl) * sin(th) * d;
      pos.push(px, py, pz);
      let c = skin(x, y0, z);
      const blush = 1 - smooth(0.5, 1.45, spot(x, y0, z, CHEEK, CHEEK.r) + noise(x * 5, y0 * 5, 1) * 0.08);
      c = mixRgb(c, GREEN.pink, blush * 0.95);
      const socket = 1 - smooth(0.95, 1.25, spot(x, y0, z, EYE, EYE.r));
      col.push(...mixRgb(c, rgb('#3f7429'), socket * 0.8));
      uv.push((i / cols) * 5, (j / rows) * 3);
    }
  }
  const w = cols + 1;
  for (let j = 0; j < rows; j++) for (let i = 0; i < cols; i++) {
    const a = j * w + i, b = a + 1, c = a + w, d = c + 1;
    if (j > 0) idx.push(a, d, b);
    if (j < rows - 1) idx.push(a, c, d);
  }
  const g = geometry(pos, idx, col, uv);
  // One smooth normal across the seam and at the poles.
  const n = g.attributes.normal;
  for (let j = 0; j <= rows; j++) {
    const a = j * w, b = a + cols, m = V(n.getX(a) + n.getX(b), n.getY(a) + n.getY(b), n.getZ(a) + n.getZ(b)).normalize();
    n.setXYZ(a, m.x, m.y, m.z); n.setXYZ(b, m.x, m.y, m.z);
  }
  for (let i = 0; i <= cols; i++) { n.setXYZ(i, 0, -1, 0); n.setXYZ(rows * w + i, 0, 1, 0); }
  return g;
}

function geometry(pos, idx, col, uv) {
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  if (col) g.setAttribute('color', new THREE.Float32BufferAttribute(col, 3));
  if (uv) g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
  g.setIndex(idx);
  g.computeVertexNormals();
  return g;
}

/* ---------- solids for arms and legs ---------- */
const blend = (a, b, k) => { const h = max(k - abs(a - b), 0) / k; return min(a, b) - h * h * k * 0.25; };
const ball = (x, y, z, cx, cy, cz, rx, ry = rx, rz = rx) => (hypot((x - cx) / rx, (y - cy) / ry, (z - cz) / rz) - 1) * min(rx, ry, rz);
const rod = (x, y, z, a, b, ra, rb) => {
  const dx = b[0] - a[0], dy = b[1] - a[1], dz = b[2] - a[2];
  const t = clamp(((x - a[0]) * dx + (y - a[1]) * dy + (z - a[2]) * dz) / (dx * dx + dy * dy + dz * dz));
  return hypot(x - a[0] - dx * t, y - a[1] - dy * t, z - a[2] - dz * t) - mix(ra, rb, t);
};

// Surface nets: the mesh where `f` crosses zero inside a box.
function mesh(f, lo, hi, step) {
  const n = [0, 1, 2].map((i) => Math.ceil((hi[i] - lo[i]) / step) + 1);
  const at = (i, j, k) => i + n[0] * (j + n[1] * k);
  const val = new Float32Array(n[0] * n[1] * n[2]);
  for (let k = 0; k < n[2]; k++) for (let j = 0; j < n[1]; j++) for (let i = 0; i < n[0]; i++) {
    val[at(i, j, k)] = f(lo[0] + i * step, lo[1] + j * step, lo[2] + k * step);
  }
  const vert = new Int32Array(val.length).fill(-1), pos = [], idx = [];
  const corners = [...Array(8)].map((_, c) => [c & 1, (c >> 1) & 1, c >> 2]);
  for (let k = 0; k < n[2] - 1; k++) for (let j = 0; j < n[1] - 1; j++) for (let i = 0; i < n[0] - 1; i++) {
    let sx = 0, sy = 0, sz = 0, hits = 0;
    for (let a = 0; a < 8; a++) for (const bit of [1, 2, 4]) {
      if (a & bit) continue;
      const p = corners[a], q = corners[a | bit];
      const va = val[at(i + p[0], j + p[1], k + p[2])], vb = val[at(i + q[0], j + q[1], k + q[2])];
      if (va < 0 === vb < 0) continue;
      const t = va / (va - vb);
      sx += mix(p[0], q[0], t); sy += mix(p[1], q[1], t); sz += mix(p[2], q[2], t); hits++;
    }
    if (!hits) continue;
    vert[at(i, j, k)] = pos.length / 3;
    pos.push(lo[0] + (i + sx / hits) * step, lo[1] + (j + sy / hits) * step, lo[2] + (k + sz / hits) * step);
  }
  const quad = (a, b, c, d, flip) => (flip ? idx.push(a, c, b, a, d, c) : idx.push(a, b, c, a, c, d));
  for (let k = 1; k < n[2] - 1; k++) for (let j = 1; j < n[1] - 1; j++) for (let i = 1; i < n[0] - 1; i++) {
    const inside = val[at(i, j, k)] < 0;
    if (inside !== val[at(i + 1, j, k)] < 0) quad(vert[at(i, j - 1, k - 1)], vert[at(i, j, k - 1)], vert[at(i, j, k)], vert[at(i, j - 1, k)], !inside);
    if (inside !== val[at(i, j + 1, k)] < 0) quad(vert[at(i - 1, j, k - 1)], vert[at(i - 1, j, k)], vert[at(i, j, k)], vert[at(i, j, k - 1)], !inside);
    if (inside !== val[at(i, j, k + 1)] < 0) quad(vert[at(i - 1, j - 1, k)], vert[at(i, j - 1, k)], vert[at(i, j, k)], vert[at(i - 1, j, k)], !inside);
  }
  return { pos, idx };
}
function limb(f, lo, hi, tint, uvOf) {
  const { pos, idx } = mesh((x, y, z) => f(x, y, z) + fbm(x * 2.2 + 5, y * 2.2, z * 2.2) * 0.03, lo, hi, 0.055);
  const col = [], uv = [];
  for (let i = 0; i < pos.length; i += 3) {
    col.push(...mixRgb(skin(pos[i] + 11, pos[i + 1] + 2, pos[i + 2]), GREEN.deep, tint));
    uv.push(...uvOf(pos[i], pos[i + 1], pos[i + 2]));
  }
  return geometry(pos, idx, col, uv);
}

const ARM = { elbow: 0.6, hand: 1.15 };
function armGeometry(s) {
  const f = (X, y, z) => {
    const x = X * s;
    let d = rod(x, y, z, [-0.1, 0, 0], [0.95, 0, 0], 0.31, 0.27);
    d = blend(d, ball(x, y, z, 1.2, -0.02, 0, 0.42, 0.37, 0.34), 0.22);
    return blend(d, rod(x, y, z, [1.08, 0.2, 0.08], [1.17, 0.44, 0.13], 0.15, 0.145), 0.09);
  };
  const lo = s > 0 ? [-0.6, -0.6, -0.6] : [-1.8, -0.6, -0.6], hi = s > 0 ? [1.8, 0.8, 0.6] : [0.6, 0.8, 0.6];
  const g = limb(f, lo, hi, 0.25, (x, y, z) => [x * 0.35, Math.atan2(z, y) / TAU + 0.5]);
  const p = g.attributes.position, si = [], sw = [];
  for (let i = 0; i < p.count; i++) {
    const x = p.getX(i) * s, e = smooth(0.15, 0.6, x), h = smooth(0.7, 1.0, x);
    si.push(0, 1, 2, 0); sw.push(1 - e, e * (1 - h), e * h, 0);
  }
  g.setAttribute('skinIndex', new THREE.Uint16BufferAttribute(si, 4));
  g.setAttribute('skinWeight', new THREE.Float32BufferAttribute(sw, 4));
  return g;
}
const legGeometry = (s) => limb((x, y, z) => max(-y, blend(
  rod(x, y, z, [0, 0.45, 0], [0, 1.5, 0], 0.47, 0.44),
  ball(x, y, z, s * 0.05, 0.27, 0.24, 0.53, 0.33, 0.66), 0.2)), [-0.8, -0.12, -0.7], [0.8, 1.7, 1.1], 0.3,
(x, y, z) => [Math.atan2(x, z) / TAU + 0.5, y * 0.35]);

/* ---------- small parts ---------- */
const tube = (points, r, seg = 28) => new THREE.TubeGeometry(new THREE.CatmullRomCurve3(points.map((p) => V(...p))), seg, r, 10);
// A line drawn on her skin, with round ends.
function drawn(fn, w, r, mat, cy, sag = 0.02) {
  const g = new THREE.Group(), pts = [];
  for (let i = 0; i <= 24; i++) { const x = mix(-w, w, i / 24), y = fn(x / w); pts.push([x, y, 0]); }
  g.userData.line = pts;
  return (cx) => {
    const base = V(cx, cy, frontZ(cx, cy, sag)), p = pts.map(([x, y]) => [x, y, frontZ(cx + x, cy + y, sag) - base.z]);
    g.position.copy(base);
    g.add(new THREE.Mesh(tube(p, r, 40), mat));
    for (const e of [p[0], p[24]]) { const b = new THREE.Mesh(new THREE.SphereGeometry(r, 12, 10), mat); b.position.set(...e); g.add(b); }
    return g;
  };
}
// A patch laid on her skin between two curves, for the open mouth.
function patch(top, bottom, w, cy, out) {
  const N = 28, M = 10, pos = [], idx = [], z0 = frontZ(0, cy);
  for (let i = 0; i <= N; i++) for (let j = 0; j <= M; j++) {
    const u = mix(-1, 1, i / N), x = u * w, y = mix(bottom(u), top(u), j / M);
    pos.push(x, y, frontZ(x, cy + y, out) - z0);
    if (i < N && j < M) { const a = i * (M + 1) + j, b = a + M + 1; idx.push(a, b, b + 1, a, b + 1, a + 1); }
  }
  return geometry(pos, idx);
}

function leafGeometry() {
  // Two skins, front and back, with a midrib and side veins pressed in.
  const N = 48, M = 28, pos = [], col = [], idx = [], L = 1.75;
  const dark = rgb('#3f8a2c'), light = rgb('#79b03f');
  for (const side of [1, -1]) for (let i = 0; i <= N; i++) for (let j = 0; j <= M; j++) {
    const u = i / N, v = (j / M) * 2 - 1;
    const half = 0.56 * Math.pow(sin(PI * Math.pow(u, 0.8)), 0.8) * (1 + 0.035 * sin(u * 44));
    const rib = exp(-((v * half / 0.045) ** 2));
    const vein = exp(-(((((u * 7 - abs(v) * 1.5) % 1) + 1) % 1 - 0.5) ** 2) / 0.012) * (1 - abs(v)) * 0.8;
    const thick = 0.075 * sqrt(max(0, 1 - v ** 4)) * smooth(0, 0.06, u) * smooth(1, 0.94, u);
    const groove = side > 0 ? max(rib, vein) : 0;
    pos.push(-u * L, 0.42 * sin(u * 2.3) - 0.2 * u * u + abs(v) * half * 0.35 + side * thick - groove * 0.03, v * half);
    col.push(...mixRgb(mixRgb(dark, light, 0.35 + 0.35 * noise(u * 5, v * 2, side)), rgb('#2f6d22'), groove * 0.7));
    if (i < N && j < M) {
      const a = (side > 0 ? 0 : (N + 1) * (M + 1)) + i * (M + 1) + j, b = a + M + 1;
      side > 0 ? idx.push(a, a + 1, b + 1, a, b + 1, b) : idx.push(a, b + 1, a + 1, a, b, b + 1);
    }
  }
  return geometry(pos, idx, col);
}

function heartGeometry(r) {
  const s = new THREE.Shape();
  for (let i = 0; i <= 40; i++) {
    const t = (i / 40) * TAU, x = (16 * sin(t) ** 3) / 16 * r, y = (13 * cos(t) - 5 * cos(2 * t) - 2 * cos(3 * t) - cos(4 * t)) / 16 * r;
    i ? s.lineTo(x, y) : s.moveTo(x, y);
  }
  return new THREE.ExtrudeGeometry(s, { depth: r * 0.25, bevelEnabled: true, bevelSize: r * 0.18, bevelThickness: r * 0.2, bevelSegments: 5 }).center();
}
function rounded(w, h, d, r) {
  const s = new THREE.Shape(), x = w / 2, y = h / 2;
  s.moveTo(-x + r, -y); s.lineTo(x - r, -y); s.quadraticCurveTo(x, -y, x, -y + r); s.lineTo(x, y - r);
  s.quadraticCurveTo(x, y, x - r, y); s.lineTo(-x + r, y); s.quadraticCurveTo(-x, y, -x, y - r); s.lineTo(-x, -y + r); s.quadraticCurveTo(-x, -y, -x + r, -y);
  const b = min(d * 0.35, r * 0.6);
  return new THREE.ExtrudeGeometry(s, { depth: d - 2 * b, bevelEnabled: true, bevelSize: b, bevelOffset: -b, bevelThickness: b, bevelSegments: 4, curveSegments: 8 }).center();
}

// Fine fingerprints and tool marks, as a small tiling normal map.
function clayMarks(size = 256) {
  const h = new Float32Array(size * size), wrap = (i) => (i + size) % size;
  const tile = (x, y, f) => {
    const g = (i, j) => hash(((i % f) + f) % f, ((j % f) + f) % f, f), u = x * f, v = y * f, i = floor(u), j = floor(v);
    const a = smooth(0, 1, u - i), b = smooth(0, 1, v - j);
    return mix(mix(g(i, j), g(i + 1, j), a), mix(g(i, j + 1), g(i + 1, j + 1), a), b);
  };
  // Little round dents and short nail marks, scattered by hand (well, by hash).
  const dents = new Float32Array(size * size);
  for (let d = 0; d < 46; d++) {
    const cx = hash(d, 1, 7) * size, cy = hash(d, 2, 7) * size, r = 1.6 + hash(d, 3, 7) * 2.4, a = hash(d, 4, 7) * PI, long = 1 + hash(d, 5, 7) * 2.2;
    for (let j = -12; j <= 12; j++) for (let i = -12; i <= 12; i++) {
      const p = (i * cos(a) + j * sin(a)) / (r * long), q = (j * cos(a) - i * sin(a)) / r;
      dents[wrap(floor(cy) + j) * size + wrap(floor(cx) + i)] += 0.75 * exp(-(p * p + q * q) * 1.4);
    }
  }
  for (let y = 0; y < size; y++) for (let x = 0; x < size; x++) {
    const u = x / size, v = y / size, n = tile(u, v, 6);
    h[y * size + x] = n * 2.2 + tile(u, v, 13) * 0.8 + tile(u, v, 41) * 0.12 - dents[y * size + x];
  }
  const c = document.createElement('canvas'); c.width = c.height = size;
  const ctx = c.getContext('2d'), img = ctx.createImageData(size, size);
  for (let y = 0; y < size; y++) for (let x = 0; x < size; x++) {
    const dx = (h[y * size + wrap(x - 1)] - h[y * size + wrap(x + 1)]) * 2.2, dy = (h[wrap(y + 1) * size + x] - h[wrap(y - 1) * size + x]) * 2.2;
    const l = hypot(dx, dy, 1), o = (y * size + x) * 4;
    img.data.set([(dx / l + 1) * 127.5, (dy / l + 1) * 127.5, (1 / l + 1) * 127.5, 255], o);
  }
  ctx.putImageData(img, 0, 0);
  const t = new THREE.CanvasTexture(c); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.anisotropy = 4;
  return t;
}

/* ---------- moods ---------- */
// R is the arm on the viewer's right. Hands are [x, y, z]; `sh` slides the shoulder round to the front.
const REST = { Lx: -3.05, Ly: 2.85, Lz: 0.55, Rx: 3.05, Ry: 2.85, Rz: 0.55, Lsh: 0.1, Rsh: 0.1,
  leanX: 0, leanZ: 0, turn: 0, lookX: 0, lookY: 0, lid: 1, brow: 0, browTilt: 0, eyeR: 1, hop: 0, zoom: 1,
  smile: 1, grin: 0, frown: 0, small: 0, closed: 0,
  glass: 0, umbrella: 0, phone: 0, watch: 0, nightcap: 0, card: 0, waves: 0, ring: 0, hearts: 0, zzz: 0, party: 0 };
export const MOODS = {
  calm: {},
  listening: { Lx: -0.36, Ly: 2.75, Lz: 2.62, Rx: 0.36, Ry: 2.85, Rz: 2.62, Lsh: 0.65, Rsh: 0.65, leanZ: -0.1, turn: 0.16, lookX: 0.5, lookY: 0.35, waves: 1 },
  thinking: { Rx: 1.42, Ry: 2.72, Rz: 2.35, Rsh: 0.45, Lx: -0.6, Ly: 2.55, Lz: 2.6, Lsh: 0.6, leanZ: 0.05, lookX: 0.35, lookY: 0.15, eyeR: 1.22, brow: 1, browTilt: 0.12, smile: 0, small: 1, glass: 1 },
  worried: { Rx: 3.25, Ry: 3.75, Rz: 1.0, Rsh: 0.3, Lx: -2.75, Ly: 2.35, Lz: 0.6, leanZ: 0.06, turn: 0.12, lookX: 0.9, lookY: 0.4, brow: 1, browTilt: 0.32, smile: 0, frown: 1, card: 1, zoom: 1.08 },
  protective: { Rx: 2.75, Ry: 3.95, Rz: 1.45, Rsh: 0.4, Lx: -2.8, Ly: 2.75, Lz: 1.0, Lsh: 0.2, brow: 1, browTilt: -0.24, umbrella: 1, zoom: 1.45 },
  calling: { Rx: 2.42, Ry: 4.35, Rz: 1.25, Rsh: 0.35, leanZ: -0.05, lookX: 0.35, lookY: 0.1, phone: 1, ring: 1 },
  waiting: { Lx: -0.7, Ly: 2.15, Lz: 2.7, Rx: 0.7, Ry: 2.15, Rz: 2.7, Lsh: 0.65, Rsh: 0.65, leanX: 0.05, lookY: -0.8, lid: 0.72, watch: 1, hearts: 1, zoom: 1.05 },
  happy: { Lx: -2.95, Ly: 5.15, Lz: 0.7, Rx: 2.95, Ry: 5.15, Rz: 0.7, hop: 1, smile: 0, grin: 1, party: 1, zoom: 1.18 },
  sleeping: { Lx: -2.9, Ly: 2.5, Lz: 0.7, Rx: 2.9, Ry: 2.5, Rz: 0.7, leanZ: 0.07, leanX: 0.05, closed: 1, nightcap: 1, zzz: 1, zoom: 1.16 },
};
export const LOOP = 4; // seconds; every idle movement repeats in this time, so the baked clips loop cleanly

/* ---------- the character ---------- */
export function createPeri() {
  const marks = clayMarks(), one = new THREE.Vector2(1, 1);
  const clay = (color, extra = {}) => new THREE.MeshStandardMaterial({ color, roughness: 0.62, ...extra });
  const M = {
    skin: clay('#ffffff', { vertexColors: true, normalMap: marks, normalScale: one.clone().multiplyScalar(0.32), roughness: 0.56 }),
    limb: clay('#ffffff', { vertexColors: true, normalMap: marks, normalScale: one.clone().multiplyScalar(0.25), roughness: 0.58 }),
    lid: clay('#7fb13f'),
    leaf: clay('#ffffff', { vertexColors: true, roughness: 0.6 }),
    eye: clay('#241a17', { roughness: 0.27 }), shine: clay('#ffffff', { roughness: 0.35, emissive: '#ffffff', emissiveIntensity: 0.35 }),
    line: clay('#27381a', { roughness: 0.8 }), brow: clay('#467a2c'), mouth: clay('#5b2a26', { roughness: 0.8 }), tongue: clay('#ee7f7d'),
    stem: clay('#7b5a34', { roughness: 0.8 }), coral: clay('#e4604b'), coralDark: clay('#c74a39'), wood: clay('#6e4430'), cream: clay('#fbe9cd'),
    blue: clay('#4b83c9'), navy: clay('#2f5b98'), gold: clay('#d9a441', { roughness: 0.35, metalness: 0.45 }), lilac: clay('#b99be0'),
    green: clay('#6fae48'), knit: clay('#2f7d62', { roughness: 0.9 }), yellow: clay('#f2c14b'),
    glass: new THREE.MeshStandardMaterial({ color: '#eaf6ff', transparent: true, opacity: 0.12, roughness: 0.05, depthWrite: false }),
  };
  const named = (o, name, parent) => { o.name = name; parent?.add(o); return o; };
  const add = (parent, geo, mat, x = 0, y = 0, z = 0) => { const m = new THREE.Mesh(geo, mat); m.position.set(x, y, z); parent.add(m); return m; };

  const root = named(new THREE.Group(), 'Peri');
  const jump = named(new THREE.Group(), 'jump', root);
  const lean = named(new THREE.Group(), 'lean', jump); // everything above the legs bends from here
  lean.position.y = 1.1;
  const top = named(new THREE.Group(), 'top', lean); top.position.y = -1.1;
  const legs = [-1, 1].map((s) => {
    const g = named(new THREE.Group(), s < 0 ? 'legL' : 'legR', jump); g.position.set(s * 0.77, 1.21, 0.05);
    add(g, legGeometry(s), M.limb, 0, -1.25, 0); return g;
  });
  named(add(top, pearGeometry(), M.skin), 'pear');

  /* face */
  const eyes = [-1, 1].map((s) => {
    const x = s * EYE.x, g = named(new THREE.Group(), s < 0 ? 'eyeL' : 'eyeR', top);
    g.position.set(x, EYE.y, frontZ(x * 1.0, EYE.y, 0.1)); g.rotation.y = s * 0.36;
    const b = add(g, new THREE.SphereGeometry(EYE.r, 40, 28), M.eye); b.scale.z = 0.62;
    const shine = named(add(g, new THREE.SphereGeometry(0.088, 20, 14), M.shine), s < 0 ? 'shineL' : 'shineR');
    const small = add(g, new THREE.SphereGeometry(0.04, 14, 10), M.shine, -0.13, -0.15, 0.185); small.scale.z = 0.5; shine.scale.z = 0.5;
    const shut = named(drawn((u) => 0.17 * u * u - 0.08, 0.29, 0.045, M.line, EYE.y - 0.06, 0.19)(x), s < 0 ? 'shutL' : 'shutR', top);
    const brow = named(drawn((u) => -0.07 * u * u, 0.24, 0.06, M.brow, EYE.y + 0.62, 0.02)(s * 0.9), s < 0 ? 'browL' : 'browR', top);
    const lid = named(add(top, new THREE.SphereGeometry(EYE.r * 0.98, 32, 20), M.lid, x, EYE.y, frontZ(x, EYE.y, 0.02)), s < 0 ? 'lidL' : 'lidR'); lid.rotation.y = s * 0.36;
    return { s, g, shine, shut, brow, lid };
  });
  const MY = 3.67;
  const mouths = {
    smile: drawn((u) => 0.26 * u * u - 0.16, 0.34, 0.052, M.line, MY)(0),
    frown: drawn((u) => -0.15 * u * u + 0.02, 0.25, 0.05, M.line, MY)(0),
    small: drawn((u) => 0.07 * u * u - 0.05, 0.17, 0.05, M.line, MY)(0),
    grin: new THREE.Group(),
  };
  const lower = (u) => 0.14 - 0.52 * sqrt(max(0, 1 - u * u)), upper = (u) => 0.14 - 0.07 * (1 - u * u);
  mouths.grin.position.set(0, MY, frontZ(0, MY));
  add(mouths.grin, patch(upper, lower, 0.42, MY, 0.025), M.mouth);
  add(mouths.grin, patch((u) => -0.17 + 0.05 * (1 - u * u), (u) => -0.15 - 0.19 * sqrt(max(0, 1 - u * u)), 0.24, MY, 0.045), M.tongue);
  for (const k in mouths) named(mouths[k], `mouth_${k}`, top);

  /* stem and leaf */
  const sprig = named(new THREE.Group(), 'sprig', top); sprig.position.set(0.05, 6.6, 0);
  add(sprig, tube([[0, -0.15, 0], [0.02, 0.3, 0], [0.1, 0.65, 0], [0.3, 0.98, 0]], 0.105), M.stem);
  const knob = add(sprig, new THREE.SphereGeometry(0.15, 16, 12), M.stem, 0.32, 1.0, 0); knob.scale.set(1.05, 0.75, 1); knob.rotation.z = -0.6;
  const leaf = named(add(sprig, leafGeometry(), M.leaf, 0.03, 0.3, 0.03), 'leaf');

  /* arms: three loose bones each, placed every frame from where the hand should be */
  const arms = [-1, 1].map((s) => {
    const side = s < 0 ? 'L' : 'R', bones = ['shoulder', 'elbow', 'hand'].map((n) => named(new THREE.Bone(), n + side));
    const m = named(new THREE.SkinnedMesh(armGeometry(s), M.limb), `arm${side}`, top);
    bones.forEach((b, i) => { b.position.x = s * [0, ARM.elbow, ARM.hand][i]; m.add(b); });
    m.updateMatrixWorld(true);
    m.bind(new THREE.Skeleton(bones), m.matrixWorld.clone());
    m.frustumCulled = false;
    return { s, bones, hand: V() };
  });
  const X = V(), Y = V(), Z = V(), basis = new THREE.Matrix4();
  function aim(bone, dir, s) {
    X.copy(dir).multiplyScalar(s); Y.set(-s * 0.55, 1, 0);
    Z.crossVectors(X, Y).normalize(); Y.crossVectors(Z, X).normalize();
    bone.quaternion.setFromRotationMatrix(basis.makeBasis(X, Y, Z));
  }
  function reach(arm, tx, ty, tz, slide) {
    const { s, bones, hand } = arm;
    const r = radiusAt(3.5) - 0.12;
    const p0 = V(s * cos(slide) * r, 3.5, sin(slide) * r * DEPTH);
    hand.set(tx, ty, tz);
    // Never through the tummy: a hand that would be inside is moved out to just off the skin.
    const flat = hypot(hand.x, hand.z / DEPTH), need = radiusAt(hand.y) + 0.3;
    if (flat < need) { hand.x *= need / flat; hand.z *= need / flat; }
    const to = hand.clone().sub(p0), d = to.length(); to.divideScalar(d);
    const k = max(1, d / (ARM.hand * 0.985)), a = ARM.elbow * k, b = (ARM.hand - ARM.elbow) * k;
    const along = (a * a - b * b + d * d) / (2 * d), off = sqrt(max(0, a * a - along * along));
    const pole = V(s * 0.9, -0.5, 0.6); pole.addScaledVector(to, -pole.dot(to)).normalize();
    const elbow = p0.clone().addScaledVector(to, along).addScaledVector(pole, off);
    const flatE = hypot(elbow.x, elbow.z / DEPTH), needE = radiusAt(elbow.y) + 0.16;
    if (flatE < needE) { elbow.x *= needE / flatE; elbow.z *= needE / flatE; }
    bones[0].position.copy(p0); aim(bones[0], elbow.clone().sub(p0).normalize(), s);
    const fore = hand.clone().sub(elbow).normalize();
    bones[1].position.copy(elbow); aim(bones[1], fore, s);
    bones[2].position.copy(hand); aim(bones[2], fore, s);
  }

  /* things she holds */
  const P = {};
  const prop = (name) => (P[name] = named(new THREE.Group(), name, top));
  {
    const g = prop('glass');
    add(g, tube([[0, -0.75, 0], [0, 0.55, 0]], 0.13), M.wood); add(g, new THREE.SphereGeometry(0.17, 16, 12), M.wood, 0, -0.78, 0);
    add(g, new THREE.TorusGeometry(0.72, 0.1, 16, 48), M.wood, 0, 1.3, 0);
    const lens = add(g, new THREE.CylinderGeometry(0.7, 0.7, 0.05, 40), M.glass, 0, 1.3, 0); lens.rotation.x = PI / 2;
    g.rotation.set(-0.08, 0.3, 0.17);
  }
  {
    const g = prop('umbrella'), N = 8, R = 3.35, H = 1.75;
    const canopy = (out) => {
      const pos = [], idx = [], A = N * 12, B = 14;
      for (let i = 0; i <= A; i++) for (let j = 0; j <= B; j++) {
        const t = j / B, ph = (i / A) * TAU, seg = abs(sin((ph * N) / 2)); // 0 on a rib, 1 between two
        const r = R * sin(t * 1.35) / sin(1.35) * (1 - 0.06 * seg * t);
        pos.push(r * cos(ph), H * (cos(t * 1.35) - cos(1.35)) / (1 - cos(1.35)) + 0.22 * seg * t * t + out, r * sin(ph));
        if (i < A && j < B) { const a = i * (B + 1) + j, b = a + B + 1; out > 0 ? idx.push(a, b + 1, a + 1, a, b, b + 1) : idx.push(a, a + 1, b + 1, a, b + 1, b); }
      }
      return geometry(pos, idx);
    };
    const hat = new THREE.Group(); hat.position.set(0, 3.55, 0); g.add(hat);
    add(hat, canopy(0.05), M.coral); add(hat, canopy(-0.02), M.coralDark);
    for (let i = 0; i < N; i++) {
      const a = (i / N) * TAU, pts = [];
      for (let j = 0; j <= 10; j++) { const t = (j / 10) * 1.35; pts.push([R * sin(t) / sin(1.35) * cos(a), H * (cos(t) - cos(1.35)) / (1 - cos(1.35)) + 0.05, R * sin(t) / sin(1.35) * sin(a)]); }
      add(hat, tube(pts, 0.045, 16), M.coralDark); add(hat, new THREE.SphereGeometry(0.1, 12, 10), M.coral, ...pts[10]);
    }
    add(hat, new THREE.SphereGeometry(0.16, 16, 12), M.coralDark, 0, H + 0.12, 0).scale.y = 1.5;
    add(g, tube([[0, 5.2, 0], [0, 2, 0], [0, -0.7, 0], [0.1, -1.05, 0], [0.36, -1.1, 0], [0.48, -0.85, 0]], 0.085, 60), M.coralDark);
    g.rotation.set(-0.2, 0, 0.37);
  }
  {
    const g = prop('phone');
    add(g, rounded(0.72, 1.6, 0.36, 0.2), M.blue, 0, 0.35, 0); add(g, rounded(0.5, 0.52, 0.1, 0.08), M.navy, 0, 0.72, 0.17);
    for (let i = 0; i < 9; i++) add(g, new THREE.SphereGeometry(0.06, 10, 8), M.cream, (i % 3 - 1) * 0.17, 0.25 - floor(i / 3) * 0.17, 0.18);
    add(g, tube([[0.22, 1.05, 0], [0.22, 1.5, 0]], 0.07), M.navy); add(g, new THREE.SphereGeometry(0.09, 12, 10), M.navy, 0.22, 1.52, 0);
    g.rotation.set(0, 0.5, -0.12);
  }
  let hands;
  {
    const g = prop('watch');
    const face = add(g, new THREE.CylinderGeometry(0.58, 0.58, 0.2, 48), M.gold); face.rotation.x = PI / 2;
    add(g, new THREE.TorusGeometry(0.58, 0.1, 14, 48), M.gold, 0, 0, 0.06);
    const dial = add(g, new THREE.CylinderGeometry(0.5, 0.5, 0.05, 48), M.cream, 0, 0, 0.1); dial.rotation.x = PI / 2;
    for (let i = 0; i < 12; i++) add(g, new THREE.SphereGeometry(i % 3 ? 0.022 : 0.04, 8, 6), M.wood, 0.4 * sin(i * PI / 6), 0.4 * cos(i * PI / 6), 0.13);
    hands = [0.34, 0.22].map((l, i) => { const h = named(new THREE.Group(), i ? 'hourHand' : 'minuteHand', g); h.position.z = 0.15; add(h, tube([[0, 0, 0], [0, l, 0]], 0.028), M.wood); return h; });
    add(g, tube([[0, 0.62, 0], [0, 0.78, 0]], 0.09), M.gold); add(g, new THREE.TorusGeometry(0.13, 0.04, 10, 24), M.gold, 0, 0.92, 0);
    g.position.set(0, 2.2, 2.7); g.rotation.x = -0.12;
  }
  {
    const g = prop('nightcap'), pts = [[0, 0, 0], [0.12, 0.7, 0], [0.45, 1.25, 0], [1.0, 1.35, 0.1], [1.35, 0.95, 0.15]].map((p) => V(...p));
    const curve = new THREE.CatmullRomCurve3(pts), pos = [], idx = [], A = 72, B = 60;
    const fr = curve.computeFrenetFrames(B);
    for (let j = 0; j <= B; j++) { const c = curve.getPointAt(j / B); for (let i = 0; i <= A; i++) {
      const a = (i / A) * TAU, r = mix(1.12, 0.1, Math.pow(j / B, 0.8)) * (1 + 0.03 * abs(sin(a * 14)) + 0.02 * sin(j * 1.6));
      const p = c.clone().addScaledVector(fr.normals[j], cos(a) * r).addScaledVector(fr.binormals[j], sin(a) * r); pos.push(p.x, p.y, p.z);
      if (i < A && j < B) { const q = j * (A + 1) + i, w = q + A + 1; idx.push(q, q + 1, w + 1, q, w + 1, w); }
    } }
    add(g, geometry(pos, idx), M.knit);
    const band = add(g, new THREE.TorusGeometry(1.14, 0.2, 16, 60), M.cream, 0, 0.02, 0); band.rotation.x = PI / 2;
    const pom = add(g, new THREE.IcosahedronGeometry(0.3, 4), M.cream, 1.42, 0.78, 0.16), pp = pom.geometry.attributes.position;
    for (let i = 0; i < pp.count; i++) { const f = 1 + 0.14 * noise(pp.getX(i) * 14, pp.getY(i) * 14, pp.getZ(i) * 14); pp.setXYZ(i, pp.getX(i) * f, pp.getY(i) * f, pp.getZ(i) * f); }
    pom.geometry.computeVertexNormals();
    g.position.set(0.12, 6.22, 0); g.rotation.z = -0.1;
  }
  /* things that float around her */
  {
    const g = prop('card'); g.position.set(3.95, 5.15, 0.9);
    add(g, rounded(1.25, 0.95, 0.16, 0.14), M.coral); add(g, rounded(1.0, 0.7, 0.08, 0.08), M.cream, 0, 0, 0.07);
    for (const [y, w] of [[0.14, 0.32], [-0.02, 0.32], [-0.18, 0.18]]) add(g, tube([[-0.34, y, 0.12], [-0.34 + w * 2, y, 0.12]], 0.03), M.coral);
    g.rotation.z = -0.16;
  }
  const arcs = (g, mat) => [0, 1, 2].map((i) => {
    const h = named(new THREE.Group(), `${g.name}${i}`, g), r = 0.45 + i * 0.42, pts = [];
    for (let j = 0; j <= 12; j++) { const a = mix(-0.55, 0.55, j / 12); pts.push([r * cos(a), r * sin(a), 0]); }
    add(h, tube(pts, 0.065), mat); for (const e of [pts[0], pts[12]]) add(h, new THREE.SphereGeometry(0.065, 10, 8), mat, ...e);
    return h;
  });
  prop('waves').position.set(1.95, 5.35, 0.6); P.waves.rotation.z = 0.5;
  prop('ring').position.set(2.95, 5.5, 1.2); P.ring.rotation.z = 0.35;
  const pulses = [...arcs(P.waves, M.green), ...arcs(P.ring, M.blue)];
  const drift = [];
  const floating = (name, list) => { const g = prop(name); list.forEach(([geo, mat, x, y, z], i) => { const h = named(add(g, geo, mat, x, y, z), `${name}${i}`); drift.push({ h, x, y, z, i, kind: name }); }); };
  floating('hearts', [[-2.9, 5.0, 0.4, 0.34], [-2.2, 6.3, 0, 0.24], [2.5, 5.9, 0.2, 0.34], [3.1, 4.6, 0.4, 0.22], [-3.2, 3.9, 0.6, 0.2], [1.7, 7.1, -0.2, 0.2]].map(([x, y, z, r]) => [heartGeometry(r), M.lilac, x, y, z]));
  const zed = (r) => tube([[-r, r, 0], [-r * 0.3, r, 0], [r * 0.9, r * 0.98, 0], [r, r * 0.86, 0], [-r * 0.9, -r * 0.86, 0], [-r, -r, 0], [r * 0.3, -r, 0], [r, -r, 0]], r * 0.17, 60);
  floating('zzz', [[2.2, 6.3, 0.4, 0.2], [2.75, 7.05, 0.3, 0.28], [3.35, 7.95, 0.2, 0.37]].map(([x, y, z, r]) => [zed(r), M.green, x, y, z]));
  const paper = [M.yellow, M.green, M.coral, M.lilac, M.blue];
  floating('party', [...Array(26)].map((_, i) => {
    const a = (i / 26) * TAU, r = 3.3 + hash(i, 1, 1) * 1.1;
    return [i % 3 ? rounded(0.24, 0.13, 0.06, 0.04) : new THREE.SphereGeometry(0.085, 12, 10), paper[i % 5], cos(a) * r, 4.4 + sin(a) * r * 1.0, (hash(i, 2, 2) - 0.5) * 2.5];
  }));

  root.traverse((o) => { if (o.isMesh) { o.castShadow = o.material !== M.glass; o.receiveShadow = true; } });

  /* ---------- movement ---------- */
  const now = { ...REST }, extra = { x: 0, y: 0 };
  let goal = REST, mood = 'calm', tapAt = -9, clock = 0;
  const show = (o, v) => o.scale.setScalar(max(0.0001, v)); // glTF clips cannot hide things, so they shrink away
  const POPS = Object.keys(P);

  function update(t, dt = 1) {
    clock = t;
    const k = 1 - exp(-dt * 8), w = (n, ph = 0) => sin((t / LOOP) * TAU * n + ph); // n whole turns per loop
    for (const key in REST) now[key] = mix(now[key], goal[key], k);
    const n = now;

    // Jumping for joy, and the hop when she is tapped: squash, stretch, land.
    const cheer = abs(sin((t / LOOP) * TAU * 2)) * n.hop, tp = (t - tapAt) / 0.75, tapped = tp > 0 && tp < 1 ? tp : 0;
    const hop = tapped ? max(0, sin((tapped - 0.18) / 0.64 * PI)) * (tapped > 0.18 && tapped < 0.82 ? 1 : 0) : 0;
    const crouch = tapped ? (exp(-(((tapped - 0.09) / 0.07) ** 2)) + exp(-(((tapped - 0.9) / 0.06) ** 2))) * 0.11 : 0;
    const height = cheer * 0.85 + hop * 1.1, breath = w(n.closed > 0.5 ? 1 : 2) * 0.012;
    jump.position.y = height;
    const sy = 1 + breath - crouch + hop * 0.05 - n.hop * 0.07 * exp(-cheer * 9);
    lean.scale.set(1 / sqrt(sy), sy, 1 / sqrt(sy));
    lean.rotation.set(n.leanX - extra.y * 0.04, n.turn + extra.x * 0.16, n.leanZ + w(1) * 0.014 + w(4) * 0.05 * n.hop);
    legs.forEach((g, i) => { const s = i ? 1 : -1; g.rotation.set(-0.35 * min(1, height) * (i ? 1 : -0.8), s * 0.12, s * 0.42 * min(1, height)); });

    // Eyes
    const beat = t % LOOP, close = (at) => exp(-(((beat - at) / 0.055) ** 2));
    const blink = 1 - clamp(max(close(1.3), close(3.35), close(3.6) * (n.lid < 0.9 ? 0 : 1)) * 1.1);
    const lx = clamp(n.lookX + extra.x, -1, 1), ly = clamp(n.lookY + extra.y, -1, 1);
    for (const e of eyes) {
      const open = (1 - n.closed) * (0.08 + 0.92 * blink) * n.lid, big = e.s > 0 ? n.eyeR : 1;
      e.g.scale.set(big, max(0.0001, open * big), n.closed > 0.85 ? 0.0001 : 1);
      e.g.position.x = e.s * EYE.x + lx * 0.05; e.g.position.y = EYE.y + ly * 0.04;
      e.shine.position.set(0.1 + lx * 0.09, 0.13 + ly * 0.09, 0.2);
      const down = max(0.0001, smooth(0.5, 0.9, n.closed)); e.lid.scale.set(down, down, down * 0.5);
      show(e.shut, smooth(0.6, 1, n.closed));
      show(e.brow, n.brow); e.brow.rotation.z = e.s * -n.browTilt;
      e.brow.position.y = EYE.y + 0.62 + (n.browTilt < 0 ? -0.05 : 0.03) + w(1) * 0.015;
    }
    for (const m in mouths) show(mouths[m], n[m] < 0.5 ? 0 : smooth(0.5, 1, n[m]));

    // Leaf: always a little late
    leaf.rotation.set(0.75 + w(1, 1) * 0.08, 0.35, 0.12 + w(2, 0.7) * 0.05 + cheer * 0.25 + hop * 0.35 - crouch * 1.5);
    sprig.rotation.z = -lean.rotation.z * 0.6 + w(1, 0.5) * 0.02;

    // Arms
    const wave = mood === 'happy' ? w(4) * 0.22 : 0, tapLift = hop * 1.5, point = n.card * w(2) * 0.08;
    reach(arms[0], n.Lx - wave, n.Ly + w(2, 0.4) * 0.05 + tapLift * (1 - n.watch), n.Lz + w(1) * 0.03, n.Lsh);
    reach(arms[1], n.Rx + wave + point, n.Ry + w(2, 0.9) * 0.05 + tapLift * (POPS.some((q) => q !== 'party' && n[q] > 0.5) ? 0 : 1), n.Rz, n.Rsh);

    // Props
    for (const q of POPS) show(P[q], n[q]);
    for (const q of ['glass', 'umbrella', 'phone']) P[q].position.copy(arms[1].hand);
    P.glass.position.z += 0.3; P.phone.position.z += 0.1;
    P.umbrella.rotation.z = 0.37 + w(1) * 0.025; P.phone.rotation.z = -0.12 + w(8) * 0.02;
    P.card.position.y = 5.15 + w(1) * 0.12; P.card.rotation.z = -0.16 + w(2) * 0.04;
    hands[0].rotation.z = (-t / LOOP) * TAU; hands[1].rotation.z = -1.1;
    pulses.forEach((h, i) => show(h, 0.86 + 0.14 * w(4, -(i % 3) * 0.9)));
    for (const { h, x, y, z, i, kind } of drift) {
      if (kind === 'party') {
        const f = ((t / LOOP) * 1 + hash(i, 5, 5)) % 1;
        h.position.set(x + sin(f * TAU + i) * 0.25, 8.6 - f * 7.6, z); h.rotation.set(f * TAU * 2 + i, f * TAU + i, i); show(h, smooth(0, 0.08, f) * smooth(1, 0.9, f));
      } else {
        h.position.set(x + w(1, i * 1.7) * 0.1, y + w(1, i * 2.3) * 0.16, z); h.rotation.set(0, w(1, i) * 0.35, w(1, i * 1.3) * 0.14 - (kind === 'zzz' ? 0.12 : 0));
        show(h, 0.92 + 0.12 * w(2, i * 1.9));
      }
    }
  }
  return {
    root, update,
    get mood() { return mood; }, get zoom() { return now.zoom; },
    setMood(m, snap = false) { mood = m; goal = { ...REST, ...MOODS[m] }; if (snap) Object.assign(now, goal); },
    look(x, y) { extra.x = x; extra.y = y; },
    tap() { if (clock - tapAt > 0.8) tapAt = clock; },
    dispose() { root.traverse((o) => { if (o.isMesh) { o.geometry.dispose(); o.material.dispose(); } }); marks.dispose(); },
  };
}

// One looping clip per mood, sampled from the movement above, for any engine that reads glTF.
export function bakeClips(peri, fps = 24) {
  const nodes = []; peri.root.traverse((o) => { if (o.name && o !== peri.root) nodes.push(o); });
  peri.look(0, 0);
  return Object.keys(MOODS).map((m) => {
    peri.setMood(m, true);
    const N = LOOP * fps, times = [...Array(N + 1)].map((_, i) => i / fps), rec = nodes.map(() => [[], [], []]);
    for (const t of times) { peri.update(t, 1); nodes.forEach((o, i) => { rec[i][0].push(...o.position); rec[i][1].push(...o.quaternion); rec[i][2].push(...o.scale); }); }
    const tracks = [];
    nodes.forEach((o, i) => [['position', 3, THREE.VectorKeyframeTrack], ['quaternion', 4, THREE.QuaternionKeyframeTrack], ['scale', 3, THREE.VectorKeyframeTrack]].forEach(([p, size, Track], j) => {
      const v = rec[i][j], still = v.every((q, a) => abs(q - v[a % size]) < 1e-5);
      tracks.push(still ? new Track(`${o.name}.${p}`, [0], v.slice(0, size)) : new Track(`${o.name}.${p}`, times, v));
    }));
    return new THREE.AnimationClip(m, LOOP, tracks);
  });
}
