// Reads a prepared CT scan and cuts slices from it. No page code here.
import { t } from './i18n.js';

// Voxels run x to the patient's left, y to the back, z to the head (see tools/build_scan.py).
export const WINDOWS = { lung: { level: -600, width: 1500 }, mediastinum: { level: 40, width: 400 } };

// ends: what lies at the left and right end of the slider; down: the slider runs against the numbers, from top to base
// axis: the direction you scroll; u, v: directions across and down the picture; up: v runs upwards
export const PLANES = {
  axial: { axis: 2, u: 0, v: 1, up: false, sides: ['R', 'L', 'A', 'P'], label: 'Axial', ends: ['Top', 'Base'], down: true },
  coronal: { axis: 1, u: 0, v: 2, up: true, sides: ['R', 'L', 'S', 'I'], label: 'Coronal', ends: ['Front', 'Back'] },
  sagittal: { axis: 0, u: 1, v: 2, up: true, sides: ['A', 'P', 'S', 'I'], label: 'Sagittal', ends: ['Right', 'Left'] },
};

/** Piecewise straight line through points [[x, y], ...]; beyond the ends one to one. */
export function along(points, x) {
  if (x <= points[0][0]) return points[0][1] + x - points[0][0];
  for (let i = 1; i < points.length; i++) {
    const [[a, b], [c, d]] = [points[i - 1], points[i]];
    if (x <= c) return b + (x - a) / (c - a) * (d - b);
  }
  return points.at(-1)[1] + x - points.at(-1)[0];
}

/** Our CT files keep grey tones from 0 to 255; tones = [[HU, tone], ...]. The Hounsfield units of each tone: */
const units = tones => { const back = tones.map(([hu, tone]) => [tone, hu]); return Float32Array.from({ length: 256 }, (_, v) => along(back, v)); };
/** Grey on the screen (0 to 255) for each stored tone. */
export const greys = (tones, { level, width }) => Uint8ClampedArray.from(units(tones), hu => Math.round((hu - level + width / 2) / width * 255));

/** Read a file of known size and tell how far it is. */
export async function readFile(response, size, onProgress = () => {}) {
  const out = new Uint8Array(size), reader = response.body.getReader();
  let n = 0;
  for (let part; !(part = await reader.read()).done; n += part.value.length) {
    if (n + part.value.length > size) return null;
    out.set(part.value, n);
    onProgress((n + part.value.length) / size);
  }
  return n === size ? out : null;
}

/** One stored slice (WebP) as grey tones. */
export async function unpackPicture(bytes, w, h) {
  const image = await createImageBitmap(new Blob([bytes], { type: 'image/webp' })), c = new OffscreenCanvas(w, h).getContext('2d', { willReadFrequently: true });
  c.drawImage(image, 0, 0);
  image.close();
  const px = c.getImageData(0, 0, w, h).data, tone = new Uint8Array(w * h);
  for (let i = 0; i < tone.length; i++) tone[i] = px[4 * i];
  return tone;
}

