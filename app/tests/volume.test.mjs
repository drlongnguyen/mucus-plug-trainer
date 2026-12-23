import test from 'node:test';
import assert from 'node:assert/strict';
import { gzipSync } from 'node:zlib';
import { loadScan, PLANES, toScreen, toVoxel, WINDOWS } from '../public/js/volume.js';

// 4 x 3 x 2 voxels; each voxel holds its own number so directions can be checked
const size = [4, 3, 2], bytes = Uint8Array.from({ length: 24 }, (_, i) => i * 10);
const air = new Uint8Array(24); air[5] = 1; air[23] = 103;
const seg = new Uint8Array(24); seg.set([1, 1, 2, 2], 4);
const meta = { size, spacing: [1, 1, 2], trunks: [{ id: 'middle', code: 103, label: 'Middle lobe bronchus' }], segments: [{ id: 'RB1' }], tones: [[-1050, 0], [1500, 255]], ct: [0, 12, 24] }; // 10 HU a step
const files = { 'x/meta.json': JSON.stringify(meta), 'x/ct.bin': bytes, 'x/airways.gz': gzipSync(air), 'x/segments.gz': gzipSync(seg) };
const fetcher = f => async u => (f[u] ? new Response(f[u]) : new Response('', { status: 404 }));
const picture = async b => b; // a stored slice is a WebP picture; here it is the tones themselves
const scan = await loadScan('x', { fetch: fetcher(files), picture });

test('reads voxels and converts them to Hounsfield units', () => {
  assert.equal(scan.hu(1, 0, 0), 10 * 10 - 1050);
  assert.equal(scan.hu(3, 2, 1), 230 * 10 - 1050);
  assert.deepEqual([scan.airway(1, 1, 0), scan.airway(3, 2, 1), scan.airway(0, 0, 0), scan.airway(-1, 0, 0), scan.airway(9, 0, 0)], [1, 103, 0, 0, 0]);
});

test('axial slices show the patient\'s right on the left and the back at the bottom', () => {
  const s = scan.slice('axial', 0);
  assert.deepEqual([s.w, s.h], [4, 3]);
  assert.deepEqual([s.at(0, 0), s.at(3, 0), s.at(0, 2)], [[0, 0, 0], [3, 0, 0], [0, 2, 0]]);
});

test('coronal and sagittal slices show the head at the top, sagittal has the front on the left', () => {
  assert.deepEqual([scan.slice('coronal', 1).at(0, 0), scan.slice('coronal', 1).at(3, 1)], [[0, 1, 1], [3, 1, 0]]);
  assert.deepEqual([scan.slice('sagittal', 2).at(0, 0), scan.slice('sagittal', 2).at(2, 1)], [[2, 0, 1], [2, 2, 0]]);
});

test('the airway outline is drawn on the wall and leaves the inside visible', () => {
  const px = scan.slice('axial', 0).overlay(c => (c === 1 ? [9, 8, 7, 255] : null)), on = (x, y) => px[4 * (x + 4 * y) + 3] > 0;
  assert.equal(on(1, 1), false); // the airway itself
  assert.deepEqual([on(0, 1), on(2, 1), on(1, 0), on(1, 2)], [true, true, true, true]);
  assert.equal(on(3, 1), false);
});

test('knows the lung segment of every point', () => {
  assert.deepEqual([scan.segment(0, 1, 0), scan.segment(3, 1, 0), scan.segment(0, 0, 0), scan.segment(0, -1, 0)], [1, 2, 0, 0]);
});

test('segments are filled with their colour, stronger along the border', () => {
  const px = scan.slice('axial', 0).fill(c => ({ 1: [10, 20, 30], 2: [40, 50, 60] })[c]), at = (x, y) => [...px.slice(4 * (x + 4 * y), 4 * (x + 4 * y) + 4)];
  assert.deepEqual(at(0, 1).slice(0, 3), [10, 20, 30]);
  assert.equal(at(0, 0)[3], 0);
  assert.ok(at(1, 1)[3] > at(0, 1)[3]); // voxel 1 touches segment 2
});

test('side letters match the voxel directions', () => {
  assert.deepEqual(Object.fromEntries(Object.entries(PLANES).map(([k, p]) => [k, p.sides])),
    { axial: ['R', 'L', 'A', 'P'], coronal: ['R', 'L', 'S', 'I'], sagittal: ['A', 'P', 'S', 'I'] });
});

test('lung window: -1350 HU is black, 150 HU is white', () => {
  assert.deepEqual(WINDOWS.lung, { level: -600, width: 1500 });
  const px = scan.slice('axial', 0).pixels(WINDOWS.lung);
  assert.equal(px.length, 4 * 3 * 4);
  assert.equal(px[0], Math.round((-1050 + 1350) / 1500 * 255));
  assert.equal(px[3], 255);
  assert.equal(scan.slice('axial', 1).pixels(WINDOWS.lung).at(-4), 255);
});

test('a click lands on the voxel drawn there, at any zoom and pan', () => {
  for (const plane of Object.keys(PLANES)) for (const zoom of [1, 2.5, 6]) {
    const view = { w: 300, h: 200, zoom, centre: [1.7, 1.2, 0.4] };
    for (const v of [[0, 0, 0], [3, 2, 1], [2, 1, 0]]) {
      const index = v[PLANES[plane].axis], back = toVoxel(scan, plane, toScreen(scan, plane, v, view), view, index);
      back.forEach((b, i) => assert.ok(Math.abs(b - v[i]) < 1e-6, `${plane} ${zoom} ${v} -> ${back}`));
    }
  }
});

test('millimetres are drawn at the same scale in both directions', () => {
  const view = { w: 300, h: 200, zoom: 1, centre: [0, 0, 0] };
  const [a, b, c] = [[0, 0, 0], [2, 0, 0], [0, 0, 1]].map(v => toScreen(scan, 'coronal', v, view));
  assert.ok(Math.abs((b[0] - a[0]) - (a[1] - c[1])) < 1e-9); // 2 voxels of 1 mm = 1 voxel of 2 mm
});

test('a missing or damaged scan gives a clear message', async () => {
  await assert.rejects(loadScan('y', { fetch: fetcher(files), picture }), /scan is not on this computer/);
  await assert.rejects(loadScan('x', { fetch: fetcher({ ...files, 'x/ct.bin': bytes.slice(0, 20) }), picture }), /damaged/);
  await assert.rejects(loadScan('x', { fetch: fetcher({ ...files, 'x/airways.gz': 'nonsense' }), picture }), /damaged/);
  for (const bad of ['{cut', '{}', 'null']) await assert.rejects(loadScan('x', { fetch: fetcher({ ...files, 'x/meta.json': bad }), picture }), /damaged/, bad);
  await assert.rejects(loadScan('x', { fetch: fetcher({ ...files, 'x/airways.gz': undefined }), picture }), /airways\.gz is missing/);
});

test('without the segment file the scan still opens, only the segment colours are missing', async () => {
  assert.equal(scan.hasSegments, true);
  for (const bad of [undefined, 'nonsense']) {
    const s = await loadScan('x', { fetch: fetcher({ ...files, 'x/segments.gz': bad }), picture });
    assert.deepEqual([s.hasSegments, s.hu(1, 0, 0), s.segment(0, 1, 0)], [false, -950, 0]);
  }
});
