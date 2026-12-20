import test from 'node:test';
import assert from 'node:assert/strict';
import { pickNext, makeAnswer, stats } from '../public/js/quiz.js';
import { SEGMENTS } from '../public/js/segments.js';

let n = 0;
const a = (seg, correct, o = {}) => ({ id: `x${n++}`, t: '2026-12-20T10:00:00Z', mode: 'name', seg,
  given: correct ? seg : (seg === 'RB1' ? 'RB2' : 'RB1'), correct, scope: 'all', ...o });
function seeded(seed = 1) { return () => ((seed = (seed * 16807) % 2147483647) / 2147483647); }
function draw(history, opts, times = 6000) {
  const rand = seeded(7), count = {};
  for (let i = 0; i < times; i++) { const s = pickNext(history, { mode: 'name', scope: 'all', rand, ...opts }); count[s] = (count[s] ?? 0) + 1; }
  return count;
}
const known = SEGMENTS.flatMap(s => Array.from({ length: 5 }, () => a(s.id, true)));

test('the same segment is never asked twice in a row', () => {
  assert.equal(draw([], { last: 'RB4' }).RB4, undefined);
});

test('scope limits the question to one lung', () => {
  const left = Object.keys(draw([], { scope: 'left' }));
  assert.equal(left.length, 8);
  assert.ok(left.every(s => s.startsWith('L')));
  assert.equal(Object.keys(draw([], { scope: 'right' })).length, 10);
});

test('a segment you keep getting wrong comes back at least 3 times as often', () => {
  const c = draw([...known, ...Array.from({ length: 5 }, () => a('RB9', false))], {});
  assert.ok(c.RB9 >= 3 * c.RB1, `${c.RB9} vs ${c.RB1}`);
  assert.ok(c.RB1 > 0);
});

test('only the last 5 answers in the same mode decide how often it comes back', () => {
  const old = [...Array.from({ length: 9 }, () => a('RB9', false)), ...known];
  const other = [...known, ...Array.from({ length: 5 }, () => a('RB9', false, { mode: 'find' }))];
  for (const h of [old, other]) { const c = draw(h, {}); assert.ok(c.RB9 < 1.5 * c.RB1, `${c.RB9} vs ${c.RB1}`); }
});

test('a segment not asked yet comes up more often than a known one', () => {
  const c = draw(known.filter(x => x.seg !== 'LB5'), {});
  assert.ok(c['LB5'] >= 2 * c.RB1);
});

test('makeAnswer records what the server expects', () => {
  const x = makeAnswer({ mode: 'find', seg: 'LB1+2', given: 'LB3', scope: 'left' });
  assert.deepEqual(Object.keys(x).sort(), ['correct', 'given', 'id', 'mode', 'scope', 'seg', 't']);
  assert.equal(x.correct, false);
  assert.equal(makeAnswer({ mode: 'find', seg: 'LB3', given: 'LB3', scope: 'left' }).correct, true);
  assert.notEqual(x.id, makeAnswer({ mode: 'find', seg: 'LB1+2', given: 'LB3', scope: 'left' }).id);
});

const run = (right, wrong, o) => [...Array.from({ length: wrong }, () => a('RB2', false, o)), ...Array.from({ length: right }, () => a('RB2', true, o))];

test('the 90% target needs 40 questions', () => {
  assert.equal(stats(run(39, 0)).ready, false);
  assert.equal(stats(run(36, 4)).ready, true);
  assert.equal(stats(run(35, 5)).ready, false);
});

test('the target looks at the last 40 questions only', () => {
  const s = stats([...run(0, 30), ...run(40, 0)]);
  assert.deepEqual(s.last40, { n: 40, correct: 40, pct: 100 });
});

test('practice on one lung does not count towards the target', () => {
  assert.deepEqual(stats(run(40, 0, { scope: 'left' })).last40, { n: 0, correct: 0, pct: null });
});

test('results per segment are kept apart for the two quiz types', () => {
  const s = stats([a('RB4', true), a('RB4', false), a('RB4', true, { mode: 'find' })]);
  assert.deepEqual(s.perSegment.RB4, { name: { n: 2, correct: 1, weak: true }, find: { n: 1, correct: 1, weak: false } });
  assert.deepEqual(s.perSegment.RB5, { name: { n: 0, correct: 0, weak: false }, find: { n: 0, correct: 0, weak: false } });
});

const weak = h => stats(h).perSegment.RB2.name.weak;

test('a segment you have since learned is no longer marked for practice', () => {
  assert.equal(weak([...run(0, 10), ...run(10, 0)]), false);
});

test('a segment you have started to get wrong is marked, whatever came before', () => {
  assert.equal(weak([...run(20, 0), ...run(0, 5)]), true);
  assert.equal(weak([...run(20, 0), ...run(0, 1)]), true);
});

test('2 wrong among the last 5 is marked, 1 older mistake is not', () => {
  const seq = s => [...s].map(c => a('RB2', c === 'r'));
  assert.equal(weak(seq('rwrwr')), true);
  assert.equal(weak(seq('rrwrr')), false);
});
