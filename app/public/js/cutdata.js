// The slices of the horizontal cut (built by tools/build_cut.py): loading, and painting one of them. No page code here.
import { WINDOWS, along, greys, readFile, unpackPicture } from './volume.js';

const KEEP = 60; // slices kept unpacked

export { along, greys };

export async function loadCut(url, { fetch = (...a) => globalThis.fetch(...a), onProgress = () => {}, picture = unpackPicture } = {}) {
  const get = async name => { const r = await fetch(`${url}/${name}`); if (!r.ok) throw new Error(`${name} is missing`); return r; };
  const meta = await (await get('meta.json')).json(), total = meta.ct.at(-1);
  async function read(name, size, report) {
    const out = await readFile(await get(name), size, report);
    if (!out) throw new Error(`${name} is damaged`);
    return out;
  }
  const [ct, labels] = await Promise.all([read('ct.bin', total, onProgress), read('labels.bin', meta.labels.at(-1))]);
  const [w, h, count] = meta.size, kept = new Map();

  async function unpack(k) {
    const [tone, both] = await Promise.all([picture(ct.subarray(meta.ct[k], meta.ct[k + 1]), w, h),
      new Response(new Blob([labels.subarray(meta.labels[k], meta.labels[k + 1])]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer()]);
    return { k, w, h, tone, part: new Uint8Array(both, 0, w * h), seg: new Uint8Array(both, w * h, w * h) };
  }
  return { meta, count, midline: meta.midline, // x of the middle of the chest
    /** Slice k (0 = lowest): grey tone, part and lung segment of every point. */
    slice(k) {
      if (!kept.has(k)) {
        kept.set(k, unpack(k).catch(e => { kept.delete(k); throw e; }));
        if (kept.size > KEEP) kept.delete(kept.keys().next().value);
      }
      return kept.get(k);
    },
    /** mm above the carina of this patient, and the same place on the 3D model */
    level: k => meta.lowest + k * meta.spacing[2],
    toModel: k => along(meta.anchors, meta.lowest + k * meta.spacing[2]),
    fromModel: y => Math.min(count - 1, Math.max(0, Math.round((along(meta.anchors.map(([a, b]) => [b, a]), y) - meta.lowest) / meta.spacing[2]))),
  };
}

const WIDE = (i, w) => [-2, -1, 1, 2].flatMap(d => [i + d, i + d * w]).concat([i - w - 1, i - w + 1, i + w - 1, i + w + 1]);
const mix = (px, o, [r, g, b], a) => { px[o] += (r - px[o]) * a; px[o + 1] += (g - px[o + 1]) * a; px[o + 2] += (b - px[o + 2]) * a; };

/** One slice as a picture. segment(number) and part(code) give {colour: [r, g, b], strength 0 to 1} or null; ring(code) the same for the wall around an airway; wide: two points thick.
 * focus(code, number, x): the same for the chosen vessel or part of the heart; it comes before the others. */
export function paint({ w, h, tone, part, seg }, tones, { window, segment, colour, ring, focus = null }) {
  const table = greys(tones, WINDOWS[window]), px = new Uint8ClampedArray(w * h * 4);
  const cache = f => { const known = []; return n => (n in known ? known[n] : (known[n] = n ? f(n) : null)); };
  const [ofSegment, ofPart, ofRing] = [segment, colour, ring].map(cache);
  for (let i = 0, o = 0; i < tone.length; i++, o += 4) {
    px[o] = px[o + 1] = px[o + 2] = table[tone[i]];
    px[o + 3] = 255;
    const s = seg[i], c = (focus && part[i] && focus(part[i], s, i % w)) || ofPart(part[i]), t = s && ofSegment(s);
    if (c) mix(px, o, c.colour, c.strength);
    else if (t) {
      const other = n => n !== undefined && n !== s && n; // a thin line where two segments meet
      mix(px, o, t.colour, (i % w < w - 1 && other(seg[i + 1])) || other(seg[i + w]) || (i % w && other(seg[i - 1])) || other(seg[i - w]) ? 0.7 : t.strength);
    }
  }
  for (let i = 0; i < part.length; i++) {
    const r = ofRing(part[i]);
    if (!r) continue;
    for (const n of r.wide ? WIDE(i, w) : [i - 1, i + 1, i - w, i + w]) if (n >= 0 && n < part.length && !ofRing(part[n])) mix(px, 4 * n, r.colour, r.strength);
  }
  return px;
}
