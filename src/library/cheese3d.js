// A wheel of cheese rolling across the floor (Truman 2026-12-16, the signature detail of the Skyrim house: the game's
// physics joke, a cheese wheel knocked loose rolling across the room). timeline/cheese.js plans each visit: a way
// along the floor from behind one thing to behind another, the speed easing off along it. Here it is a wheel built in
// code: a thick round of cheese with rounded edges, a waxed rind on its side and a mottled face with a pressed seal on
// each side, turned by the floor distance over its radius (it rolls, never slides) and wobbling a little about its
// way as an out-of-round wheel does, more as it slows.
//
// creature3d.js renders it into its own texture every frame (an orthographic view from the scene camera's angle down
// at the floor where it is) and composites it onto the plate: lit like the plate around it, hidden behind anything
// clearly nearer than the floor under it and behind the traced things in opts.behind, with a soft contact shadow.
//
// opts: { plate, floor: scene.json events.cheese (horizon, size: the wheel's diameter px at sizeY, focal), behind
//   (region names it goes out of sight behind at its way's ends), colors: { face, mottle, rim, side, speck, seal }
//   (sRGB hex), key, fill, ambient, ambientSat, keyRef, keyMax, shoulder, shadow (creature3d.js), renderOrder (8) }
import * as THREE from 'three';
import { hash3 } from './boxart.js';
import { creatureLayer } from './creature3d.js';
import { cheeseDist } from './timeline/cheese.js';

const BL = 10;                 // the wheel's diameter (units): the floor's `size` px
const R = BL / 2;              // its radius
const T = 3.6;                 // its thickness, side to side
const D_M = 0.33;              // the diameter in meters (the game's big cheese wheels), for its lean in a turn
const TAU = 2 * Math.PI;

// the painted cheeses' pale butter yellow (the plate's shelf wheels and the table's wedge), the rind a little deeper; the
// seal pressed dark enough to see it go round from across the room (the first sample's faint one turned unseen and
// the critic took the wheel for sliding, 2026-12-16)
const COLORS = { face: '#e6d08e', mottle: '#c9a75b', rim: '#bf9a52', side: '#d9be72', speck: '#ad8848', seal: '#8f6a30' };

const hexRgb = (s) => [1, 3, 5].map((i) => parseInt(s.slice(i, i + 2), 16));
const smooth = (x) => { const u = Math.min(1, Math.max(0, x)); return u * u * (3 - 2 * u); };

// Smooth value noise on the plane (cells of 1), about 0..1; seeded by s.
function vnoise(x, y, s) {
  const xi = Math.floor(x), yi = Math.floor(y), fx = x - xi, fy = y - yi;
  const a = hash3(xi + s, yi, 7), b = hash3(xi + 1 + s, yi, 7), c = hash3(xi + s, yi + 1, 7), d = hash3(xi + 1 + s, yi + 1, 7);
  const u = fx * fx * (3 - 2 * fx), v = fy * fy * (3 - 2 * fy);
  return a + (b - a) * u + (c - a) * v + (a - b - c + d) * u * v;
}

