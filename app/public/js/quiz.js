// Quiz logic only: no page or 3D code here, so it can be tested on its own.
import { SEGMENTS } from './segments.js';

const RECENT = 5, WINDOW = 40, TARGET = 90;

const lastFew = (history, mode, id) => history.filter(a => a.mode === mode && a.seg === id).slice(-RECENT);

/** Weight 1 when the recent answers are all right, 5 when all wrong, 3 when never asked. */
function weight(history, mode, id) {
  const recent = lastFew(history, mode, id);
  if (!recent.length) return 3;
  return 1 + 4 * recent.filter(a => !a.correct).length / recent.length;
}

export function pickNext(history, { mode, scope, last = null, rand = Math.random }) {
  const pool = SEGMENTS.filter(s => (scope === 'all' || s.side === scope) && s.id !== last)
    .map(s => ({ id: s.id, w: weight(history, mode, s.id) }));
  let r = rand() * pool.reduce((t, p) => t + p.w, 0);
  for (const p of pool) if ((r -= p.w) < 0) return p.id;
  return pool.at(-1).id;
}

export function makeAnswer({ mode, seg, given, scope, scan }) {
  return { id: crypto.randomUUID(), t: new Date().toISOString(), mode, seg, given, correct: seg === given, scope, ...(scan && { scan }) };
}

/** Needs practice now: the latest answer was wrong, or at least 2 of the last 5 were. */
function isWeak(history, mode, id) {
  const recent = lastFew(history, mode, id);
  return recent.length > 0 && (!recent.at(-1).correct || recent.filter(a => !a.correct).length >= 2);
}

/** Stage 1 results; answers given on CT are counted separately in ctquiz.js. */
export function stats(all) {
  const history = all.filter(a => a.mode === 'name' || a.mode === 'find');
  const perSegment = Object.fromEntries(SEGMENTS.map(s =>
    [s.id, { name: { n: 0, correct: 0, weak: isWeak(history, 'name', s.id) }, find: { n: 0, correct: 0, weak: isWeak(history, 'find', s.id) } }]));
  for (const a of history) {
    const cell = perSegment[a.seg][a.mode];
    cell.n++;
    if (a.correct) cell.correct++;
  }
  const recent = history.filter(a => a.scope === 'all').slice(-WINDOW);
  const correct = recent.filter(a => a.correct).length;
  const pct = recent.length ? Math.floor(100 * correct / recent.length) : null;
  return { perSegment, last40: { n: recent.length, correct, pct },
    ready: recent.length === WINDOW && 100 * correct >= TARGET * WINDOW };
}
