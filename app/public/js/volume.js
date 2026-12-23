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

export async function loadScan(url, { fetch = (...a) => globalThis.fetch(...a), onProgress = () => {} } = {}) {
  const get = async name => {
    const r = await fetch(`${url}/${name}`);
    if (!r.ok) throw new Error(t('This CT scan is not on this computer ({file} is missing)', { file: name }));
    return r;
  };
  const damaged = name => new Error(t('The CT scan file {file} is damaged or incomplete', { file: name }));
  const meta = await (await get('meta.json')).json().catch(() => null);
  if (meta?.size?.length !== 3 || meta.spacing?.length !== 3 || !Array.isArray(meta.segments) || !Array.isArray(meta.trunks)) throw damaged('meta.json');
  const [nx, ny, nz] = meta.size, total = nx * ny * nz;
  async function unpack(name, report) {
    const r = await get(name);
    const out = new Uint8Array(total);
    let n = 0;
    try {
      const reader = r.body.pipeThrough(new DecompressionStream('gzip')).getReader();
      for (let part; !(part = await reader.read()).done;) {
        out.set(part.value, n);
        n += part.value.length;
        if (report) onProgress(n / total);
      }
    } catch { n = -1; }
    if (n !== total) throw damaged(name);
    return out;
  }
  const [vol, air] = [await unpack('volume.gz', true), await unpack('airways.gz')];
  const segments = await unpack('segments.gz').catch(() => null), seg = segments ?? new Uint8Array(total); // only needed for the colours
  const inside = (i, j, k) => i >= 0 && j >= 0 && k >= 0 && i < nx && j < ny && k < nz;

  return {
    meta,
    hasSegments: Boolean(segments),
    hu: (i, j, k) => vol[i + nx * (j + ny * k)] * 10 - 1050,
    airway: (i, j, k) => (inside(i, j, k) ? air[i + nx * (j + ny * k)] : 0),
    /** Lung segment number (1 to 18) at a point, 0 outside the lungs. Borders inside a lobe are estimates. */
    segment: (i, j, k) => (inside(i, j, k) ? seg[i + nx * (j + ny * k)] : 0),

    slice(plane, index) {
      const p = PLANES[plane], w = meta.size[p.u], h = meta.size[p.v], step = [1, nx, nx * ny];
      const at = (x, y) => { const q = [0, 0, 0]; q[p.axis] = index; q[p.u] = x; q[p.v] = p.up ? h - 1 - y : y; return q; };
      const base = index * step[p.axis] + (p.up ? (h - 1) * step[p.v] : 0), dv = (p.up ? -1 : 1) * step[p.v];
      const each = f => { for (let y = 0, o = 0; y < h; y++) for (let x = 0, q = base + y * dv; x < w; x++, q += step[p.u]) f(o++, q); };
      return {
        w, h, at,
        pixels({ level, width }) {
          const table = Uint8ClampedArray.from({ length: 256 }, (_, v) => Math.round((v * 10 - 1050 - level + width / 2) / width * 255));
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
