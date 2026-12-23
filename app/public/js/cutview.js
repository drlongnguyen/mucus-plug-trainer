// The horizontal cut: the 3D model at one height, drawn as CT shows it: seen from below, the patient's right on the left, front on top.
import { SEGMENTS, ORGAN_NAMES, STEM_NAMES, SYSTEMS, beyond, bronchus, label, segmentId, segmentLabel, vesselLabel } from './segments.js';
import { ORGAN_COLOURS, SEGMENT_COLOURS, STRUCTURE } from './colours.js';
import { join, cut, area, divide, middle } from './section.js';
import { $ } from './dom.js';

const ORDER = ['lung', 'heart', 'great', 'artery', 'vein', 'share', 'bronchus', 'lumen']; // later ones are drawn on top
const BACK = '#14181b', DIM = '#2c343a', AIR = '#0b0d0f', CHOSEN = '#ffffff';
const ROOM = 14; // mm around the lungs
const NAMED = 260; // mm2: smaller pieces of a segment get no name in the picture

/** parts: from scene.parts(). onPick(id of a segment or a large bronchus, or null), onLevel(mm above the carina). */
export function createCut(box, { parts, onPick, onLevel }) {
  const canvas = $('#cut canvas'), slider = $('#cut input'), tip = $('#cuttip'), pen = canvas.getContext('2d');
  // Heart and vessels are cut by whole circulations, and the large bronchi as one, because their parts alone are open; lungs and segmental bronchi piece by piece.
  const isLarge = p => p.node.startsWith('trunk_');
  const alone = parts.filter(p => (p.kind === 'lung' || p.kind === 'bronchus') && !isLarge(p)).map(p => ({ parts: [p], solid: join([p]) }));
  const all = [...alone, ...[/^trunk_/, ...Object.values(SYSTEMS)].map(s => parts.filter(p => s.test(p.node))).map(q => ({ parts: q, solid: join(q) }))];
  const lungs = alone.filter(b => b.parts[0].kind === 'lung'), top = Math.floor(Math.max(...lungs.map(p => p.solid.high))) - 1, base = Math.ceil(Math.min(...lungs.map(p => p.solid.low))) + 1;
  const reach = [Infinity, -Infinity, Infinity, -Infinity]; // left, right, back, front of the lungs
  for (const { solid: { points } } of lungs) for (let i = 0; i < points.length; i += 3) {
    reach[0] = Math.min(reach[0], points[i]); reach[1] = Math.max(reach[1], points[i]);
    reach[2] = Math.min(reach[2], points[i + 2]); reach[3] = Math.max(reach[3], points[i + 2]);
  }
  slider.min = 0; slider.max = top - base; slider.dataset.base = base;
  let y = -45, chosen = null, lit = new Set(), now = [], scale = 1, left = 0, up = 0; // 45 mm below the carina: hilum, heart and most segments

  const colour = p => (p.kind === 'lung' ? SEGMENT_COLOURS[p.ids[0]] : ORGAN_COLOURS[p.node] ?? STRUCTURE[p.kind]);
  const name = p => (p.kind === 'lung' ? segmentLabel(p.ids[0]) : p.ids.length ? (p.kind === 'bronchus' ? label(p.ids[0]) : vesselLabel(p.ids, p.kind)) : ORGAN_NAMES[p.node] ?? STEM_NAMES[p.node]);

  function draw() {
    const w = canvas.clientWidth, h = canvas.clientHeight, dots = Math.min(devicePixelRatio, 2);
    if (!w || !h) return;
    if (canvas.width !== Math.round(w * dots) || canvas.height !== Math.round(h * dots)) { canvas.width = Math.round(w * dots); canvas.height = Math.round(h * dots); }
    scale = Math.min(w / (reach[1] - reach[0] + 2 * ROOM), h / (reach[3] - reach[2] + 2 * ROOM));
    left = w / 2 - (reach[0] + reach[1]) / 2 * scale;
    up = h / 2 + (reach[2] + reach[3]) / 2 * scale;
    pen.setTransform(dots, 0, 0, dots, 0, 0);
    pen.fillStyle = BACK;
    pen.fillRect(0, 0, w, h);
    for (const p of now) {
      const own = isLarge(p) && p.node === `trunk_${chosen}`, strong = !chosen || own || p.ids.some(id => lit.has(id));
      if (p.kind === 'bronchus') { // as on CT: air is black, the wall bright; a chosen large bronchus is filled, as in the 3D view
        pen.fillStyle = own ? CHOSEN : AIR; pen.strokeStyle = strong ? STRUCTURE.bronchus : '#5a6167'; pen.lineWidth = strong && chosen ? 2.6 : 1.6;
      } else {
        pen.globalAlpha = strong ? 1 : p.kind === 'lung' ? 1 : 0.35;
        pen.fillStyle = strong || p.kind !== 'lung' ? colour(p) : DIM; pen.strokeStyle = BACK; pen.lineWidth = p.kind === 'lung' ? 1.4 : 0.8;
      }
      pen.fill(p.path, 'nonzero');
      if (ORDER[p.layer] !== 'lumen') pen.stroke(p.path); // no line where one large bronchus goes over into the next
      pen.globalAlpha = 1;
    }
    pen.textAlign = 'center'; pen.textBaseline = 'middle'; pen.lineJoin = 'round';
    for (const p of now) if (p.spot && (!chosen || lit.has(p.ids[0]))) write(segmentId(p.ids[0]), p.spot[0] * scale + left, up - p.spot[1] * scale, 'bold 13px');
    for (const [t, x, z] of [['R', 12, h / 2], ['L', w - 12, h / 2], ['Front', w / 2, 11], ['Back', w / 2, h - 11]]) write(t, x, z, '650 14px', '#a5afb6');
  }
  function write(text, x, z, font, ink = '#ffffff') {
    pen.font = `${font} -apple-system, "Segoe UI", sans-serif`;
    pen.strokeStyle = 'rgb(12 15 17 / .85)'; pen.lineWidth = 3.5; pen.strokeText(text, x, z);
    pen.fillStyle = ink; pen.fillText(text, x, z);
  }

  /** Cut everything at the present height. Outlines are kept in mm and drawn into paths for the present size of the picture. */
  function slice() {
    now = [];
    for (const b of all) {
      const found = new Map();
      for (const loop of cut(b.solid, y)) divide(loop).forEach(({ part, line }, i) => { // i > 0: a share of an outline that another part has already filled
        const key = `${part} ${i > 0}`;
        if (!found.has(key)) found.set(key, { ...b.parts[part], layer: ORDER.indexOf(!i ? b.parts[part].kind : b.parts[part].kind === 'bronchus' ? 'lumen' : 'share'), loops: [] });
        found.get(key).loops.push(line);
      });
      now.push(...found.values());
    }
    now.sort((a, b) => a.layer - b.layer);
    paths();
    pen.setTransform(1, 0, 0, 1, 0, 0);
    const tubes = now.filter(p => ['bronchus', 'artery', 'vein'].includes(p.kind)).flatMap(p => p.loops.filter(l => area(l) > 25).flat());
    for (const p of now) if (p.kind === 'lung' && p.loops.reduce((a, l) => a + area(l), 0) > NAMED) {
      const found = middle(p.loops, (x, z) => pen.isPointInPath(p.path, x * scale + left, up - z * scale, 'nonzero'), tubes);
      if (found?.room > 4) p.spot = found.at;
    }
    box.dataset.level = y;
    slider.value = top - y;
    const text = y ? `${Math.abs(y)} mm ${y < 0 ? 'below' : 'above'} the carina` : 'Level of the carina';
    slider.setAttribute('aria-valuetext', text);
    $('#cutlevel').textContent = text;
    const here = new Set(now.flatMap(p => (p.kind === 'lung' ? p.ids : []))), of = s => SEGMENTS.filter(q => q.id[0] === s && here.has(q.id)).map(q => segmentId(q.id)).join(', ');
    const organs = [...new Set(now.map(p => ORGAN_NAMES[p.node]).filter(Boolean))].join(', ');
    $('#cutparts').textContent = [of('R') && `Right lung: ${of('R')}.`, of('L') && `Left lung: ${of('L')}.`, organs && `Between them: ${organs}.`].filter(Boolean).join(' ');
    onLevel(y);
  }
  function paths() {
    const w = canvas.clientWidth, h = canvas.clientHeight;
    scale = Math.min(w / (reach[1] - reach[0] + 2 * ROOM), h / (reach[3] - reach[2] + 2 * ROOM)) || 1;
    left = w / 2 - (reach[0] + reach[1]) / 2 * scale;
    up = h / 2 + (reach[2] + reach[3]) / 2 * scale;
    for (const p of now) {
      p.path = new Path2D();
      for (const loop of p.loops) { loop.forEach(([x, z], i) => p.path[i ? 'lineTo' : 'moveTo'](x * scale + left, up - z * scale)); p.path.closePath(); }
    }
  }
  function go(to) {
    y = Math.min(top, Math.max(base, Math.round(to)));
    slice();
    draw();
  }

  const at = e => {
    const r = canvas.getBoundingClientRect(), x = e.clientX - r.left, z = e.clientY - r.top;
    pen.setTransform(1, 0, 0, 1, 0, 0);
    return now.findLast(p => pen.isPointInPath(p.path, x, z, 'nonzero'));
  };
  canvas.onpointermove = e => {
    const p = at(e);
    tip.hidden = !p;
    if (!p) return;
    tip.textContent = name(p);
    const r = box.getBoundingClientRect(), x = e.clientX - r.left, z = e.clientY - r.top;
    tip.style.left = `${Math.max(4, Math.min(x + 14, r.width - tip.offsetWidth - 6))}px`;
    tip.style.top = `${Math.max(z - 34, 6)}px`;
  };
  canvas.onpointerleave = () => { tip.hidden = true; };
  canvas.onclick = e => { const p = at(e); if (!p || p.ids.length) onPick(p ? p.ids.find(id => id !== chosen) ?? p.ids[0] : null); else if (isLarge(p)) onPick(p.node.slice(6)); };
  let rolled = 0;
  canvas.addEventListener('wheel', e => {
    e.preventDefault();
    rolled += e.deltaMode ? e.deltaY * 20 : e.deltaY;
    const steps = Math.trunc(rolled / 25);
    if (steps) { rolled -= steps * 25; go(y - steps); }
  }, { passive: false });
  slider.oninput = () => go(top - Number(slider.value));
  new ResizeObserver(() => { if (canvas.clientWidth) { paths(); draw(); } }).observe(canvas);
  slice();
  draw();

  /** The level at which this segment is largest; for a large bronchus the middle of it. */
  function best(id) {
    if (bronchus(id)) {
      const { positions } = parts.find(p => p.node === `trunk_${id}`), high = positions.filter((_, i) => i % 3 === 1);
      return (high.reduce((a, b) => Math.min(a, b)) + high.reduce((a, b) => Math.max(a, b))) / 2;
    }
    const { solid } = lungs.find(b => b.parts[0].ids[0] === id);
    let most = 0, found = y;
    for (let k = Math.max(base, Math.ceil(solid.low)); k <= Math.min(top, solid.high); k += 3) {
      const size = cut(solid, k).reduce((a, l) => a + area(l), 0);
      if (size > most) { most = size; found = k; }
    }
    return found;
  }

  return {
    /** Mark a segment, or a large bronchus with all it supplies, or nothing. If it is not in this cut, move to it. */
    show(id) {
      const other = id !== chosen;
      chosen = id;
      lit = new Set(id ? [id, ...(bronchus(id) ? beyond(id) : [])] : []);
      if (other && id && !now.some(p => (bronchus(id) ? p.node === `trunk_${id}` : p.kind === 'lung' && p.ids[0] === id))) go(best(id)); else draw();
    },
    level: () => y };
}
