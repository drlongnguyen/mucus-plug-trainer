// The horizontal cut: real CT slices beside the 3D view, seen from below as always on CT: the patient's right on the left, front on top.
import { SEGMENTS, beyond, bronchus, label, segmentId, segmentLabel } from './segments.js';
import { ORGAN_COLOURS, SEGMENT_COLOURS, STRUCTURE, rgb } from './colours.js';
import { paint } from './cutdata.js';
import { t } from './i18n.js';
import { $, upIsUp } from './dom.js';

const BACK = '#14181b', CHOSEN = [255, 214, 92], AIRWAY = [120, 200, 255], UNSURE = [150, 156, 162];
const KIND = { artery: STRUCTURE.artery, vein: STRUCTURE.vein, aorta: ORGAN_COLOURS.great_aorta, vena: ORGAN_COLOURS.great_svc, heart: ORGAN_COLOURS.heart_right_ventricle };
const number = id => SEGMENTS.findIndex(s => s.id === id) + 1;

/** cut: from loadCut(). onPick(id of a segment or a large bronchus, or null), onLevel(mm above the carina of the 3D model). */
export function createCut(box, { cut, onPick, onLevel }) {
  const { meta } = cut, [w, h] = meta.size, canvas = $('#cut canvas'), slider = $('#cut input[type=range]'), tip = $('#cuttip'), pen = canvas.getContext('2d');
  const sure = n => meta.confirmed.includes(SEGMENTS[n - 1].id);
  const picture = new OffscreenCanvas(w, h);
  let k = cut.fromModel(-45), now = null, chosen = null, lit = new Set(), scale = 1, left = 0, top = 0, waiting = null;
  slider.min = 0; slider.max = cut.count - 1; slider.dataset.lowest = meta.lowest;
  const look = () => ({ window: $('input[name=cutwindow]:checked').value, segments: $('#cutsegments').checked, vessels: $('#cutvessels').checked, airways: $('#cutairways').checked });

  const partName = p => (p.id && !p.sure ? t('Bronchus whose name is not confirmed on this scan') : p.id ? bronchus(p.id)?.name ? t(bronchus(p.id).name) : label(p.id) : t(p.name));
  const segmentName = n => (sure(n) ? segmentLabel(SEGMENTS[n - 1].id) : t('{segment}: name not confirmed on this scan', { segment: segmentId(SEGMENTS[n - 1].id) }));
  function name(i) {
    const p = now.part[i] && meta.parts[now.part[i] - 1], n = now.seg[i];
    if (p && (p.kind === 'artery' || p.kind === 'vein') && n) return t(p.kind === 'artery' ? 'Lung artery in {segment}' : 'Lung vein in {segment}', { segment: `${segmentId(SEGMENTS[n - 1].id)}${sure(n) ? '' : '?'}` });
    return p ? partName(p) : n ? segmentName(n) : '';
  }

  function render() {
    if (!now) return;
    const v = look();
    const px = paint(now, meta.tones, { window: v.window,
      segment: n => (chosen ? lit.has(SEGMENTS[n - 1].id) : v.segments) ? { colour: sure(n) ? rgb(SEGMENT_COLOURS[SEGMENTS[n - 1].id]) : UNSURE, strength: 0.3 } : null,
      colour: c => { const hex = v.vessels && KIND[meta.parts[c - 1].kind]; return hex ? { colour: rgb(hex), strength: 0.55 } : null; },
      ring: c => { const p = meta.parts[c - 1]; return p.kind !== 'bronchus' ? null : p.id && p.id === chosen ? { colour: CHOSEN, strength: 1, wide: true } : v.airways ? { colour: AIRWAY, strength: 0.6 } : null; } });
    picture.getContext('2d').putImageData(new ImageData(px, w, h), 0, 0);
    draw();
  }

  function draw() {
    const W = canvas.clientWidth, H = canvas.clientHeight, dots = Math.min(devicePixelRatio || 1, 2);
    if (!W || !H) return;
    if (canvas.width !== Math.round(W * dots) || canvas.height !== Math.round(H * dots)) { canvas.width = Math.round(W * dots); canvas.height = Math.round(H * dots); }
    scale = Math.min(W / w, H / h);
    left = (W - w * scale) / 2; top = (H - h * scale) / 2;
    pen.setTransform(dots, 0, 0, dots, 0, 0);
    pen.fillStyle = BACK;
    pen.fillRect(0, 0, W, H);
    pen.imageSmoothingQuality = 'high';
    if (now) pen.drawImage(picture, left, top, w * scale, h * scale);
    pen.textAlign = 'center'; pen.textBaseline = 'middle'; pen.lineJoin = 'round';
    const v = look();
    if (now) for (const [n, x, y] of meta.spots[now.k]) {
      const { id } = SEGMENTS[n - 1];
      if (chosen ? lit.has(id) : v.segments) write(sure(n) ? segmentId(id) : `${segmentId(id)}?`, left + (x + 0.5) * scale, top + (y + 0.5) * scale, 'bold 13px');
    }
    for (const [text, x, y] of [['R', 12, H / 2], ['L', W - 12, H / 2], [t('Front'), W / 2, 11], [t('Back'), W / 2, H - 11]]) write(text, x, y, '650 14px', '#a5afb6');
  }
  function write(text, x, y, font, ink = '#ffffff') {
    pen.font = `${font} -apple-system, "Segoe UI", sans-serif`;
    pen.strokeStyle = 'rgb(12 15 17 / .85)'; pen.lineWidth = 3.5; pen.strokeText(text, x, y);
    pen.fillStyle = ink; pen.fillText(text, x, y);
  }

  /** What is on this slice, in words. */
  function describe() {
    const mm = Math.round(cut.level(k)), text = mm ? t(mm < 0 ? '{mm} mm below the carina' : '{mm} mm above the carina', { mm: Math.abs(mm) }) : t('Level of the carina');
    slider.value = cut.count - 1 - k;
    slider.setAttribute('aria-valuetext', text);
    $('#cutlevel').textContent = text;
    if (!now || now.k !== k) return;
    const count = new Array(19).fill(0), parts = new Set(now.part);
    for (const n of now.seg) count[n]++;
    const here = SEGMENTS.filter((s, i) => count[i + 1] * meta.spacing[0] * meta.spacing[1] > 40), of = side => here.filter(s => s.side === side).map(s => segmentId(s.id)).join(', ');
    const organs = [...new Set(meta.parts.filter((p, i) => parts.has(i + 1) && (['heart', 'aorta', 'vena'].includes(p.kind) || p.node === 'esophagus')).map(p => t(p.name)))].join(', ');
    $('#cutparts').textContent = [of('right') && t('Right lung: {list}.', { list: of('right') }), of('left') && t('Left lung: {list}.', { list: of('left') }), organs && t('Between them: {list}.', { list: organs })].filter(Boolean).join(' ');
    $('#cutremark').textContent = t(meta.remark); // about LS9
    $('#cutremark').hidden = !meta.remark || !here.some(s => s.id === 'LB9');
    box.dataset.level = mm;
    box.dataset.slice = k;
  }

  /** Unpacking takes a few milliseconds; while scrolling fast only the newest slice is drawn. */
  async function go(to) {
    k = Math.min(cut.count - 1, Math.max(0, Math.round(to)));
    onLevel(cut.toModel(k));
    describe();
    if (waiting) return waiting;
    waiting = (async () => {
      while (!now || now.k !== k) {
        now = await cut.slice(k);
        render();
      }
      describe();
    })().finally(() => { waiting = null; });
    await waiting;
    for (const n of [k + 1, k - 1, k + 2, k - 2]) if (n >= 0 && n < cut.count) cut.slice(n).catch(() => {}); // the neighbours come next
  }

  const at = e => {
    const r = canvas.getBoundingClientRect(), x = Math.floor((e.clientX - r.left - left) / scale), y = Math.floor((e.clientY - r.top - top) / scale);
    return now && x >= 0 && y >= 0 && x < w && y < h ? y * w + x : -1;
  };
  canvas.onpointermove = e => {
    const i = at(e), text = i < 0 ? '' : name(i);
    tip.hidden = !text;
    if (!text) return;
    tip.textContent = text;
    const r = box.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top;
    tip.style.left = `${Math.max(4, Math.min(x + 14, r.width - tip.offsetWidth - 6))}px`;
    tip.style.top = `${Math.max(y - 34, 6)}px`;
  };
  canvas.onpointerleave = () => { tip.hidden = true; };
  canvas.onclick = e => {
    const i = at(e), p = i >= 0 && now.part[i] && meta.parts[now.part[i] - 1], n = i >= 0 && now.seg[i];
    if (p?.id && p.sure) onPick(p.id);
    else if (n) onPick(SEGMENTS[n - 1].id);
    else if (!p) onPick(null);
  };
  let rolled = 0;
  canvas.addEventListener('wheel', e => {
    e.preventDefault();
    rolled += e.deltaMode ? e.deltaY * 20 : e.deltaY;
    const steps = Math.trunc(rolled / 25);
    if (steps) { rolled -= steps * 25; go(k - steps); }
  }, { passive: false });
  upIsUp(slider);
  slider.oninput = () => go(cut.count - 1 - Number(slider.value));
  for (const i of box.querySelectorAll('fieldset input')) i.onchange = render;
  new ResizeObserver(draw).observe(canvas);

  return {
    ready: go(k),
    /** Mark a segment, or a large bronchus with all it supplies, or nothing. If it is not on this slice, go to one that shows it well. */
    async show(id) {
      const other = id !== chosen;
      chosen = id;
      lit = new Set(id ? [id, ...(bronchus(id) ? beyond(id) : [])] : []);
      if (other && id && now) {
        const own = bronchus(id) ? meta.parts.findIndex(p => p.id === id) + 1 : number(id), field = bronchus(id) ? now.part : now.seg;
        if (id in meta.best && !field.includes(own)) await go(meta.best[id]);
      }
      render();
      describe();
    },
    level: () => cut.toModel(k) };
}
