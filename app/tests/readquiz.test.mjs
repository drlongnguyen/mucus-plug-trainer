import test from 'node:test';
import assert from 'node:assert/strict';
import { CASES, EXAMPLE, judgeReading, plugScore, readingAnswer, readingStats, usableReading } from '../public/js/readquiz.js';

const scan = { spacing: [0.5, 0.5, 1], key: [{ voxels: [[10, 10, 10], [11, 10, 10]] }, { voxels: [[60, 10, 10]] }, { voxels: [[60, 10, 16]] }] };

test('a mark within 4 mm finds a plug, one further away does not', () => {
  assert.deepEqual(judgeReading(scan, [{ at: [18, 10, 10] }]).found, [0, -1, -1]); // 3.5 mm from its nearest point
  assert.deepEqual(judgeReading(scan, [{ at: [20, 10, 10] }]), { found: [-1, -1, -1], missed: 3, extra: [0] });
  assert.deepEqual(judgeReading(scan, [{ at: [10, 10, 14] }]).missed, 2); // spacing counts: 4 slices of 1 mm
  assert.deepEqual(judgeReading(scan, [{ at: [10, 10, 15] }]).missed, 3);
});

test('one mark may stand for a plug that the key has in two pieces; other marks are extra', () => {
  const r = judgeReading(scan, [{ at: [60, 10, 13] }, { at: [90, 90, 90] }]);
  assert.deepEqual(r, { found: [-1, 0, 0], missed: 1, extra: [1] });
});

test('a scan without plugs: no marks is right, any mark is extra', () => {
  assert.deepEqual(judgeReading({ spacing: [1, 1, 1], key: [] }, []), { found: [], missed: 0, extra: [] });
  assert.deepEqual(judgeReading({ spacing: [1, 1, 1], key: [] }, [{ at: [1, 1, 1] }]).extra, [0]);
});

test('the score counts segments, not plugs', () => {
  assert.deepEqual(plugScore([]), { segments: 0, group: '0', unnamed: 0 });
  assert.deepEqual(plugScore([{ seg: 'RB1' }, { seg: 'RB1' }, { seg: 'LB6' }, { seg: null }]), { segments: 2, group: '1 to 2', unnamed: 1 });
  assert.equal(plugScore(['RB1', 'RB2', 'RB3'].map(seg => ({ seg }))).group, '3 or more');
});

test('only the first reading of a case counts, the example never', () => {
  const read = (id, marks) => readingAnswer({ scan: id, marks, result: judgeReading(scan, marks), seconds: 61.4 });
  const a = read(CASES[0], [{ at: [10.4, 10, 10], seg: 'RB1' }]), history = [read(EXAMPLE, []), a, read(CASES[0], []), read(CASES[4], [{ at: [90, 90, 90] }]), { mode: 'find', seg: 'RB1' }];
  assert.ok(history.slice(0, 4).every(usableReading));
  assert.deepEqual([a.found, a.of, a.extra, a.seconds, a.marks], [1, 3, 0, 61, [{ at: [10, 10, 10], seg: 'RB1' }]]);
  const s = readingStats(history);
  assert.deepEqual([s.read, s.found, s.of, s.extra], [2, 1, 6, 1]);
  assert.ok(!usableReading({ ...a, found: 9 }) && !usableReading({ mode: 'read' }));
});

test('there are 13 cases and an example', () => {
  assert.deepEqual([CASES.length, CASES[0], CASES.at(-1), EXAMPLE], [13, 'read-01', 'read-13', 'read-example']);
});
