// A wheel of cheese rolling across the floor now and then (cheese3d.js draws it; Truman 2026-12-16, the signature
// detail of the Skyrim house: the game's physics joke). It comes out from behind one cover, rolls along the floor on
// its rind, slowing as it goes, and goes out of sight behind another. It rolls, never slides: cheese3d.js turns it by
// the floor distance over its radius.
//
// The floor is the frog's (timeline/frog.js floorScale): horizon, the image row of the eye line; size, the wheel's
// diameter in px at row sizeY; focal, px. Distances along a way are in diameters.
//
// spec (scene.json events.cheese): { perHour, minGap, first, startAfter, endBefore, intro, horizon (0.3), size (155),
//   sizeY (0.58), focal (2700), ways: [[[x, y], ...], ...] (floor paths in image coords, each from out of sight to
//   out of sight; a visit takes one, forward or back unless `oneWay`), speed: [v0, v1] (diameters per s at its start
//   and its end, 2.2 and 1.2), oneWay (false) }
// An event: { type: 'cheese', t, dur, seed, way, hops: [[0, dur]] (creature3d.js draws events that have hops), v0, v1,
//   len (diameters), path: [[x, y, s, h], ...] (image coords, the floor distance from the start in diameters, the
//   heading in degrees: 0 toward the camera, 90 screen right) }
import { r3 } from './random.js';
import { floorTo } from './frog.js';

const r1 = (v) => Math.round(v * 10) / 10;

// A smooth way through the points (Catmull-Rom, centripetal enough for a few hand points): n samples per segment.
function smoothWay(pts, n = 12) {
  if (pts.length < 3) {
    const [a, b] = pts;
    return Array.from({ length: n + 1 }, (_, i) => [a[0] + ((b[0] - a[0]) * i) / n, a[1] + ((b[1] - a[1]) * i) / n]);
  }
  const P = [pts[0], ...pts, pts[pts.length - 1]];
  const out = [];
  for (let k = 1; k < P.length - 2; k++) {
    const [p0, p1, p2, p3] = [P[k - 1], P[k], P[k + 1], P[k + 2]];
    for (let i = 0; i < n; i++) {
      const u = i / n, u2 = u * u, u3 = u2 * u;
      out.push([0, 1].map((c) => 0.5 * (2 * p1[c] + (-p0[c] + p2[c]) * u + (2 * p0[c] - 5 * p1[c] + 4 * p2[c] - p3[c]) * u2
        + (-p0[c] + 3 * p1[c] - 3 * p2[c] + p3[c]) * u3)));
    }
  }
  out.push(pts[pts.length - 1]);
  return out;
}

// The way as [x, y, s, h] samples: s the floor distance from its start (diameters), h the heading there (deg).
export function cheeseWay(F, pts) {
  const w = smoothWay(pts);
  const out = [];
  let s = 0;
  for (let i = 0; i < w.length; i++) {
    const a = w[Math.max(0, i - 1)], b = w[Math.min(w.length - 1, i + 1)];
    if (i > 0) s += floorTo(F, w[i - 1], w[i]).d;
    out.push([r3(w[i][0]), r3(w[i][1]), r3(s), r1(floorTo(F, a, b).h)]);
  }
  return out;
}

// One visit, drawn from r: a way, its direction, and the speed easing off along it.
export function planCheese(F, r) {
  const ways = F.ways ?? [];
  const k = Math.floor(r() * ways.length) % ways.length;
  const fwd = F.oneWay || r() < 0.5;
  const pts = fwd ? ways[k] : ways[k].slice().reverse();
  const path = cheeseWay(F, pts);
  const len = path[path.length - 1][2];
  const [a0, a1] = F.speed ?? [2.2, 1.2];
  const v0 = a0 * (0.9 + 0.2 * r()), v1 = a1 * (0.9 + 0.2 * r());
  // the speed falls off evenly along the visit: the distance is the mean speed times the time
  const dur = (2 * len) / (v0 + v1);
  return { way: k, dir: fwd ? 1 : -1, v0: r3(v0), v1: r3(v1), len: r3(len), dur: r3(dur), hops: [[0, r3(dur)]], path };
}

// The floor distance (diameters) the wheel has rolled tau s into its visit.
export function cheeseDist(ev, tau) {
  const u = Math.min(Math.max(tau, 0), ev.dur);
  return ev.v0 * u + ((ev.v1 - ev.v0) * u * u) / (2 * ev.dur);
}

// The timeline stream (ambient.js): one visit at a time (it rolls a few seconds, minGap keeps visits well apart).
export function cheeses({ spec, stream }) {
  const C = spec?.cheese;
  if (!C?.perHour || !C.ways?.length) return;
  stream('cheese', { minGap: 240, ...C }, (r, t) => ({ type: 'cheese', t: r3(t), seed: Math.floor(r() * 2147483647), ...planCheese(C, r) }));
}
