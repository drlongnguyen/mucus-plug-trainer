import test from 'node:test';
import assert from 'node:assert/strict';
import { SEGMENTS, LOBES, byId, nodeId } from '../public/js/segments.js';

test('there are 18 segments, 10 right and 8 left, in reading order', () => {
  assert.deepEqual(SEGMENTS.map(s => s.id), ['RB1', 'RB2', 'RB3', 'RB4', 'RB5', 'RB6', 'RB7', 'RB8', 'RB9', 'RB10',
    'LB1+2', 'LB3', 'LB4', 'LB5', 'LB6', 'LB7+8', 'LB9', 'LB10']);
  assert.equal(SEGMENTS.filter(s => s.side === 'right').length, 10);
});

test('names follow the design document', () => {
  assert.deepEqual(SEGMENTS.map(s => s.name), ['apical', 'posterior', 'anterior', 'lateral', 'medial', 'superior',
    'medial basal', 'anterior basal', 'lateral basal', 'posterior basal', 'apicoposterior', 'anterior',
    'superior lingular', 'inferior lingular', 'superior', 'anteromedial basal', 'lateral basal', 'posterior basal']);
});

test('every segment has a lobe, a parent bronchus and a variant note', () => {
  for (const s of SEGMENTS) {
    assert.ok(LOBES.some(l => l.id === s.lobe), s.id);
    assert.ok(s.parent.length > 5 && s.variants.length > 20, s.id);
  }
});

test('neighbours exist, are in the same lung, and point back at each other', () => {
  for (const s of SEGMENTS) {
    assert.ok(s.neighbours.length >= 1, s.id);
    for (const n of s.neighbours) {
      assert.equal(byId(n).side, s.side, `${s.id}-${n}`);
      assert.ok(byId(n).neighbours.includes(s.id), `${n} should list ${s.id}`);
    }
  }
});

test('nodeId gives the name used in the 3D file', () => {
  assert.equal(nodeId('LB7+8'), 'LB7_8');
  assert.equal(nodeId('RB10'), 'RB10');
});
