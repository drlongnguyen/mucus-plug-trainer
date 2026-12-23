// The right side of Explore: the list to choose from and the card of the chosen part. Texts: segments.js (bronchi) and anatomy.js (all others).
import { LOBES, SEGMENTS, TEXT_CHECKED, beyond, branches, bronchus, byId, label, segmentId, siblings } from './segments.js';
import { LISTS, card, groupOf, isCentral, nameOf, say, shortName, sideOf } from './anatomy.js';
import { ORGAN_COLOURS, SEGMENT_COLOURS, STRUCTURE } from './colours.js';
import { el, segmentButtons } from './dom.js';
import { t } from './i18n.js';

const row = (title, text) => (text ? [el('dt', { textContent: t(title) }), el('dd', { textContent: t(text) })] : []);
const footnotes = (title, sources) => [el('p', { className: 'check' }, `${t(title)}: `, ...sources.flatMap((x, i) => [i ? '; ' : '', el('a', { href: x.url, target: '_blank', rel: 'noopener', textContent: t(x.text) })]), '.'),
  el('p', { className: 'check', textContent: TEXT_CHECKED ? t('Text checked by {who}.', { who: TEXT_CHECKED }) : t('Draft text, not yet checked by a radiologist.') })];

/** What to show for the chosen part. choose(id): called when a button leads to another part. */
export function cardOf(id, choose) {
  const links = (name, ids, text) => { const n = el('dd', { className: 'near' }, ...ids.map(i => el('button', { textContent: text(i), onclick: () => choose(i) }))); if (name) n.id = name; return n; };
  const arises = (from, how) => (from ? [el('dt', { textContent: t('Arises from') }), el('dd', { id: 'from', className: 'near' }, el('button', { textContent: nameOf(from), onclick: () => choose(from) }), how ? el('span', { textContent: t(how) }) : '')] : []);
  if (!id) return [el('p', { className: 'hint', textContent: t('Click a branch or a lung segment, or choose one below. Drag to rotate, scroll to zoom. Click the background, or the same branch again, to see everything in colour.') }),
    el('p', { className: 'hint', textContent: t('Arteries, veins, heart and great vessels have their own cards: switch them on above, then click one.') }),
    el('p', { className: 'check', textContent: t('This trainer uses the score with 18 segments: on the left, S1 and S2 count as one (S1+2), and so do S7 and S8 (S7+8). Some published scores count 20.') })];

  if (groupOf(id) !== 'bronchus') {
    const c = card(id), several = new Set(['Collects', 'Divides into', 'Its veins', 'Its artery']);
    return [el('h2', {}, ...(c.code ? [el('b', { textContent: c.code }), ` ${say(c.name)}`] : [el('b', { textContent: say(c.name) })])),
      c.lead ? el('p', { className: 'supplies', textContent: `${say(c.lead)}${c.lead.t ? '.' : ''}` }) : '',
      el('dl', {}, ...c.rows.flatMap(([title, x]) => [el('dt', { textContent: t(title) }),
        x.to ? links('', x.to, i => `${several.has(title) && !isCentral(i) ? shortName(i) : nameOf(i)}${x.varies?.includes(i) ? ` ${t('(contact varies)')}` : ''}`) : el('dd', { textContent: say(x) })])),
      ...footnotes('Sources', c.sources)];
  }
  if (bronchus(id)) {
    const b = bronchus(id), all = beyond(id).filter(byId).map(segmentId);
    const lobe = LOBES.find(l => l.id === b.lobe)?.name;
    return [el('h2', {}, el('b', { textContent: t(b.name) })),
      el('p', { className: 'supplies', textContent: `${lobe ? `${t(lobe)}. ` : ''}${t('Supplies {what}.', { what: id === 'trachea' ? t('both lungs') : all.length > 9 ? t('the whole right lung') : id === 'left_main' ? t('the whole left lung') : all.join(', ') })}` }),
      el('dl', {}, ...arises(b.from),
        el('dt', { textContent: t('Divides into') }), links('into', branches(id), nameOf),
        ...row('How it runs', b.course), ...row('On horizontal CT slices', b.ct), ...row('Usual size', b.size), ...row('If it is blocked', b.blocked),
        ...row('Common variants', b.variants), ...row('About this 3D model', b.model)),
      ...footnotes('Sources', b.sources)];
  }
  const s = byId(id), family = siblings(id);
  return [el('h2', {}, el('b', { textContent: s.id }), ` ${t(s.name)}`),
    el('p', { className: 'supplies', textContent: t('Bronchus {bronchus} supplies segment {segment}.', { bronchus: s.id, segment: segmentId(s.id) }) }),
    el('dl', {},
      el('dt', { textContent: t('Lobe') }), el('dd', { textContent: t(LOBES.find(l => l.id === s.lobe).name) }),
      ...arises(s.from, s.how),
      el('dt', { textContent: t('Sibling bronchi (same parent)') }),
      family.length ? links('siblings', family, label) : el('dd', { id: 'siblings', textContent: t('None. It arises on its own.') }),
      el('dt', { textContent: t('Neighbouring segments (some lie across a fissure)') }),
      links('neighbours', [...s.neighbours, ...s.mayTouch].map(segmentId), n => nameOf(n) + (s.mayTouch.map(segmentId).includes(n) ? ` ${t('(contact varies)')}` : '')),
      ...row('Common variants', s.variants), ...row('About this 3D model', s.model)),
    ...footnotes('Percentages', s.sources)];
}

/** The buttons under the card: what is shown in 3D can be chosen here. kinds: the arteries, veins, heart and great vessels that are switched on. */
export function drawList(box, { shape, kinds }, choose) {
  const button = (id, text, className = '') => { const b = el('button', { className, textContent: text, title: nameOf(id), onclick: () => choose(id) }); b.dataset.id = id; return b; };
  const added = kinds.map(kind => {
    const all = LISTS[kind], big = all.filter(i => kind === 'heart' || kind === 'great' || isCentral(i)), small = all.filter(i => !big.includes(i) && !i.includes('__'));
    const s = el('section', { className: 'added' }, el('h3', { textContent: t({ artery: 'Arteries', vein: 'Veins', heart: 'Heart', great: 'Great vessels' }[kind]) }), ...big.map(i => button(i, nameOf(i))),
      ...['right', 'left'].filter(() => small.length).map(side => el('div', { className: 'near' }, ...small.filter(i => sideOf(i) === side).map(i => button(i, shortName(i))))));
    s.style.setProperty('--lobe', STRUCTURE[kind] ?? ORGAN_COLOURS[big[0]]);
    return s;
  });
  if (shape === 'lungs') {
    const segment = s => { const id = segmentId(s.id), b = button(id, ''); b.replaceChildren(el('b', { textContent: id }), ` ${t(s.name)}`); b.style.setProperty('--seg', SEGMENT_COLOURS[s.id]); return b; };
    box.replaceChildren(el('section', {}, el('h3', { textContent: t('Lungs') }), ...LISTS.lung.map(i => button(i, nameOf(i), 'whole'))),
      ...LOBES.map(l => el('section', { className: 'lobe' }, button(`lobe_${l.id}`, t(l.name), 'large whole'), ...SEGMENTS.filter(s => s.lobe === l.id).map(segment))));
  } else segmentButtons(box, 'all', choose, { large: true });
  box.prepend(...added);
}
