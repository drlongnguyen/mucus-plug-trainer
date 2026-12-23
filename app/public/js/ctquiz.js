// Rules for the CT questions. No page code here.
import { SEGMENTS } from './segments.js';
import { t } from './i18n.js';

const REACH = 2.5; // mm: how far from an airway a click may land and still mean that airway
const AIR = -500;  // HU: denser than this is a vessel or an airway wall
export const UNNAMED = 200;

/** The segments whose names a reader has confirmed on this scan. Only these are taught and scored. */
export const confirmed = scan => scan.meta.check?.confirmed ?? [];

/** Which airway is at this point? The point itself must look like air: arteries run right beside the bronchi. */
export function judge(scan, voxel) {
  const { spacing, trunks } = scan.meta, c = voxel.map(Math.round), r = spacing.map(s => Math.ceil(REACH / s));
  let best = REACH + 1e-6, code = 0;
  for (let k = -r[2]; k <= r[2]; k++) for (let j = -r[1]; j <= r[1]; j++) for (let i = -r[0]; i <= r[0]; i++) {
    const found = scan.airway(c[0] + i, c[1] + j, c[2] + k);
    const d = found && Math.hypot(i * spacing[0], j * spacing[1], k * spacing[2]);
    if (found && d < best) { best = d; code = found; }
  }
  if (!code) return { kind: 'none' };
  if (scan.hu(...c) > AIR) return { kind: 'dense' };
  if (code === UNNAMED) return { kind: 'unnamed' };
  if (code >= 100) return { kind: 'trunk', name: trunks.find(q => q.code === code).label };
  const { id } = SEGMENTS[code - 1];
  return confirmed(scan).includes(id) ? { kind: 'segment', id } : { kind: 'unconfirmed' };
}

/** ids: the confirmed segments of that scan. */
export function ctStats(history, scanId, ids = SEGMENTS.map(s => s.id)) {
  const located = Object.fromEntries(ids.map(id => [id, null])); // null: not tried
  for (const a of history) if (a.mode === 'ct-find' && a.scan === scanId && a.seg in located) located[a.seg] = a.correct;
  const count = Object.values(located).filter(x => x === true).length;
  return { located, count, of: ids.length, ready: ids.length > 0 && count === ids.length };
}

export function nextCtQuestion(history, { mode, scan, last = null, rand = Math.random }) {
  const allowed = SEGMENTS.filter(s => confirmed(scan).includes(s.id)), others = allowed.filter(s => s.id !== last);
  const pool = others.length ? others : allowed, pick = list => list[Math.floor(rand() * list.length)];
  const { located } = ctStats(history, scan.meta.id);
  const latest = {};
  for (const a of history) if (a.mode === mode && a.scan === scan.meta.id) latest[a.seg] = a.correct;
  const open = mode === 'ct-find' ? pool.filter(s => located[s.id] !== true) : pool.filter(s => latest[s.id] !== true);
  const seg = pick(open.length ? open : pool).id;
  return { seg, point: pick(scan.meta.segments.find(s => s.id === seg).points) };
}

/** How an airway looks on the axial slice; angle 0 = straight through the slice, 90 = within it. */
export function describe(angle) {
  if (angle < 30) return t('It runs through the axial slice, so it looks like a ring. Scroll up and down to follow it.');
  if (angle > 60) return t('It runs within the axial slice, so it looks like a tube.');
  return t('It crosses the axial slice at a slant, so it looks oval.');
}