// The profile of the wheel, from the middle of one face round its edge to the middle of the other, as [radius, height]
// points spaced evenly along its length (LatheGeometry gives each point an even share of the texture's v), and where
// the face ends and the side begins on it (fractions of its length).
function profile(n = 64) {
  const e = 0.9;                                  // the rounded edge's radius
  const bulge = 0.18;                             // the side bulges out a little at its middle
  const seg = [];
  const add = (p) => seg.push(p);
  for (let i = 0; i <= 10; i++) add([(R - e) * (i / 10), -T / 2]);
  for (let i = 1; i <= 8; i++) { const a = -Math.PI / 2 + (Math.PI / 2) * (i / 8); add([R - e + e * Math.cos(a), -T / 2 + e + e * Math.sin(a)]); }
  for (let i = 1; i <= 8; i++) { const y = -T / 2 + e + (T - 2 * e) * (i / 8); add([R + bulge * Math.sin(Math.PI * (i / 8)), y]); }
  for (let i = 1; i <= 8; i++) { const a = (Math.PI / 2) * (i / 8); add([R - e + e * Math.cos(a), T / 2 - e + e * Math.sin(a)]); }
  for (let i = 9; i >= 0; i--) add([(R - e) * (i / 10), T / 2]);
  const len = [0];
  for (let i = 1; i < seg.length; i++) len.push(len[i - 1] + Math.hypot(seg[i][0] - seg[i - 1][0], seg[i][1] - seg[i - 1][1]));
  const L = len[len.length - 1];
  const at = (s) => {
    let i = 1;
    while (i < len.length - 1 && len[i] < s) i++;
    const w = (s - len[i - 1]) / Math.max(1e-6, len[i] - len[i - 1]);
    return [seg[i - 1][0] + (seg[i][0] - seg[i - 1][0]) * w, seg[i - 1][1] + (seg[i][1] - seg[i - 1][1]) * w];
  };
  const pts = Array.from({ length: n + 1 }, (_, i) => at((L * i) / n));
  pts[0][0] = 0; pts[n][0] = 0;
  return { pts, faceEnd: len[10] / L, sideEnd: len[len.length - 11] / L, L };
}

// The rind's texture over the lathe's (u around, v along the profile): the faces mottled, darker toward their rim, a
// pressed round seal on each; the side a waxed rind with fine streaks and specks. Painted from seeded noise, so the
// same every render.
function wheelTexture(P, C, seed) {
  const W = 512, H = 256;
  const cv = document.createElement('canvas');
  cv.width = W; cv.height = H;
  const g = cv.getContext('2d');
  const img = g.createImageData(W, H);
  const col = Object.fromEntries(Object.entries({ ...COLORS, ...(C ?? {}) }).map(([k, v]) => [k, hexRgb(v)]));
  const mix = (a, b, w) => a.map((v, i) => v + (b[i] - v) * w);
  // a seal on each face: where it sits (radius, angle) and how big
  const seals = [0, 1].map((f) => ({ r: R * (0.42 + 0.16 * hash3(seed, f, 1)), a: TAU * hash3(seed, f, 2), s: R * 0.25 }));
  for (let y = 0; y < H; y++) {
    const v = (y + 0.5) / H;
    for (let x = 0; x < W; x++) {
      const u = (x + 0.5) / W;
      let c;
      if (v < P.faceEnd || v > P.sideEnd) {
        const f = v < P.faceEnd ? 0 : 1;
        const rr = R * (f ? (1 - v) / (1 - P.sideEnd) : v / P.faceEnd) * 0.9;
        const px = rr * Math.cos(TAU * u), py = rr * Math.sin(TAU * u);
        const n = 0.6 * vnoise(px * 0.9, py * 0.9, seed + f * 31) + 0.4 * vnoise(px * 2.6, py * 2.6, seed + f * 57);
        c = mix(col.face, col.mottle, smooth((n - 0.42) / 0.3) * 0.95);
        c = mix(c, col.rim, smooth((rr / (R * 0.9) - 0.72) / 0.28) * 0.65);
        const sl = seals[f], dx = px - sl.r * Math.cos(sl.a), dy = py - sl.r * Math.sin(sl.a), dd = Math.hypot(dx, dy);
        // the seal: a pressed ring and a mark in its middle, darker than the rind
        const ring = Math.exp(-(((dd - sl.s) / (0.2 * sl.s)) ** 2)) + 0.8 * (dd < 0.5 * sl.s ? 1 : 0);
        c = mix(c, col.seal, Math.min(1, ring) * 0.85);
      } else {
        const sv = (v - P.faceEnd) / (P.sideEnd - P.faceEnd);
        const streak = vnoise(u * 90, sv * 3, seed + 3);
        const speck = hash3(Math.floor(u * 260) + seed, Math.floor(sv * 60), 11) > 0.93 ? 1 : 0;
        c = mix(col.side, col.mottle, 0.35 * streak);
        c = mix(c, col.speck, 0.55 * speck);
        // the rounded edges are worn a little darker than the middle of the side
        c = mix(c, col.rim, 0.5 * (1 - Math.sin(Math.PI * sv)));
      }
      const k = (y * W + x) * 4;
      img.data[k] = c[0]; img.data[k + 1] = c[1]; img.data[k + 2] = c[2]; img.data[k + 3] = 255;
    }
  }
  g.putImageData(img, 0, 0);
  const t = new THREE.CanvasTexture(cv);
  t.colorSpace = THREE.SRGBColorSpace;
  t.wrapS = THREE.RepeatWrapping;
  t.anisotropy = 4;
  return t;
}

