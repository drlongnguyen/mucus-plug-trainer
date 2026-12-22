// Horizontal cuts through closed surfaces.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join, cut, area, divide } from '../public/js/section.js';
import { SYSTEMS } from '../public/js/segments.js';

const box = (x0, x1, y0, y1, z0, z1, inside = false) => {
  const p = [], i = [], c = [[x0, y0, z0], [x1, y0, z0], [x1, y1, z0], [x0, y1, z0], [x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1]];
  for (const f of [[0, 3, 2, 1], [4, 5, 6, 7], [0, 1, 5, 4], [3, 7, 6, 2], [0, 4, 7, 3], [1, 2, 6, 5]]) { // corners stored once per side, as in our files
    const n = p.length / 3;
    f.forEach(k => p.push(...c[k]));
    i.push(...(inside ? [n, n + 2, n + 1, n, n + 3, n + 2] : [n, n + 1, n + 2, n, n + 2, n + 3]));
  }
  return { p, i };
};
const together = (...parts) => {
  const p = [], i = [];
  for (const q of parts) { const n = p.length / 3; p.push(...q.p); i.push(...q.i.map(k => k + n)); }
  return join([{ positions: new Float32Array(p), index: new Uint32Array(i) }]);
};
/** How often does the outline run around the point? */
const turns = (line, x, z) => {
  let sum = 0;
  for (let i = 0; i < line.length; i++) { const [a, b] = line[i], [c, d] = line[(i + 1) % line.length]; if ((b > z) !== (d > z) && x < a + (z - b) / (d - b) * (c - a)) sum += d > b ? 1 : -1; }
  return sum;
};
const total = loops => loops.reduce((a, l) => a + area(l), 0);

test('a cube gives one square of the right size', () => {
  const loops = cut(together(box(0, 10, 0, 10, 0, 20)), 4);
  assert.equal(loops.length, 1);
  assert.ok(Math.abs(total(loops) - 200) < 1e-6);
});
test('above and below there is nothing', () => {
  const s = together(box(0, 10, 0, 10, 0, 20));
  assert.deepEqual(cut(s, 11), []);
  assert.deepEqual(cut(s, -1), []);
});
test('a hole counts against the whole', () => {
  const loops = cut(together(box(0, 10, 0, 10, 0, 10), box(3, 7, 0, 10, 3, 7, true)), 5);
  assert.equal(loops.length, 2);
  assert.ok(Math.abs(total(loops) - 84) < 1e-6);
});
test('overlapping bodies run the same way round, so they fill as one', () => {
  const loops = cut(together(box(0, 10, 0, 10, 0, 10), box(5, 15, 0, 10, 0, 10)), 5);
  assert.equal(loops.length, 2);
  assert.ok(loops.every(l => area(l) > 99.9));
});
test('a level exactly through corners still gives closed outlines', () => {
  const loops = cut(together(box(0, 10, 0, 5, 0, 10), box(0, 10, 5, 10, 0, 10)), 5);
  assert.ok(Math.abs(total(loops) - 100) < 1e-3);
});

function* meshes(file) {
  const d = readFileSync(new URL(`../public/data/${file}`, import.meta.url)), n = d.readUInt32LE(12), j = JSON.parse(d.subarray(20, 20 + n)), bin = d.subarray(28 + n);
  const read = a => {
    const { bufferView, byteOffset = 0, count, componentType, type } = j.accessors[a], v = j.bufferViews[bufferView], T = { 5126: Float32Array, 5125: Uint32Array, 5123: Uint16Array }[componentType];
    const start = (v.byteOffset ?? 0) + byteOffset, size = count * { SCALAR: 1, VEC3: 3 }[type];
    return new T(bin.buffer.slice(bin.byteOffset + start, bin.byteOffset + start + size * T.BYTES_PER_ELEMENT));
  };
  for (const node of j.nodes) if (node.mesh !== undefined) for (const q of j.meshes[node.mesh].primitives) yield { name: node.name, positions: read(q.attributes.POSITION), index: read(q.indices) };
}
test('the cuts of every segment add up to its volume', () => {
  let n = 0;
  for (const { name, positions, index } of meshes('lungs.glb')) {
    const s = join([{ positions, index }]), step = 1.7;
    let volume = 0, sum = 0;
    for (let i = 0; i < index.length; i += 3) {
      const [a, b, c] = [0, 1, 2].map(k => positions.subarray(index[i + k] * 3, index[i + k] * 3 + 3));
      volume += (a[0] * (b[1] * c[2] - b[2] * c[1]) - a[1] * (b[0] * c[2] - b[2] * c[0]) + a[2] * (b[0] * c[1] - b[1] * c[0])) / 6;
    }
    for (let y = s.low + step / 2; y < s.high; y += step) sum += total(cut(s, y)) * step;
    assert.ok(Math.abs(sum / volume - 1) < 0.02, `${name}: ${sum} and ${volume}`);
    n++;
  }
  assert.equal(n, 18);
});

test('two open parts of one tube: the outline closes, and each part gets its share', () => {
  const { p, i } = box(0, 10, 0, 10, 0, 10), half = [[], []]; // sides with x = 0 belong to one part, all others to the second
  for (let k = 0; k < i.length; k += 3) half[i.slice(k, k + 3).every(n => p[3 * n] === 0) ? 0 : 1].push(...i.slice(k, k + 3));
  const loops = cut(join(half.map(index => ({ positions: new Float32Array(p), index: new Uint32Array(index) }))), 4);
  assert.equal(loops.length, 1);
  assert.ok(Math.abs(area(loops[0]) - 100) < 1e-6);
  const shares = divide(loops[0]);
  assert.deepEqual(shares.map(s => s.part), [1, 0]); // the larger share first, with the whole outline
  assert.equal(shares[0].line.length, loops[0].length);
});
test('each circulation is closed: no open line and no hole at any level', () => {
  const all = Object.fromEntries([...meshes('heart.glb'), ...meshes('vessels.glb')].map(m => [m.name, m])), used = new Set(), gaps = [];
  let lids = 0;
  for (const [name, member] of Object.entries(SYSTEMS)) {
    const parts = Object.values(all).filter(m => member.test(m.name));
    parts.forEach(m => { assert.ok(!used.has(m.name), m.name); used.add(m.name); });
    const s = join(parts);
    assert.ok(s.lids.length >= parts.length, `${name}: ${s.lids.length} lids`);
    lids += s.lids.length;
    for (const [x, y, z] of s.lids) { // no gap between two parts
      const inside = cut(s, y + 0.01).reduce((n, l) => n + turns(l, x, z), 0);
      if (!inside) gaps.push(`${name} at ${[x, y, z].map(Math.round)}`);
    }
    for (let y = Math.ceil(s.low) + 0.3; y < s.high; y += 2) for (const l of cut(s, y)) {
      assert.ok(l.closed, `${name}: open line at ${y}`);
      assert.ok(area(l) > -12, `${name}: hole of ${area(l)} mm2 at ${y}`); // the middle lobe vein lies around a small bulge of the right atrium
    }
  }
  assert.equal(used.size, Object.keys(all).length);
  assert.ok(gaps.length <= 0.03 * lids, gaps.join('; ')); // at a fork the rim is bent like a saddle: its middle may lie just outside
});
