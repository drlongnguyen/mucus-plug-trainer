import { BRONCHI, SEGMENTS, LOBES } from './segments.js';
import { LOBE_COLOURS, SEGMENT_COLOURS, bronchusColour } from './colours.js';
import { t } from './i18n.js';

export const $ = s => document.querySelector(s);
export const el = (tag, props = {}, ...kids) => { const n = Object.assign(document.createElement(tag), props); n.append(...kids); return n; };

/** A slider that lies flat but stands for a height: its left end is the top. The keys up and down must still go up and down. */
export function upIsUp(slider) {
  slider.addEventListener('keydown', e => {
    const step = { ArrowUp: -1, ArrowDown: 1 }[e.key];
    if (!step) return;
    e.preventDefault();
    slider.value = Number(slider.value) + step;
    slider.dispatchEvent(new Event('input', { bubbles: true }));
  });
}

/** Buttons for the 18 segments, grouped by lobe; with `large` also for the large bronchi: those of a lobe before its segments, the central ones first. */
export function segmentButtons(box, side, onClick, { large = false } = {}) {
  const bronchi = list => (large ? list : []).map(b => {
    const n = el('button', { className: 'large', onclick: () => onClick(b.id), textContent: t(b.name) });
    n.dataset.id = b.id;
    n.style.setProperty('--tube', bronchusColour(b));
    return n;
  });
  const central = large ? [el('section', { className: 'central' }, el('h3', { textContent: t('Trachea and central bronchi') }), ...bronchi(BRONCHI.filter(b => b.kind === 'central')))] : [];
  box.replaceChildren(...central, ...LOBES.filter(l => side === 'all' || l.side === side).map(lobe => {
    const group = el('section', {}, el('h3', { textContent: t(lobe.name) }), ...bronchi(BRONCHI.filter(b => b.lobe === lobe.id)),
      ...SEGMENTS.filter(s => s.lobe === lobe.id).map(s => {
        const b = el('button', { onclick: () => onClick(s.id) }, el('b', { textContent: s.id }), ` ${t(s.name)}`);
        b.dataset.id = s.id;
        b.style.setProperty('--seg', SEGMENT_COLOURS[s.id]);
        return b;
      }));
    group.style.setProperty('--lobe', LOBE_COLOURS[lobe.id]);
    return group;
  }));
}
