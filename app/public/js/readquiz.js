// Rules for the reading cases: which marks hit a mucus plug of the published key? No page code here.
export const REACH = 4; // mm: how far a mark may lie from a plug

/** The cases in the order in which they are offered. The first one is the worked example; the numbers of plugs are not told before a case is read. */
export const EXAMPLE = 'read-example';
export const CASES = Array.from({ length: 13 }, (_, i) => `read-${String(i + 1).padStart(2, '0')}`);

const away = (a, b, spacing) => Math.hypot(...a.map((v, i) => (v - b[i]) * spacing[i]));

/** key: [{voxels}], marks: [{at: [x, y, z], seg}]. A mark counts for every plug it lies near, because the key sometimes has a long plug in two pieces. */
export function judgeReading({ key, spacing }, marks) {
  const near = marks.map(m => key.map(p => p.voxels.some(v => away(m.at, v, spacing) <= REACH)));
  const found = key.map((_, i) => near.findIndex(n => n[i])); // number of the mark, or -1
  return { found, missed: found.filter(m => m < 0).length, extra: near.flatMap((n, i) => (n.some(Boolean) ? [] : [i])) };
}

/** The mucus plug score of the reader: segments with at least one marked plug, 0 to 18, and its group in the COPD studies. */
export function plugScore(marks) {
  const segments = new Set(marks.map(m => m.seg).filter(Boolean)).size;
  return { segments, group: segments === 0 ? '0' : segments < 3 ? '1 to 2' : '3 or more', unnamed: marks.filter(m => !m.seg).length };
}

/** What is kept of a reading. */
export const readingAnswer = ({ scan, marks, result, seconds }) => ({ id: crypto.randomUUID(), t: new Date().toISOString(), mode: 'read', scan, seconds: Math.round(seconds),
  of: result.found.length, found: result.found.length - result.missed, extra: result.extra.length, marks: marks.map(m => ({ at: m.at.map(Math.round), seg: m.seg || '' })) });

export const usableReading = a => Boolean(a && a.mode === 'read' && typeof a.scan === 'string' && [a.of, a.found, a.extra, a.seconds].every(n => Number.isInteger(n) && n >= 0) && a.found <= a.of && Array.isArray(a.marks));

/** Only the first reading of each case counts; the example never does. */
export function readingStats(history) {
  const first = new Map();
  for (const a of history) if (a.mode === 'read' && CASES.includes(a.scan) && !first.has(a.scan)) first.set(a.scan, a);
  const all = [...first.values()], sum = k => all.reduce((n, a) => n + a[k], 0);
  return { first, read: all.length, found: sum('found'), of: sum('of'), extra: sum('extra'), clean: all.filter(a => a.found === a.of && !a.extra).length };
}