export function buildWheel(opts = {}) {
  const P = profile();
  const geo = new THREE.LatheGeometry(P.pts.map(([r, y]) => new THREE.Vector2(r, y)), 96);
  const mat = new THREE.MeshStandardMaterial({ map: wheelTexture(P, opts.colors, opts.seed ?? 7), roughness: 0.62, metalness: 0 });
  const mesh = new THREE.Mesh(geo, mat);
  mesh.rotation.z = Math.PI / 2;                  // the lathe's axis (y) becomes the axle (x), across its way
  const spin = new THREE.Group();                 // turns about the axle as it rolls
  spin.position.y = R;
  spin.add(mesh);
  const lean = new THREE.Group();                 // tips about the point where its rind meets the floor
  lean.add(spin);
  const root = new THREE.Group();
  root.add(lean);
  return { root, lean, spin, mesh };
}

const wrapDeg = (a) => ((((a + 180) % 360) + 360) % 360) - 180;

// Where the wheel is tau s into its visit: { x, y (image coords: the floor under it), h (heading, rad), arc (0), roll
// (rad about its axle), lean (rad about its way) }, or null outside the visit.
export function cheeseAt(ev, tau) {
  const P = ev.path ?? [];
  if (P.length < 2 || tau < 0 || tau > ev.dur) return null;
  const s = Math.min(cheeseDist(ev, tau), P[P.length - 1][2]);
  let i = 1;
  while (i < P.length - 1 && P[i][2] < s) i++;
  const a = P[i - 1], b = P[i], w = (s - a[2]) / Math.max(1e-6, b[2] - a[2]);
  const x = a[0] + (b[0] - a[0]) * w, y = a[1] + (b[1] - a[1]) * w;
  const hd = a[3] + wrapDeg(b[3] - a[3]) * w;
  // a whole turn per pi diameters rolled; where it starts is its own
  const roll = TAU * hash3(ev.seed ?? 1, 3, 3) + s / 0.5;
  // it leans into a bend as a rolling wheel does (tan lean = v^2 k / g, k the bend's curvature) and wobbles once a turn
  // as an out-of-round wheel does, a little more as it slows
  const j = Math.min(P.length - 1, i + 1), k0 = Math.max(0, i - 2);
  const dh = (wrapDeg(P[j][3] - P[k0][3]) * Math.PI) / 180 / Math.max(1e-3, P[j][2] - P[k0][2]);   // rad per diameter
  const v = ev.v0 + ((ev.v1 - ev.v0) * Math.min(tau, ev.dur)) / ev.dur;                              // diameters per s
  const bend = Math.atan((v * v * D_M * dh) / 9.81);
  const amp = (1.2 + 1.6 * (tau / ev.dur)) * (Math.PI / 180);
  const lean = bend + amp * Math.sin(roll + TAU * hash3(ev.seed ?? 1, 4, 4));
  return { x, y, h: (hd * Math.PI) / 180, arc: 0, roll, lean };
}

function applyWheel(M, st) {
  M.spin.rotation.x = st.roll;
  M.lean.rotation.z = st.lean;
}

// ---- the layer (creature3d.js composites it: lit from the plate, hidden behind nearer and traced things, a shadow) ----
export function cheeseLayer(ctx, opts) {
  return creatureLayer(ctx, opts, {
    type: 'cheese', BL, span: 15, cy: R, above: [-0.7, -1.5, 0.7, -0.9], ground: [-0.8, -0.1, 0.8, 0.25],
    build: () => buildWheel(opts),
    at: cheeseAt,
    apply: applyWheel,
    footprint: () => [BL * 0.75, T * 1.4],
  });
}
