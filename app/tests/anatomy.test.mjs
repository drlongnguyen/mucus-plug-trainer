import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { SEGMENTS, BRONCHI, bronchus, byId } from '../public/js/segments.js';
import { LISTS, SHARED, card, groupOf, inShape, nameOf, related, segmentsOf, shortName, sideOf } from '../public/js/anatomy.js';

/** Names of the parts in a 3D file. */
const nodes = file => { const b = readFileSync(new URL(`../public/data/${file}.glb`, import.meta.url)); return JSON.parse(b.subarray(20, 20 + b.readUInt32LE(12))).nodes.filter(n => n.mesh !== undefined).map(n => n.name); };
const ALL = Object.values(LISTS).flat();
const links = c => c.rows.flatMap(([, x]) => x.to ?? []);

test('every part of the 3D files has a card, and every card of a vessel or organ has its part', () => {
  assert.deepEqual([...LISTS.artery, ...LISTS.vein].sort(), nodes('vessels').sort());
  assert.deepEqual([...LISTS.heart, ...LISTS.great].sort(), nodes('heart').sort());
  assert.equal(nodes('lungs').length, LISTS.segment.length);
  assert.equal(new Set(ALL).size, ALL.length);
});

test('every card has a name, sources and enough to read, and leads only to parts that exist', () => {
  for (const id of ALL) {
    const c = card(id);
    assert.ok(nameOf(id).length > 3 && c.name && c.rows.length >= 4, id);
    assert.ok(c.sources.length && c.sources.every(s => s?.url.startsWith('https://') && s.text), id);
    for (const [title, x] of c.rows) assert.ok(title && x && (typeof x !== 'string' || x.length > 8), `${id}: ${title}`);
    for (const to of links(c)) assert.ok(groupOf(to) && to !== id, `${id} -> ${to}`);
  }
});

test('the card of a lung segment is about the lung, not about the bronchus', () => {
  for (const s of SEGMENTS) {
    const c = card(inShape(s.id, 'lungs')), titles = c.rows.map(r => r[0]);
    for (const x of ['Where it lies', 'On horizontal CT slices', 'Size', 'Its bronchus', 'Its artery', 'Its veins']) assert.ok(titles.includes(x), `${s.id}: ${x}`);
    assert.ok(!JSON.stringify(c).includes(s.variants), s.id);
  }
  assert.match(JSON.stringify(card('RS7')), /Not in this model/); // no artery and no vein in the source
});

test('neighbours in the lung are those of the bronchus cards, split by the fissures', () => {
  const row = (c, title) => c.rows.find(r => r[0] === title)?.[1];
  assert.deepEqual(row(card('RS6'), 'Across a fissure').to, ['RS2']);
  assert.deepEqual(row(card('RS6'), 'Next to it in the same lobe').to, ['RS7', 'RS8', 'RS9', 'RS10']);
  assert.deepEqual(row(card('RS2'), 'Across a fissure'), { to: ['RS6', 'RS4'], varies: ['RS4'] });
});

test('what lies beside a segment has it on its own card too', () => {
  for (const id of LISTS.segment) for (const o of card(id).rows.find(r => r[0] === 'Lies beside')?.[1].to ?? []) {
    if (groupOf(o) === 'artery') continue;
    assert.ok(links(card(o)).includes(id), `${o} should name ${id}`);
  }
  for (const o of [...LISTS.heart, ...LISTS.great]) for (const s of card(o).rows.find(r => r[0] === 'Lung segments beside it')?.[1].to ?? []) assert.equal(groupOf(s), 'segment');
});

test('switching between bronchi and lungs keeps the place', () => {
  assert.equal(inShape('LB1+2', 'lungs'), 'LS1+2');
  assert.equal(inShape('LS7+8', 'bronchi'), 'LB7+8');
  assert.equal(inShape('right_basal', 'lungs'), 'lobe_RLL');
  assert.equal(inShape('intermedius', 'lungs'), 'lung_right');
  assert.equal(inShape('trachea', 'lungs'), null);
  assert.equal(inShape('lobe_RML', 'bronchi'), 'middle_lobe');
  assert.equal(inShape('lung_left', 'bronchi'), 'left_main');
  for (const id of ['artery_RB3', 'vein_LB3__LB4', 'great_svc']) for (const s of ['lungs', 'bronchi']) assert.equal(inShape(id, s), id);
  assert.equal(inShape(null, 'lungs'), null);
  for (const b of [...BRONCHI, ...SEGMENTS]) { const l = inShape(b.id, 'lungs'); if (l) assert.equal(sideOf(l), sideOf(b.id), b.id); }
});

test('a chosen part lights what belongs to it and the way back', () => {
  const has = (id, ...want) => want.forEach(x => assert.ok(related(id).has(x), `${id}: ${x}`)), not = (id, ...no) => no.forEach(x => assert.ok(!related(id).has(x), `${id}: not ${x}`));
  has('RB3', 'right_upper', 'trachea', 'artery_RB3', 'vein_RB3', 'vein_RB2__RB3'); not('RB3', 'RB2', 'artery_RB2', 'left_main');
  has('RS3', 'RB3', 'artery_RB3'); has('lobe_RML', 'RS4', 'RS5', 'RB4', 'vein_RB4__RB5'); not('lobe_RML', 'RS3');
  has('artery_RB10', 'artery_right', 'artery_trunk', 'RB10', 'RS10'); not('artery_RB10', 'vein_RB10', 'artery_left');
  has('artery_left', 'artery_LB6', 'artery_trunk'); not('artery_left', 'artery_RB6', 'artery_right');
  has('vein_LB9', 'vein_left_inferior', 'heart_left_atrium'); has('vein_right_superior', 'vein_RB5'); not('vein_right_superior', 'vein_RB6');
  has('heart_left_atrium', 'vein_left_superior'); has('great_svc', 'heart_right_atrium');
  for (const id of ALL) for (const x of related(id)) assert.ok(groupOf(x), `${id}: ${x}`);
});

test('short names fit on small buttons', () => {
  assert.deepEqual(['artery_LB1_2', 'vein_RB10', 'vein_RB4__RB5'].map(shortName), ['LA1+2', 'RV10', 'RS4 | RS5']);
  assert.equal(SHARED.length, LISTS.vein.filter(x => x.includes('__')).length);
  assert.deepEqual(segmentsOf('lobe_LUL'), SEGMENTS.filter(s => s.lobe === 'LUL').map(s => s.id));
  assert.ok(bronchus('trachea') && byId('RB1'));
});
