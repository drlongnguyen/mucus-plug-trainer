// The reading cases of the CT tab: read a whole scan, mark every mucus plug, then compare with the published key.
import { $, el, segmentButtons } from './dom.js';
import { LOBES, SEGMENTS, segmentId, segmentLabel } from './segments.js';
import { CASES, EXAMPLE, judgeReading, plugScore, readingAnswer, readingStats } from './readquiz.js';
import { phrase, t } from './i18n.js';

const CLOSE = 3.5, YELLOW = '#ffd65c', GREEN = '#6fd08c', RED = '#f07f78', BLUE = '#78c8ff';
const KEY = id => `mucus-plug-trainer.reading.${id}`; // an unfinished reading survives closing the page
const STUDY = { text: 'Sonoda 2025', url: 'https://doi.org/10.1183/23120541.00377-2025' }, RULE = { text: 'Dunican 2018', url: 'https://doi.org/10.1172/JCI95693' };
const link = x => el('a', { href: x.url, target: '_blank', rel: 'noopener', textContent: x.text });

export function createReading({ store, onChoose }) {
  let scan = null, view = null, work = null, step = 0, since = 0;
  const p = (text, className = '') => el('p', { textContent: text, className });
  const lobe = plug => plug.lobes.map(id => t(LOBES.find(l => l.id === id).name)).join(` ${t('or')} `); // beside a fissure two are possible
  const title = id => (id === EXAMPLE ? t('Example') : t('Case {n}', { n: Number(id.slice(-2)) }));
  const example = () => scan.meta.id === EXAMPLE;

  /** The buttons of all cases, with what is done. */
  function list(chosen) {
    const { first } = readingStats(store.history);
    $('#ctcases').replaceChildren(...[EXAMPLE, ...CASES].map(id => {
      const done = first.get(id), b = el('button', { textContent: id === EXAMPLE ? t('Example') : String(Number(id.slice(-2))), title: done ? t('Read: {found} of {of} plugs found', done) : title(id), onclick: () => onChoose(id) });
      b.dataset.case = id;
      b.setAttribute('aria-pressed', id === chosen);
      b.classList.toggle('done', Boolean(done));
      return b;
    }));
  }

  const keep = () => { try { localStorage.setItem(KEY(scan.meta.id), JSON.stringify({ ...work, seconds: seconds() })); } catch { /* it still works until the page is closed */ } };
  const seconds = () => work.seconds + (Date.now() - since) / 1000;
  /** Another scan is opened: stop the clock and keep the unfinished reading. */
  function leave() { if (work && !work.result) keep(); work = scan = null; }

  function open(newScan, newView) {
    scan = newScan; view = newView; step = 0; since = Date.now();
    work = { marks: [], looked: [], seconds: 0 };
    if (!example()) try { const saved = JSON.parse(localStorage.getItem(KEY(scan.meta.id)) ?? 'null'); if (Array.isArray(saved?.marks) && !saved.result) work = { ...work, ...saved }; } catch { /* start again */ }
    $('#rim').checked = false;
    view.show({ rim: null });
    $('#ctsource').replaceChildren('CT: ', link(scan.meta.source), '. ', ...phrase('Key: {study}, plugs marked by a pulmonologist and a radiology resident.', { study: link(STUDY) }));
    if (example()) showExample(); else showReading();
  }

  const panel = (...kids) => $('#ctpanel').replaceChildren(...kids.filter(Boolean));
  const goTo = (at, zoom = true) => { if (zoom) view.zoomTo(CLOSE); view.moveTo(at, { centre: true }); };
  const rules = () => el('details', {}, el('summary', { textContent: t('What counts as a mucus plug?') }),
    el('ul', {}, ...[
      t('The airway is filled completely. A partly filled airway does not count.'),
      t('Scroll towards the trachea: a plug continues into the black centre of an airway. A vessel leads only to other vessels.'),
      t('It is usually a little greyer than the vessel beside it. Cut across it is round, lengthways it looks like a tube or a branch.'),
      t('The outer 2 cm under the ribs and the diaphragm do not count. “2 cm line” shows where they begin.'),
    ].map(x => el('li', { textContent: x }))), el('p', { className: 'check' }, ...phrase('Rule of the study: {rule}.', { rule: link(RULE) })));

  // ---- the example: the key is shown from the start
  function showExample() {
    const { key } = scan.meta, plug = key[step], go = n => () => { step += n; showExample(); };
    panel(el('h2', { textContent: t('Example: {n} mucus plugs, step by step', { n: key.length }) }), rules(),
      p(t('Plug {n} of {all}', { n: step + 1, all: key.length }), 'note'), el('p', {}, el('b', { textContent: lobe(plug) })), p(guess(plug), 'check'),
      p(t('Scroll up and down from here. Find the open airway that leads into the plug, and the artery beside it.'), 'note'),
      el('div', { className: 'row' }, el('button', { textContent: t('Previous'), disabled: !step, onclick: go(-1) }), el('button', { className: 'main', textContent: t('Next plug'), disabled: step === key.length - 1, onclick: go(1) })),
      step === key.length - 1 ? p(t('Now read a case yourself: choose a number above.')) : null);
    $('#ctlist').replaceChildren();
    view.show({ marks: key.map((k, i) => ({ at: k.at, colour: i === step ? YELLOW : BLUE, text: i === step ? '' : String(i + 1) })) });
    goTo(plug.at);
  }
  /** Which segment? Only an estimate, from its place in the lobe. */
  const guess = plug => t('Segment, only estimated: {list}', { list: plug.guess.map(segmentId).join(` ${t('or')} `) });

  // ---- reading
  function showReading() {
    const note = el('p', { className: 'wrong', id: 'readnote' });
    note.setAttribute('role', 'status');
    panel(el('h2', { textContent: title(scan.meta.id) }), p(t('Read the whole scan and mark every mucus plug. There may be none.')), rules(),
      el('button', { className: 'main', id: 'readmark', textContent: t('Mark a plug at the cross'), onclick: mark }), note,
      el('ol', { id: 'readmarks' }, ...work.marks.map(row)),
      el('button', { id: 'readdone', textContent: t('Finish and compare'), onclick: finish }));
    checklist();
    draw();
  }
  function row(m, i) {
    const segment = el('select', { onchange: () => { m.seg = segment.value || null; keep(); checklist(); } }, el('option', { value: '', textContent: t('Which segment?') }), ...SEGMENTS.map(s => el('option', { value: s.id, textContent: segmentLabel(s.id) })));
    segment.value = m.seg ?? '';
    segment.setAttribute('aria-label', t('Segment of mark {n}', { n: i + 1 }));
    const away = el('button', { textContent: '×', title: t('Delete'), onclick: () => { work.marks.splice(i, 1); keep(); showReading(); } });
    away.setAttribute('aria-label', t('Delete mark {n}', { n: i + 1 }));
    return el('li', {}, el('div', {}, el('button', { textContent: t('Go to'), onclick: () => goTo(m.at) }), segment, away));
  }
  function mark() {
    if (!scan || example() || work.result) return;
    const at = view.cross.map(Math.round), say = text => { $('#readnote').textContent = text; };
    if (!scan.lobe(...at)) return say(t('The cross is outside the lungs. Click on the plug first.'));
    if (work.marks.some(m => m.at.every((v, i) => Math.abs(v - at[i]) < 2))) return say(t('There is a mark here already.'));
    work.marks.push({ at, seg: null });
    keep();
    showReading();
    if (scan.edge(...at)) say(t('This mark lies in the outer 2 cm, which do not count.'));
  }
  /** 18 segments to tick off, so that none is forgotten. A segment with a mark counts as looked at. */
  function checklist() {
    const list = $('#ctlist'), marked = new Set(work.marks.map(m => m.seg)), left = SEGMENTS.filter(s => !marked.has(s.id) && !work.looked.includes(s.id)).length;
    segmentButtons(list, 'all', id => { work.looked = work.looked.includes(id) ? work.looked.filter(x => x !== id) : [...work.looked, id]; keep(); checklist(); });
    for (const b of list.querySelectorAll('button')) { b.classList.toggle('done', work.looked.includes(b.dataset.id)); b.classList.toggle('plug', marked.has(b.dataset.id)); }
    list.prepend(p(left ? t('Tick off each segment when you have followed its airways. Left: {n}.', { n: left }) : t('All 18 segments looked at.'), 'note'));
  }
  const draw = () => view.show({ marks: work.marks.map((m, i) => ({ at: m.at, colour: YELLOW, text: String(i + 1) })) });

  // ---- result
  function finish() {
    const time = seconds();
    work.result = judgeReading(scan.meta, work.marks);
    work.seconds = time;
    try { localStorage.removeItem(KEY(scan.meta.id)); } catch { /* nothing was kept */ }
    store.add(readingAnswer({ scan: scan.meta.id, ...work }));
    list(scan.meta.id);
    showResult();
  }
  function showResult() {
    const { key, source } = scan.meta, { found, missed, extra } = work.result, score = plugScore(work.marks), minutes = Math.max(1, Math.round(work.seconds / 60));
    const line = (colour, text, at, more) => { const li = el('li', {}, el('button', { textContent: t('Go to'), onclick: () => goTo(at) }), el('span', { textContent: text }), more ? el('span', { className: 'check', textContent: more }) : ''); li.style.setProperty('--mark', colour); return li; };
    const own = i => (work.marks[i].seg ? t('You: {segment}.', { segment: segmentId(work.marks[i].seg) }) : '');
    panel(el('h2', { textContent: title(scan.meta.id) }),
      p(key.length ? t('You found {found} of {of} mucus plugs.', { found: key.length - missed, of: key.length }) : t('The readers of the study found no mucus plug on this scan.'), missed ? 'wrong' : 'right'),
      p(extra.length ? t(extra.length > 1 ? '{n} of your marks are not in the key.' : '{n} of your marks is not in the key.', { n: extra.length }) : t('None of your marks is wrong.'), extra.length ? 'wrong' : 'right'),
      el('ol', { id: 'readresult' },
        ...key.map((k, i) => line(found[i] < 0 ? RED : GREEN, `${t(found[i] < 0 ? 'Missed: {lobe}' : 'Found: {lobe}', { lobe: lobe(k) })}`, k.at, `${guess(k)}. ${found[i] < 0 ? '' : own(found[i])}`)),
        ...extra.map(i => line(BLUE, t('Your mark {n}: not in the key', { n: i + 1 }), work.marks[i].at, own(i)))),
      extra.length ? p(t('Marks that are not in the key are mostly vessels, thick walls, partly filled airways, or plugs in the outer 2 cm. The key itself is the agreement of two readers; it is not perfect.'), 'note') : null,
      p(t('Your score: {n} of 18 segments with a plug (group {group}).', { n: score.segments, group: t(score.group) }) + (score.unnamed ? ` ${t('{n} of your marks have no segment.', { n: score.unnamed })}` : '')),
      p(t('Time: about {n} minutes. Scan: {scan}.', { n: minutes, scan: source.name })),
      el('div', { className: 'row' }, el('button', { className: 'main', textContent: t('Next case'), onclick: () => onChoose(CASES[(CASES.indexOf(scan.meta.id) + 1) % CASES.length]) }),
        el('button', { textContent: t('Read again'), onclick: () => { work = { marks: [], looked: [], seconds: 0 }; since = Date.now(); view.reset(); showReading(); } })),
      p(t('Only the first reading of a case counts in Progress.'), 'check'), rules());
    $('#ctlist').replaceChildren();
    view.show({ marks: [...key.map((k, i) => ({ at: k.at, colour: found[i] < 0 ? RED : GREEN, text: t(found[i] < 0 ? 'missed' : 'found') })), ...extra.map(i => ({ at: work.marks[i].at, colour: BLUE, text: t('mark {n}', { n: i + 1 }) }))] });
    const first = key[Math.max(found.findIndex(f => f < 0), 0)]?.at ?? work.marks[0]?.at;
    if (first) goTo(first);
  }

  return { list, open, leave, mark };
}
