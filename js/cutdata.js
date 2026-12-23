// The slices of the horizontal cut (built by tools/build_cut.py): loading, and painting one of them. No page code here.
import { WINDOWS } from './volume.js';

const KEEP = 60; // slices kept unpacked

/** Piecewise straight line through points [[x, y], ...]; beyond the ends one to one. */
export function along(points, x) {
  if (x <= points[0][0]) return points[0][1] + x - points[0][0];
  for (let i = 1; i < points.length; i++) {
    const [[a, b], [c, d]] = [points[i - 1], points[i]];
    if (x <= c) return b + (x - a) / (c - a) * (d - b);
  }
  return points.at(-1)[1] + x - points.at(-1)[0];
}

export async function loadCut(url, { fetch = (...a) => globalThis.fetch(...a), onProgress = () => {}, picture = unpackPicture } = {}) {
  const get = async name => { const r = await fetch(`${url}/${name}`); if (!r.ok) throw new Error(`${name} is missing`); return r; };
  const meta = await (await get('meta.json')).json(), total = meta.ct.at(-1);
  async function read(name, size, report) {
    const out = new Uint8Array(size), reader = (await get(name)).body.getReader();
    let n = 0;
    for (let part; !(part = await reader.read()).done; n += part.value.length) {
      if (n + part.value.length > size) throw new Error(`${name} is damaged`);
      out.set(part.value, n);
      if (report) onProgress((n + part.value.length) / size);
    }
    if (n !== size) throw new Error(`${name} is damaged`);
    return out;
  }
  const [ct, labels] = await Promise.all([read('ct.bin', total, true), read('labels.bin', meta.labels.at(-1))]);
  const [w, h, count] = meta.size, kept = new Map();

  async function unpack(k) {
    const [tone, both] = await Promise.all([picture(ct.subarray(meta.ct[k], meta.ct[k + 1]), w, h),
      new Response(new Blob([labels.subarray(meta.labels[k], meta.labels[k + 1])]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer()]);
    return { k, w, h, tone, part: new Uint8Array(both, 0, w * h), seg: new Uint8Array(both, w * h, w * h) };
  }
  return { meta, count,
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

async function unpackPicture(bytes, w, h) {
  const image = await createImageBitmap(new Blob([bytes], { type: 'image/webp' })), c = new OffscreenCanvas(w, h).getContext('2d', { willReadFrequently: true });
  c.drawImage(image, 0, 0);
  const px = c.getImageData(0, 0, w, h).data, tone = new Uint8Array(w * h);
  for (let i = 0; i < tone.length; i++) tone[i] = px[4 * i];
  return tone;
}

/** Grey (0 to 255) for each stored tone. */
export function greys(tones, { level, width }) {
  const back = tones.map(([hu, tone]) => [tone, hu]);
  return Uint8ClampedArray.from({ length: 256 }, (_, v) => Math.round((along(back, v) - level + width / 2) / width * 255));
}

const WIDE = (i, w) => [-2, -1, 1, 2].flatMap(d => [i + d, i + d * w]).concat([i - w - 1, i - w + 1, i + w - 1, i + w + 1]);
const mix = (px, o, [r, g, b], a) => { px[o] += (r - px[o]) * a; px[o + 1] += (g - px[o + 1]) * a; px[o + 2] += (b - px[o + 2]) * a; };

/** One slice as a picture. segment(number) and part(code) give {colour: [r, g, b], strength 0 to 1} or null; ring(code) the same for the wall around an airway; wide: two points thick. */
export function paint({ w, h, tone, part, seg }, tones, { window, segment, colour, ring }) {
  const table = greys(tones, WINDOWS[window]), px = new Uint8ClampedArray(w * h * 4);
  const cache = f => { const known = []; return n => (n in known ? known[n] : (known[n] = n ? f(n) : null)); };
  const [ofSegment, ofPart, ofRing] = [segment, colour, ring].map(cache);
  for (let i = 0, o = 0; i < tone.length; i++, o += 4) {
    px[o] = px[o + 1] = px[o + 2] = table[tone[i]];
    px[o + 3] = 255;
    const s = seg[i], c = ofPart(part[i]), t = s && ofSegment(s);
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
