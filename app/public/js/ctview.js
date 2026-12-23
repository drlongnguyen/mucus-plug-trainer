// Three linked CT slices on canvases: scroll, pan, zoom, place the cross, draw marks.
import { PLANES, WINDOWS, scale, toScreen, toVoxel } from './volume.js';
import { el, upIsUp } from './dom.js';
import { t } from './i18n.js';

const CLICK_MOVE = 5;      // pixels; more than this is a pan, not a click
const WHEEL_STEP = 30;     // wheel distance for one slice
const MAX_ZOOM = 10;

export function createCtView(box, { onMove, onEnter = () => {} }) {
  let scan = null, cross = [0, 0, 0], look = { window: 'lung', outline: null, fill: null, marks: [], path: null }, queued = false;
  const panes = Object.entries(PLANES).map(([plane, p]) => {
    const canvas = el('canvas', { tabIndex: 0 });
    canvas.setAttribute('aria-label', t(`${p.label} slice. Arrow keys scroll.`));
    const slider = el('input', { type: 'range', min: 0, step: 1 });
    slider.setAttribute('aria-label', t(`${p.label} slice number`));
    const node = el('div', { className: 'pane' }, canvas, el('span', { className: 'plane', textContent: t(p.label) }),
      ...p.sides.map((edge, i) => el('span', { className: `edge e${i}`, textContent: edge })),
      el('label', { className: 'level' }, el('span', { textContent: t(p.ends[0]) }), slider, el('span', { textContent: t(p.ends[1]) })));
    if (p.down) upIsUp(slider);
    node.dataset.plane = plane;
    box.append(node);
    const pane = { plane, p, canvas, slider, view: { w: 1, h: 1, zoom: 1, centre: [0, 0, 0] }, picture: document.createElement('canvas'), drawn: '' };
    listen(pane);
    new ResizeObserver(() => { draw(); }).observe(canvas);
    return pane;
  });

  /** Slice number to place on the slider, and back. */
  const place = (p, n) => (p.down ? scan.meta.size[p.axis] - 1 - n : n);
  const clamp = v => v.map((x, i) => Math.min(Math.max(x, 0), scan.meta.size[i] - 1));
  function moveTo(voxel, { centre = false } = {}) {
    cross = clamp(voxel);
    for (const { view, p } of panes) {
      if (centre && view.zoom > 1) view.centre = [...cross];
      view.centre[p.axis] = cross[p.axis];
    }
    onMove(cross);
    draw();
  }
  const scroll = (pane, n) => { const v = [...cross]; v[pane.p.axis] = Math.round(v[pane.p.axis]) + n; moveTo(v); };

  function zoomBy(f, only = panes) {
    for (const { view, p } of only) {
      const before = view.zoom;
      view.zoom = Math.min(Math.max(view.zoom * f, 1), MAX_ZOOM);
      if (view.zoom === 1) view.centre = scan.meta.size.map(n => n / 2);
      else for (const a of [p.u, p.v]) view.centre[a] = cross[a] + (view.centre[a] - cross[a]) * before / view.zoom; // keep the cross in place
    }
    draw();
  }

  function listen(pane) {
    const { canvas, slider, view, p, plane } = pane;
    let wheel = 0;
    canvas.addEventListener('wheel', e => {
      e.preventDefault();
      if (!scan) return;
      if (e.ctrlKey) return zoomBy(Math.exp(-e.deltaY / 120), [pane]);
      wheel += e.deltaMode === 1 ? e.deltaY * WHEEL_STEP : e.deltaY;
      const n = Math.trunc(wheel / WHEEL_STEP);
      wheel -= n * WHEEL_STEP;
      if (n) scroll(pane, p.axis === 2 ? -n : n); // down the wheel: towards the feet
    }, { passive: false });
    slider.addEventListener('input', () => { const v = [...cross]; v[p.axis] = place(p, Number(slider.value)); moveTo(v); });
    canvas.addEventListener('keydown', e => {
      if (e.key === 'Enter' && scan) { e.preventDefault(); onEnter(); return; }
      const n = { ArrowUp: 1, ArrowDown: -1, PageUp: 10, PageDown: -10 }[e.key];
      if (n && scan) { e.preventDefault(); scroll(pane, p.axis === 2 ? n : -n); }
    });
    let down = null, apart = 0;
    const fingers = new Map(), spread = () => { const [a, b] = [...fingers.values()]; return Math.hypot(a.x - b.x, a.y - b.y); };
    const lift = e => { fingers.delete(e.pointerId); apart = 0; };
    canvas.addEventListener('pointerdown', e => { if (scan && e.button === 0) { fingers.set(e.pointerId, { x: e.clientX, y: e.clientY }); if (fingers.size === 2) { apart = spread(); down = null; return; } canvas.setPointerCapture(e.pointerId); down = { x: e.clientX, y: e.clientY, centre: [...view.centre], far: false }; } });
    canvas.addEventListener('pointermove', e => {
      if (fingers.has(e.pointerId)) fingers.set(e.pointerId, { x: e.clientX, y: e.clientY });
      if (fingers.size === 2 && apart) { const now = spread(); zoomBy(now / apart, [pane]); apart = now; return; }
      if (!down) return;
      const dx = e.clientX - down.x, dy = e.clientY - down.y;
      if (Math.hypot(dx, dy) > CLICK_MOVE) down.far = true;
      if (!down.far) return;
      const s = scale(scan, plane, view), { spacing } = scan.meta;
      view.centre[p.u] = down.centre[p.u] - dx / (spacing[p.u] * s);
      view.centre[p.v] = down.centre[p.v] - (p.up ? -1 : 1) * dy / (spacing[p.v] * s);
      draw();
    });
    canvas.addEventListener('pointerup', e => {
      lift(e);
      const click = down && !down.far;
      down = null;
      if (!click) return;
      const r = canvas.getBoundingClientRect();
      const v = toVoxel(scan, plane, [e.clientX - r.left, e.clientY - r.top], view, cross[p.axis]);
      if (v.every((x, i) => x > -1 && x < scan.meta.size[i])) moveTo(v);
    });
    canvas.addEventListener('pointercancel', e => { lift(e); down = null; });
  }

  function draw() {
    if (queued) return;
    queued = true;
    requestAnimationFrame(() => { queued = false; if (scan) panes.forEach(drawPane); });
  }

  function drawPane(pane) {
    const { canvas, plane, p, view, picture, slider } = pane, ratio = devicePixelRatio || 1;
    view.w = canvas.clientWidth; view.h = canvas.clientHeight;
    if (!view.w || !view.h) return;
    const W = Math.round(view.w * ratio), H = Math.round(view.h * ratio);
    if (canvas.width !== W || canvas.height !== H) { canvas.width = W; canvas.height = H; }
    const index = Math.round(cross[p.axis]);
    slider.max = scan.meta.size[p.axis] - 1;
    slider.value = place(p, index);

    const key = `${index} ${look.window} ${Boolean(look.fill)} ${look.outlineKey ?? ''} ${look.rim ?? ''}`;
    if (pane.drawn !== key) {
      const s = scan.slice(plane, index);
      picture.width = s.w; picture.height = s.h;
      const c = picture.getContext('2d');
      c.putImageData(new ImageData(s.pixels(WINDOWS[look.window]), s.w, s.h), 0, 0);
      for (const px of [look.fill && s.fill(look.fill), look.rim && s.rim(look.rim), look.outline && s.overlay(look.outline)]) if (px) {
        const top = new OffscreenCanvas(s.w, s.h);
        top.getContext('2d').putImageData(new ImageData(px, s.w, s.h), 0, 0);
        c.drawImage(top, 0, 0);
      }
      pane.drawn = key;
    }
    const g = canvas.getContext('2d');
    g.setTransform(ratio, 0, 0, ratio, 0, 0);
    g.fillStyle = '#000';
    g.fillRect(0, 0, view.w, view.h);
    const { size, spacing } = scan.meta, s = scale(scan, plane, view), corner = [0, 0, 0];
    corner[p.u] = -0.5; corner[p.v] = p.up ? size[p.v] - 0.5 : -0.5;
    const [x0, y0] = toScreen(scan, plane, corner, view);
    g.imageSmoothingQuality = 'high';
    g.drawImage(picture, x0, y0, size[p.u] * spacing[p.u] * s, size[p.v] * spacing[p.v] * s);

    const off = v => Math.abs(v[p.axis] - index) * spacing[p.axis]; // mm from this slice
    if (look.path) {
      g.fillStyle = '#ffd65c';
      for (const v of look.path) if (off(v) < 2.5) { const [x, y] = toScreen(scan, plane, v, view); g.fillRect(x - 1, y - 1, 2, 2); }
    }
    const [cx, cy] = toScreen(scan, plane, cross, view), gap = 13;
    g.strokeStyle = 'rgb(120 200 255 / .75)'; g.lineWidth = 1;
    g.beginPath();
    for (const [a, b, c, d] of [[0, cy, cx - gap, cy], [cx + gap, cy, view.w, cy], [cx, 0, cx, cy - gap], [cx, cy + gap, cx, view.h]]) { g.moveTo(a, b); g.lineTo(c, d); }
    g.stroke();
    g.font = '600 13px -apple-system, sans-serif';
    for (const m of look.marks) {
      if (off(m.at) > 2) continue;
      const [x, y] = toScreen(scan, plane, m.at, view);
      g.strokeStyle = g.fillStyle = m.colour; g.lineWidth = 2;
      g.beginPath(); g.arc(x, y, 10, 0, 2 * Math.PI); g.stroke();
      if (m.text) {
        const w = g.measureText(m.text).width, left = Math.min(Math.max(x + 14, 4), view.w - w - 8);
        g.fillStyle = 'rgb(16 20 23 / .85)'; g.fillRect(left - 4, y - 25, w + 8, 18);
        g.fillStyle = m.colour; g.fillText(m.text, left, y - 11);
      }
    }
  }

  const reset = () => { for (const { view } of panes) { view.zoom = 1; view.centre = scan.meta.size.map(n => n / 2); } moveTo(cross); };
  return {
    /** The cross starts at the carina, or in the middle of a reading case, which has no named airways. */
    setScan(s) { scan = s; for (const q of panes) q.drawn = ''; cross = s.meta.carina ? [...s.meta.carina] : s.meta.size.map(n => Math.floor(n / 2)); reset(); },
    /** window, rim (colour of the line 2 cm from ribs and diaphragm, or null), fill (segment number → colour, or null), outline (code → colour or null) with outlineKey naming it, marks [{at, colour, text}], path [voxel] */
    show(next) { look = { ...look, ...next }; draw(); },
    moveTo, reset, zoomBy,
    /** Zoom in to at least this much. */
    zoomTo(z) { for (const { view } of panes) view.zoom = Math.max(view.zoom, z); draw(); },
    get cross() { return cross; },
  };
}