/** The named scans have airways and segments; a reading case (role "read") has lobes and the published key instead. */
export async function loadScan(url, { fetch = (...a) => globalThis.fetch(...a), onProgress = () => {}, picture = unpackPicture } = {}) {
  const get = async name => {
    const r = await fetch(`${url}/${name}`);
    if (!r.ok) throw new Error(t('This CT scan is not on this computer ({file} is missing)', { file: name }));
    return r;
  };
  const damaged = name => new Error(t('The CT scan file {file} is damaged or incomplete', { file: name }));
  const meta = await (await get('meta.json')).json().catch(() => null), reading = meta?.role === 'read';
  if (meta?.size?.length !== 3 || meta.spacing?.length !== 3 || meta.ct?.length !== meta.size[2] + 1 || !(reading ? Array.isArray(meta.key) : Array.isArray(meta.segments) && Array.isArray(meta.trunks))) throw damaged('meta.json');
  const [nx, ny, nz] = meta.size, total = nx * ny * nz;
  async function unpack(name) {
    const r = await get(name);
    const out = new Uint8Array(total);
    let n = 0;
    try {
      const reader = r.body.pipeThrough(new DecompressionStream('gzip')).getReader();
      for (let part; !(part = await reader.read()).done;) {
        out.set(part.value, n);
        n += part.value.length;
      }
    } catch { n = -1; }
    if (n !== total) throw damaged(name);
    return out;
  }
  const file = await readFile(await get('ct.bin'), meta.ct[nz], f => onProgress(0.7 * f));
  if (!file) throw damaged('ct.bin');
  const vol = new Uint8Array(total), few = 8; // slices unpacked side by side
  for (let k = 0; k < nz; k += few) {
    await Promise.all(Array.from({ length: Math.min(few, nz - k) }, async (_, i) => {
      const slice = await picture(file.subarray(meta.ct[k + i], meta.ct[k + i + 1]), nx, ny).catch(() => null);
      if (slice?.length !== nx * ny) throw damaged('ct.bin');
      vol.set(slice, nx * ny * (k + i));
    }));
    onProgress(0.7 + 0.3 * Math.min(k + few, nz) / nz);
  }
  const none = () => new Uint8Array(total), lobes = reading ? await unpack('lobes.gz') : null, air = reading ? none() : await unpack('airways.gz');
  const segments = reading ? null : await unpack('segments.gz').catch(() => null), seg = segments ?? none(); // only needed for the colours
  const hounsfield = units(meta.tones);
  const inside = (i, j, k) => i >= 0 && j >= 0 && k >= 0 && i < nx && j < ny && k < nz;

  return {
    meta,
    hasSegments: Boolean(segments),
    hu: (i, j, k) => hounsfield[vol[i + nx * (j + ny * k)]],
    airway: (i, j, k) => (inside(i, j, k) ? air[i + nx * (j + ny * k)] : 0),
    /** Lung segment number (1 to 18) at a point, 0 outside the lungs. Borders inside a lobe are estimates. */
    segment: (i, j, k) => (inside(i, j, k) ? seg[i + nx * (j + ny * k)] : 0),
    /** Only on reading cases. lobe: 1 to 5, 0 outside the lungs; edge: within 2 cm of ribs or diaphragm, where plugs do not count. */
    lobe: (i, j, k) => (lobes && inside(i, j, k) ? lobes[i + nx * (j + ny * k)] & 7 : 0),
    edge: (i, j, k) => Boolean(lobes && inside(i, j, k) && lobes[i + nx * (j + ny * k)] & 8),

    slice(plane, index) {
      const p = PLANES[plane], w = meta.size[p.u], h = meta.size[p.v], step = [1, nx, nx * ny];
      const at = (x, y) => { const q = [0, 0, 0]; q[p.axis] = index; q[p.u] = x; q[p.v] = p.up ? h - 1 - y : y; return q; };
      const base = index * step[p.axis] + (p.up ? (h - 1) * step[p.v] : 0), dv = (p.up ? -1 : 1) * step[p.v];
      const each = f => { for (let y = 0, o = 0; y < h; y++) for (let x = 0, q = base + y * dv; x < w; x++, q += step[p.u]) f(o++, q); };
      return {
        w, h, at,
        pixels(window) {
          const table = greys(meta.tones, window);
          const px = new Uint8ClampedArray(w * h * 4).fill(255);
          each((o, q) => { px[4 * o] = px[4 * o + 1] = px[4 * o + 2] = table[vol[q]]; });
          return px;
        },
        /** Lung segments in colour, stronger along the border between two segments. colour(number) → [r, g, b]. */
        fill(colour) {
          const px = new Uint8ClampedArray(w * h * 4), codes = new Uint8Array(w * h), seen = {};
          each((o, q) => { codes[o] = seg[q]; });
          for (let o = 0; o < codes.length; o++) if (codes[o]) {
            const c = codes[o], x = o % w, other = n => n && n !== c;
            const border = (x < w - 1 && other(codes[o + 1])) || (o < w * (h - 1) && other(codes[o + w]));
            px.set([...(seen[c] ??= colour(c)), border ? 230 : 75], 4 * o);
          }
          return px;
        },
        /** A line where the outer 2 cm begin. */
        rim([r, g, b]) {
          const px = new Uint8ClampedArray(w * h * 4), codes = new Uint8Array(w * h);
          each((o, q) => { codes[o] = lobes ? lobes[q] : 0; });
          for (let o = 0; o < codes.length; o++) if (codes[o] && !(codes[o] & 8)) {
            const x = o % w, out = n => n & 8;
            if ((x && out(codes[o - 1])) || (x < w - 1 && out(codes[o + 1])) || out(codes[o - w]) || out(codes[o + w])) px.set([r, g, b, 200], 4 * o);
          }
          return px;
        },
        /** Outlines: colours the wall just outside each airway, so its black centre stays visible. colour(code) → [r, g, b, a] or null. */
        overlay(colour) {
          const px = new Uint8ClampedArray(w * h * 4), codes = new Uint8Array(w * h), seen = {};
          each((o, q) => { codes[o] = air[q]; });
          const paint = (o, c) => { if (!codes[o] && c) { const k = (seen[c] ??= colour(c)); if (k && k[3] > px[4 * o + 3]) px.set(k, 4 * o); } };
          for (let o = 0; o < codes.length; o++) if (codes[o]) {
            const x = o % w, c = codes[o];
            if (x) paint(o - 1, c);
            if (x < w - 1) paint(o + 1, c);
            if (o >= w) paint(o - w, c);
            if (o < w * (h - 1)) paint(o + w, c);
          }
          return px;
        },
      };
    },
  };
}

// ---- view = { w, h, zoom, centre: [x, y, z] in voxels }; w and h in screen pixels
export function scale(scan, plane, view) { // screen pixels per millimetre
  const p = PLANES[plane], { size, spacing } = scan.meta;
  return view.zoom * Math.min(view.w / (size[p.u] * spacing[p.u]), view.h / (size[p.v] * spacing[p.v]));
}

export function toScreen(scan, plane, voxel, view) {
  const p = PLANES[plane], s = scale(scan, plane, view), { spacing } = scan.meta;
  return [view.w / 2 + (voxel[p.u] - view.centre[p.u]) * spacing[p.u] * s,
    view.h / 2 + (p.up ? -1 : 1) * (voxel[p.v] - view.centre[p.v]) * spacing[p.v] * s];
}

export function toVoxel(scan, plane, [x, y], view, index) {
  const p = PLANES[plane], s = scale(scan, plane, view), { spacing } = scan.meta, out = [0, 0, 0];
  out[p.axis] = index;
  out[p.u] = view.centre[p.u] + (x - view.w / 2) / (spacing[p.u] * s);
  out[p.v] = view.centre[p.v] + (p.up ? -1 : 1) * (y - view.h / 2) / (spacing[p.v] * s);
  return out;
}
