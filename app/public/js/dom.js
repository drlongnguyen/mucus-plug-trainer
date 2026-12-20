import { SEGMENTS, LOBES } from './segments.js';
import { LOBE_COLOURS, SEGMENT_COLOURS } from './colours.js';

export const $ = s => document.querySelector(s);
export const el = (tag, props = {}, ...kids) => { const n = Object.assign(document.createElement(tag), props); n.append(...kids); return n; };

/** Buttons for the 18 segments, grouped by lobe. */
export function segmentButtons(box, side, onClick) {
  box.replaceChildren(...LOBES.filter(l => side === 'all' || l.side === side).map(lobe => {
    const group = el('section', {}, el('h3', { textContent: lobe.name }),
      ...SEGMENTS.filter(s => s.lobe === lobe.id).map(s => {
        const b = el('button', { onclick: () => onClick(s.id) }, el('b', { textContent: s.id }), ` ${s.name}`);
        b.dataset.id = s.id;
        b.style.setProperty('--seg', SEGMENT_COLOURS[s.id]);
        return b;
      }));
    group.style.setProperty('--lobe', LOBE_COLOURS[lobe.id]);
    return group;
  }));
}
