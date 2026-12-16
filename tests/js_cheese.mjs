// The rolling cheese wheel's pure functions, for tests/test_cheese.py: node tests/js_cheese.mjs <out.json>
// The timeline's cheese visits over 10 h of a looped spec (timeline/cheese.js through buildTimeline) and the wheel's
// pose at 30 fps through its first visit (cheese3d.js cheeseAt), with the distance it has rolled (cheeseDist).
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const imp = (rel) => import(pathToFileURL(path.join(root, rel)).href);
const { buildTimeline } = await imp('src/library/timeline.js');
const { cheeseAt } = await imp('src/library/cheese3d.js');
const { cheeseDist } = await imp('src/library/timeline/cheese.js');

const P = 1200;
const spec = {
  loop: { period: P },
  cheese: { perHour: 3, first: 40, startAfter: 20, horizon: 0.3, size: 155, sizeY: 0.58, focal: 2700,
    ways: [[[0.61, 0.565], [0.53, 0.59], [0.4, 0.6], [0.29, 0.588], [0.235, 0.567]]] },
};
const tl = buildTimeline(spec, { seed: 11, duration: 36000, fps: 30, loopSeconds: 60 });
const visits = tl.events.filter((e) => e.type === 'cheese').map((e) => ({ t: e.t, dur: e.dur, dir: e.dir }));
const ev = tl.events.find((e) => e.type === 'cheese' && e.t >= 0);
const frames = [];
for (let f = 0; f <= Math.floor(ev.dur * 30); f++) {
  const tau = f / 30, st = cheeseAt(ev, tau);
  frames.push({ tau, x: st.x, y: st.y, h: st.h, roll: st.roll, lean: st.lean, s: cheeseDist(ev, tau) });
}
const out = { visits, ev, frames, before: cheeseAt(ev, -0.01), after: cheeseAt(ev, ev.dur + 0.01) };
fs.writeFileSync(process.argv[2], JSON.stringify(out));
