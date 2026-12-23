import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { gzipSync } from 'node:zlib';
import { along, greys, loadCut, paint } from '../public/js/cutdata.js';
import { BRONCHI, SEGMENTS } from '../public/js/segments.js';

const TONES = [[-1000, 0], [-190, 135], [410, 255]];

test('a level between two known points lies between them, beyond the ends it moves one to one', () => {
  const p = [[-100, -90], [0, 0], [50, 60]];
  assert.deepEqual([-100, -50, 0, 25, 50, 60, -110].map(x => along(p, x)), [-90, -45, 0, 30, 60, 70, -100]);
});

test('grey values: air is black and contrast white in soft tissue; lung tissue is dark grey in the lung window', () => {
  const lung = greys(TONES, { level: -600, width: 1500 }), soft = greys(TONES, { level: 40, width: 400 });
  assert.ok(soft[0] === 0 && soft[255] === 255 && soft[135] === 0);
  assert.ok(lung[0] > 40 && lung[0] < 70 && lung[25] > lung[0] && lung[255] === 255);
  for (let v = 1; v < 256; v++) assert.ok(lung[v] >= lung[v - 1] && soft[v] >= soft[v - 1]);
});

const slice = { w: 5, h: 3, tone: new Uint8Array(15).fill(20), part: new Uint8Array([0, 0, 0, 0, 0, 0, 0, 7, 0, 0, 0, 0, 0, 0, 0]), seg: new Uint8Array([1, 1, 1, 2, 2, 1, 1, 1, 2, 2, 1, 1, 1, 2, 2]) };
const none = () => null, at = (px, i) => [...px.slice(4 * i, 4 * i + 3)];

test('without colours the slice is plain grey', () => {
  const px = paint(slice, TONES, { window: 'lung', segment: none, colour: none, ring: none });
  for (let i = 0; i < 15; i++) assert.ok(at(px, i).every(v => v === px[0]) && px[4 * i + 3] === 255);
});

test('segments are tinted, with a stronger line where two of them meet', () => {
  const px = paint(slice, TONES, { window: 'lung', segment: n => (n === 1 ? { colour: [255, 0, 0], strength: 0.3 } : null), colour: none, ring: none });
  assert.ok(at(px, 0)[0] > at(px, 0)[1], 'segment 1 is red');
  assert.ok(at(px, 2)[0] > at(px, 0)[0], 'its border is stronger');
  assert.equal(at(px, 4)[0], at(px, 4)[1], 'segment 2 stays grey');
});

test('the wall around an airway is drawn, its black centre stays free', () => {
  const plain = paint(slice, TONES, { window: 'lung', segment: none, colour: none, ring: none });
  const px = paint(slice, TONES, { window: 'lung', segment: none, colour: none, ring: c => (c === 7 ? { colour: [255, 255, 0], strength: 1 } : null) });
  assert.deepEqual(at(px, 7), at(plain, 7));
  for (const i of [2, 6, 8, 12]) assert.deepEqual(at(px, i), [255, 255, 0]);
  assert.deepEqual(at(px, 0), at(plain, 0));
});

test('slices are unpacked one by one; a damaged file is noticed', async () => {
  const labels = [0, 1].map(n => gzipSync(Uint8Array.from([n, n, n + 5, n + 5]))), meta = { size: [2, 1, 2], spacing: [1, 1, 2], lowest: -2, tones: TONES, anchors: [[-2, -4], [0, 0]], ct: [0, 3, 5], labels: [0, labels[0].length, labels[0].length + labels[1].length] };
  const files = { 'meta.json': JSON.stringify(meta), 'ct.bin': Uint8Array.from([1, 2, 3, 4, 5]), 'labels.bin': Buffer.concat(labels) };
  const fetch = async u => new Response(files[u.split('/').pop()]), picture = async bytes => bytes.slice(0, 2);
  const cut = await loadCut('x', { fetch, picture }), s = await cut.slice(1);
  assert.deepEqual([[...s.tone], [...s.part], [...s.seg]], [[4, 5], [1, 1], [6, 6]]);
  assert.deepEqual([cut.level(1), cut.toModel(0), cut.fromModel(-4), cut.fromModel(99)], [0, -4, 0, 1]);
  files['ct.bin'] = Uint8Array.from([1, 2, 3]);
  await assert.rejects(loadCut('x', { fetch, picture }), /damaged/);
});

test('the real files: every name exists in the app, every segment and large bronchus has a slice', () => {
  const meta = JSON.parse(readFileSync(new URL('../public/cut/meta.json', import.meta.url)));
  const known = new Set([...SEGMENTS, ...BRONCHI].map(b => b.id));
  for (const p of meta.parts) assert.ok(p.id ? known.has(p.id) : p.name, p.node);
  for (const s of SEGMENTS) assert.ok(meta.best[s.id] >= 0 && meta.best[s.id] < meta.size[2], s.id);
  for (const b of BRONCHI) if (b.id !== 'LB9_10') assert.ok(b.id in meta.best, b.id); // this patient's scan has no separate stem there
  assert.ok(meta.ct.length === meta.size[2] + 1 && meta.labels.length === meta.size[2] + 1 && meta.spots.length === meta.size[2]);
  assert.equal(readFileSync(new URL('../public/cut/ct.bin', import.meta.url)).length, meta.ct.at(-1));
});
