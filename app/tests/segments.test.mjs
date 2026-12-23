import test from 'node:test';
import assert from 'node:assert/strict';
import { SEGMENTS, LOBES, BRONCHI, STEM_NAMES, beyond, branches, bronchus, byId, nodeId, segmentId, siblings, wayBack } from '../public/js/segments.js';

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
    assert.ok(bronchus(s.from) && s.variants.length > 20, s.id);
    assert.equal(bronchus(s.from).lobe, s.lobe, s.id);
  }
});

test('neighbours exist, are in the same lung, and point back at each other', () => {
  for (const s of SEGMENTS) {
    assert.ok(s.neighbours.length >= 1, s.id);
    for (const n of s.neighbours) {
      assert.equal(byId(n).side, s.side, `${s.id}-${n}`);
      assert.ok(byId(n).neighbours.includes(s.id), `${n} should list ${s.id}`);
    }
    for (const n of s.mayTouch) assert.ok(byId(n).mayTouch.includes(s.id) && !s.neighbours.includes(n), `${s.id}-${n}`);
  }
});

test('nodeId gives the name used in the 3D file', () => {
  assert.equal(nodeId('LB7+8'), 'LB7_8');
  assert.equal(nodeId('RB10'), 'RB10');
});

test('borders confirmed by 3D CT reconstruction are listed', () => {
  // doi 10.21037/tlcr.2019.12.21: S1+2 meets S4 on the left; S6 meets S7 on the right
  assert.ok(byId('LB1+2').neighbours.includes('LB4'));
  assert.ok(byId('RB6').neighbours.includes('RB7'));
  assert.deepEqual(byId('RB2').mayTouch, ['RB4']);
});

test('sibling bronchi share a parent and are not the same as neighbours', () => {
  assert.deepEqual(siblings('LB4'), ['LB5']);
  assert.deepEqual(siblings('RB8'), ['RB7', 'RB9', 'RB10']);
  assert.deepEqual(siblings('LB1+2'), ['LB3']);
  assert.deepEqual([siblings('RB6'), siblings('LB6')], [[], []]);
  for (const s of SEGMENTS) for (const x of siblings(s.id)) assert.equal(byId(x).lobe, s.lobe);
});

test('B names the bronchus, S the segment it supplies', () => {
  assert.deepEqual(['RB10', 'LB1+2'].map(segmentId), ['RS10', 'LS1+2']);
});

test('the large bronchi and the segments form one tree that starts at the trachea', () => {
  assert.deepEqual(BRONCHI.filter(b => !b.from).map(b => b.id), ['trachea']);
  const all = beyond('trachea');
  assert.equal(new Set(all).size, all.length);
  assert.deepEqual([...all].sort(), [...BRONCHI.slice(1), ...SEGMENTS].map(b => b.id).sort());
  assert.deepEqual(wayBack('RB8'), ['right_basal', 'right_lower', 'intermedius', 'right_main', 'trachea']);
  assert.deepEqual(wayBack('LB9'), ['LB9_10', 'left_basal', 'left_lower', 'left_main', 'trachea']);
  assert.deepEqual(branches('left_upper'), ['left_upper_division', 'lingula']);
});

test('each lobar bronchus supplies exactly the segments of its lobe', () => {
  const lobar = BRONCHI.filter(b => b.kind === 'lobar');
  assert.deepEqual(lobar.map(b => b.lobe).sort(), LOBES.map(l => l.id).sort());
  for (const b of lobar) assert.deepEqual(beyond(b.id).filter(byId), SEGMENTS.filter(s => s.lobe === b.lobe).map(s => s.id), b.id);
  for (const b of BRONCHI) for (const n of beyond(b.id)) assert.ok(!b.side || (bronchus(n) ?? byId(n)).side === b.side, `${b.id}-${n}`);
});

test('every large bronchus has a card with its course, its look on CT, variants and sources', () => {
  for (const b of BRONCHI) {
    assert.ok(b.course.length > 40 && b.ct.length > 40 && b.variants.length > 30, b.id);
    assert.ok(b.sources.length && b.sources.every(s => s.url.startsWith('https://') && s.text), b.id);
    assert.equal(STEM_NAMES[`trunk_${b.id}`], b.name);
    if (b.kind === 'lobar') assert.ok(b.size && b.blocked, b.id);
  }
});
