import test from 'node:test';
import assert from 'node:assert/strict';
import { judge, nextCtQuestion, ctStats, describe, confirmed } from '../public/js/ctquiz.js';
import { makeAnswer, stats, pickNext } from '../public/js/quiz.js';
import { SEGMENTS } from '../public/js/segments.js';

// 20 voxel cube, 0.8 mm: RB1 at (5,5,5), middle lobe bronchus at (15,5,5), unnamed at (5,15,5)
const cells = { '5,5,5': 1, '15,5,5': 103, '5,15,5': 200 };
const scan = { meta: { size: [20, 20, 20], spacing: [0.8, 0.8, 0.8], trunks: [{ id: 'middle', code: 103, label: 'Middle lobe bronchus' }],
  check: { by: 'Dr Test', date: '2027-01-01', confirmed: SEGMENTS.map(s => s.id) },
  segments: SEGMENTS.map((s, i) => ({ id: s.id, points: [[i, 1, 1], [i, 2, 2], [i, 3, 3]], depth: [5, 12, 30] })) },
airway: (i, j, k) => cells[`${i},${j},${k}`] ?? 0,
hu: (i, j, k) => (i === 6 && j === 4 ? 60 : cells[`${i},${j},${k}`] ? -950 : -850) }; // (6,4) is an artery

test('a point on or just beside an airway is judged by that airway', () => {
  assert.deepEqual(judge(scan, [5, 5, 5]), { kind: 'segment', id: 'RB1' });
  assert.deepEqual(judge(scan, [7, 5, 5]), { kind: 'segment', id: 'RB1' }); // 1.6 mm away
  assert.deepEqual(judge(scan, [15.3, 5.2, 5]), { kind: 'trunk', name: 'Middle lobe bronchus' });
  assert.deepEqual(judge(scan, [5, 15, 5]), { kind: 'unnamed' });
});

test('a vessel or lung, more than 2.5 mm from any airway, is not an answer', () => {
  assert.deepEqual(judge(scan, [9, 5, 5]), { kind: 'none' }); // 3.2 mm away
  assert.deepEqual(judge(scan, [0, 0, 19]), { kind: 'none' });
});

test('an artery right beside its bronchus is not an answer', () => {
  assert.deepEqual(judge(scan, [6, 4, 5]), { kind: 'dense' }); // 1.1 mm from RB1
});

test('a segment the reader did not confirm is never asked or counted', () => {
  const part = { ...scan, meta: { ...scan.meta, check: { ...scan.meta.check, confirmed: ['RB2', 'RB3'] } } };
  assert.deepEqual(confirmed(part), ['RB2', 'RB3']);
  assert.deepEqual(judge(part, [5, 5, 5]), { kind: 'unconfirmed' });
  for (let i = 0; i < 50; i++) assert.equal(nextCtQuestion([], { mode: 'ct-find', scan: part, last: 'RB2' }).seg, 'RB3');
  const s = ctStats([ans('ct-find', 'RB2', true), ans('ct-find', 'RB3', true), ans('ct-find', 'RB9', true)], 't', ['RB2', 'RB3']);
  assert.deepEqual([s.count, s.of, s.ready], [2, 2, true]);
});

const ans = (mode, seg, ok, s = 't') => makeAnswer({ mode, seg, given: ok ? seg : (seg === 'RB1' ? 'RB2' : 'RB1'), scope: 'all', scan: s });

test('questions do not repeat the last segment and give a point inside the segment', () => {
  for (let i = 0; i < 300; i++) {
    const q = nextCtQuestion([], { mode: 'ct-name', scan, last: 'RB3' });
    assert.notEqual(q.seg, 'RB3');
    assert.ok(scan.meta.segments.find(s => s.id === q.seg).points.includes(q.point));
  }
});

test('finding asks first for segments not yet located on this scan', () => {
  scan.meta.id = 't';
  const h = SEGMENTS.filter(s => s.id !== 'LB4').map(s => ans('ct-find', s.id, true));
  for (let i = 0; i < 50; i++) assert.equal(nextCtQuestion(h, { mode: 'ct-find', scan, last: 'RB3' }).seg, 'LB4');
});

test('the target needs all 18 located; the latest answer for each counts', () => {
  const all = SEGMENTS.map(s => ans('ct-find', s.id, true));
  assert.deepEqual([ctStats(all, 't').count, ctStats(all, 't').ready], [18, true]);
  const slip = [...all, ans('ct-find', 'RB9', false)];
  assert.deepEqual([ctStats(slip, 't').count, ctStats(slip, 't').ready, ctStats(slip, 't').located.RB9], [17, false, false]);
  assert.equal(ctStats(all, 'other').count, 0);
  assert.equal(ctStats(SEGMENTS.map(s => ans('ct-name', s.id, true)), 't').count, 0);
});

test('CT answers never change stage 1 results or questions', () => {
  const h = Array.from({ length: 60 }, () => ans('ct-find', 'RB1', false));
  assert.deepEqual(stats(h).last40, { n: 0, correct: 0, pct: null });
  assert.deepEqual(stats(h).perSegment.RB1.find, { n: 0, correct: 0, weak: false });
  assert.ok(pickNext(h, { mode: 'find', scope: 'all' }));
});

test('answers carry the scan only for CT questions', () => {
  assert.equal(ans('ct-find', 'RB1', true).scan, 't');
  assert.equal('scan' in makeAnswer({ mode: 'find', seg: 'RB1', given: 'RB1', scope: 'all' }), false);
});

test('ring, tube and oval are explained from the angle', () => {
  assert.match(describe(10), /ring/);
  assert.match(describe(80), /tube/);
  assert.match(describe(45), /oval/);
});

test('a scan nobody has checked cannot be scored', () => {
  assert.deepEqual(confirmed({ meta: { ...scan.meta, check: null } }), []);
  assert.equal(ctStats([], 't', []).ready, false);
});
