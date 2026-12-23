// The CT screen (stage 2): scroll, guided tour, find, name, and checking of the drafted names.
import { $, el, segmentButtons } from './dom.js';
import { phrase, t } from './i18n.js';
import { SEGMENTS, label, segmentLabel } from './segments.js';
import { SEGMENT_COLOURS, rgb } from './colours.js';
import { makeAnswer } from './quiz.js';
import { loadScan } from './volume.js';
import { createCtView } from './ctview.js';
import { confirmed, describe, judge, nextCtQuestion } from './ctquiz.js';
import { EXAMPLE } from './readquiz.js';
import { createReading } from './reading.js';

export const SCANS = { tour: 'aeropath-4', test: 'aeropath-7' };
const CLOSE = 3.5; // zoom at which a segmental bronchus is easy to see
const YELLOW = '#ffd65c', GREEN = '#6fd08c', RED = '#f07f78';
const rgba = (hex, a) => [...rgb(hex), a];
const code = id => SEGMENTS.findIndex(s => s.id === id) + 1;

export function createCt({ store }) {
  let view = null, scan = null, mode = 'scroll', loading = 0, q = null, tour = null, reading = null, read = null, chosenCase = EXAMPLE;
  const choice = n => $(`#ct input[name=${n}]:checked`).value;
  const segment = id => scan.meta.segments.find(s => s.id === id);
  const trunk = id => { const found = scan.meta.trunks.find(q => q.id === id); return found && t(found.label); };
  const panel = (...kids) => $('#ctpanel').replaceChildren(...kids.filter(Boolean));
  const p = (text, className = '') => el('p', { textContent: text, className }); // text: already translated

  async function open() {
    const cases = choice('scan') === 'read', want = cases ? chosenCase : SCANS[choice('scan')];
    $('#ctcases').hidden = !cases;
    if (cases) (read ??= createReading({ store, onChoose: id => { chosenCase = id; open(); } })).list(want);
    if (scan?.meta.id === want) return;
    if (scan?.meta.role === 'read') read.leave();
    const mine = ++loading;
    scan = null;
    delete $('#ct').dataset.scan;
    $('#ctbody').hidden = true;
    $('#ctmessage').hidden = false;
    $('#ctmessage').textContent = t('Loading the CT scan… {n}%', { n: 0 });
    try {
      const s = await loadScan(`scans/${want}`, { onProgress: f => { if (mine === loading) $('#ctmessage').textContent = t('Loading the CT scan… {n}%', { n: Math.round(100 * f) }); } });
      if (mine !== loading) return;
      scan = s;
    } catch (e) {
      if (mine === loading) $('#ctmessage').textContent = `${e.message}. ${t('The other screens still work.')}`;
      return;
    }
    $('#ctmessage').hidden = true;
    $('#ctbody').hidden = false;
    view ??= createCtView($('#panes'), { onEnter: () => (scan.meta.role === 'read' ? read.mark() : submit()), onMove: c => { $('#ct').dataset.cross = JSON.stringify(c.map(v => Math.round(v * 10) / 10)); here(); } });
    view.setScan(scan);
    for (const [what, off] of [['#ctmodes', cases], [$('#outline').parentElement, cases], [$('#fill').parentElement, cases], [$('#rim').parentElement, !cases]]) (typeof what === 'string' ? $(what) : what).hidden = off;
    if (cases) {
      q = tour = reading = null;
      delete $('#ctpanel').dataset.ask;
      for (const id of ['#fillwhy', '#here']) $(id).hidden = true;
      view.show({ marks: [], path: null, outline: null, outlineKey: '', fill: null });
      read.open(scan, view);
      $('#ct').dataset.scan = scan.meta.id;
      return;
    }
    $('#rim').checked = false;
    view.show({ rim: null });
    $('#ctsource').replaceChildren('CT: ', el('a', { href: scan.meta.source.url, target: '_blank', rel: 'noopener', textContent: scan.meta.source.text }), `, ${t('AeroPath patient {n}', { n: scan.meta.id.split('-')[1] })}.`);
    const ok = confirmed(scan).length > 0;
    for (const [value, on] of Object.entries({ tour: ok && scan.meta.role === 'tour', find: ok, name: ok })) {
      const i = $(`#ct input[name=ctmode][value=${value}]`);
      i.disabled = !on;
      if (i.checked && !on) $('#ct input[name=ctmode][value=scroll]').checked = true;
    }
    setMode();
    $('#ct').dataset.scan = scan.meta.id;
  }

  function setMode() {
    mode = choice('ctmode');
    q = tour = reading = null;
    delete $('#ctpanel').dataset.ask;
    $('#ctlist').replaceChildren();
    $('#outline').checked = mode === 'tour' || mode === 'check';
    view.show({ marks: [], path: null });
    if (mode === 'scroll') scrollMode();
    if (mode === 'tour') tourMode();
    if (mode === 'find' || mode === 'name') ask();
    if (mode === 'check') checkMode();
    outline();
    segments();
  }

  /** Lung segments in colour. Never while a question is open; on the test scan only after an answer, to keep the test fair. */
  function segments() {
    const answered = Boolean(q?.done), open = confirmed(scan).length > 0;
    const allowed = open && scan.hasSegments && (q ? answered : scan.meta.role === 'tour' && mode !== 'check');
    $('#fill').disabled = !allowed;
    $('#fillwhy').hidden = allowed || !open;
    $('#fillwhy').textContent = t(!scan.hasSegments ? 'The segment colours could not be loaded. Everything else works.' : q ? 'Segment colours are available after you answer.' : 'Segment colours are not shown here, because they would give the answers away.');
    const names = confirmed(scan);
    view.show({ fill: allowed && $('#fill').checked ? n => (names.includes(SEGMENTS[n - 1].id) ? rgb(SEGMENT_COLOURS[SEGMENTS[n - 1].id]) : [140, 145, 150]) : null });
    here();
  }
  /** Says which segment the cross is in. */
  function here() {
    if (scan.meta.role === 'read') return;
    const on = !$('#fill').disabled && $('#fill').checked, n = on && view ? scan.segment(...view.cross.map(Math.round)) : 0;
    $('#here').hidden = !on;
    if (!on) return;
    const id = n && SEGMENTS[n - 1].id;
    $('#here').replaceChildren(...(!n ? [t('The cross is outside the lungs.')]
      : confirmed(scan).includes(id) ? phrase('The cross is in {segment}. Lobe borders were found by software and follow the visible fissures; borders between segments are estimated.', { segment: el('b', { textContent: segmentLabel(id) }) })
        : [t('The cross is in a segment whose name was not confirmed on this scan.')]));
  }

  /** Colours for the airway outline: the named ones stand out, everything else is plain. */
  function outline(strong = outline.last ?? {}) {
    outline.last = strong;
    const marked = Object.entries(strong).map(([id, c]) => [code(id), rgba(c, 235)]);
    view.show($('#outline').checked
      ? { outline: c => marked.find(m => m[0] === c)?.[1] ?? [120, 200, 255, 150], outlineKey: JSON.stringify(strong) }
      : { outline: null, outlineKey: '' });
  }

  /** Who doubts what: the reader's own doubts, and names held back because the segment map does not fit them. */
  function leftOut() {
    const { confirmed: yes, held = [] } = scan.meta.check, unsure = SEGMENTS.map(s => s.id).filter(id => !yes.includes(id) && !held.includes(id));
    return (unsure.length ? ` ${t('The reviewer was unsure about {list}.', { list: unsure.join(', ') })}` : '')
      + (held.length ? ` ${t('This project holds back {list}, because the segment map does not fit the drafted name.', { list: held.join(', ') })}` : '')
      + (unsure.length || held.length ? ` ${t('These are left out until they have been looked at again.')}` : '');
  }

  // ---- Scroll
  function scrollMode() {
    outline.last = {};
    const ok = confirmed(scan).length > 0;
    panel(p(t('Scroll each view with the mouse wheel or its slider. Click to place the cross: the other two views jump to the same point. Drag to move the picture.')),
      ok ? p(`${t('Airway names on this scan were checked by a reviewer, {date}.', { date: scan.meta.check.date })}${leftOut()}${scan.meta.check.remark ? ` ${t(scan.meta.check.remark)}` : ''}`, 'check')
        : p(t('The airway names on this scan have not been checked by a radiologist yet, so the tour and the questions are locked. Until then, practise scrolling: start at the trachea and follow one airway outwards. “Show airways” draws a line around the airways, as outlined by the makers of the dataset.'), 'note'),
      scan.meta.role === 'tour' ? null : p(t('This is the test scan. It has no tour, so it shows what you can do on a new patient.'), 'note'));
  }

  // ---- Tour
  function tourMode() {
    segmentButtons($('#ctlist'), 'all', id => { tour = { id, step: 0 }; view.zoomTo(CLOSE); tourStep(); });
    const open = confirmed(scan);
    for (const b of $('#ctlist').querySelectorAll('button')) b.disabled = !open.includes(b.dataset.id);
    outline.last = {};
    panel(p(t('Choose a segment. The tour starts at the trachea and follows the airway to it, step by step.')),
      open.length < SEGMENTS.length ? p(`${t('Some names are in doubt on this scan.')}${leftOut()}`, 'note') : null);
  }
  function tourStep() {
    const s = segment(tour.id), step = s.steps[tour.step], at = s.path[step.i], last = tour.step === s.steps.length - 1;
    pressed(tour.id);
    const name = trunk(step.name) ?? (last ? t('{name}, further out', { name: label(step.name) }) : label(step.name));
    const go = n => () => { tour.step += n; tourStep(); };
    panel(el('h2', { textContent: label(tour.id) }), p(t('Step {n} of {all}', { n: tour.step + 1, all: s.steps.length }), 'note'), el('p', {}, el('b', { textContent: name })), p(describe(step.angle)),
      tour.step + 1 < s.steps.length ? p(t('Before the next step, try to scroll there yourself along the yellow dots.'), 'note') : null,
      el('div', { className: 'row' }, el('button', { textContent: t('Previous'), disabled: !tour.step, onclick: go(-1) }), el('button', { className: 'main', textContent: t('Next step'), disabled: last, onclick: go(1) })));
    view.moveTo(at, { centre: true });
    view.show({ path: s.path, marks: [{ at, colour: YELLOW, text: name }] });
    outline({ [tour.id]: YELLOW });
  }
  const pressed = id => { for (const b of $('#ctlist').querySelectorAll('button')) b.setAttribute('aria-pressed', b.dataset.id === id); };

  // ---- Find and Name
  function ask() {
    q = { ...nextCtQuestion(store.history, { mode: `ct-${mode}`, scan, last: q?.seg }), done: false };
    $('#ctpanel').dataset.ask = q.seg;
    $('#outline').checked = false;
    view.show({ marks: [], path: null });
    outline({});
    segments();
    const feedback = el('div', { id: 'ctfeedback' });
    feedback.setAttribute('role', 'status');
    if (mode === 'find') {
      panel(el('p', { id: 'ctquestion' }, ...phrase('Find the bronchus of {name}.', { name: el('strong', { textContent: label(q.seg) }) })),
        p(t('Scroll to it, click inside it to place the cross, then press the button.'), 'note'),
        el('button', { className: 'main', id: 'ctsubmit', textContent: t('This is it'), onclick: submit }), feedback);
    } else {
      const names = el('div', { id: 'ctnames' });
      const back = () => view.moveTo(q.point, { centre: true });
      panel(el('p', { id: 'ctquestion' }, ...phrase('Which segment does the {airway} belong to?', { airway: el('mark', { textContent: t('circled airway') }) })),
        p(t('Follow it back towards the trachea if you are not sure.'), 'note'),
        el('button', { textContent: t('Back to the circle'), onclick: back }), feedback, names);
      segmentButtons(names, 'all', answer);
      view.show({ marks: [{ at: q.point, colour: YELLOW }] });
      view.zoomTo(CLOSE);
      back();
    }
  }
  function submit() {
    if (!q || q.done || mode !== 'find') return;
    const hit = judge(scan, view.cross);
    if (hit.kind === 'segment') return answer(hit.id);
    $('#ctfeedback').replaceChildren(p({
      trunk: t('That is part of: {name}. Go further out, to a segmental branch.', { name: hit.name && t(hit.name) }),
      unnamed: t('That small airway has no name on this scan. Try a neighbouring one.'),
      none: t('No airway is outlined here. Look for a black centre that connects back to the trachea as you scroll.'),
      dense: t('This point is not air: it is a vessel or the airway wall. Arteries run right beside the bronchi. Click the black centre of the airway.'),
      unconfirmed: t('The name of this airway was not confirmed on this scan, so it does not count. Try another one.'),
    }[hit.kind]));
  }
  function answer(given) {
    if (q.done) return;
    q.done = true;
    store.add(makeAnswer({ mode: `ct-${mode}`, seg: q.seg, given, scope: 'all', scan: scan.meta.id }));
    const right = given === q.seg, s = segment(q.seg), origin = s.path[s.steps.at(-2).i];
    const show = () => view.moveTo(origin, { centre: true });
    const marks = [{ at: origin, colour: GREEN, text: label(q.seg) }];
    if (mode === 'find') marks.push({ at: [...view.cross], colour: right ? GREEN : RED, text: right ? '' : label(given) });
    else marks.push({ at: q.point, colour: right ? GREEN : RED });
    view.show({ marks, path: s.path });
    $('#outline').checked = true;
    outline({ [q.seg]: GREEN, ...(right || !confirmed(scan).includes(given) ? {} : { [given]: RED }) });
    segments();
    $('#ctsubmit')?.remove();
    for (const b of document.querySelectorAll('#ctnames button')) {
      b.disabled = true;
      if (b.dataset.id === q.seg) b.classList.add('right');
      else if (b.dataset.id === given) b.classList.add('wrong');
    }
    const next = el('button', { className: 'main', textContent: t('Next question'), onclick: ask });
    $('#ctfeedback').replaceChildren(
      right ? p(t('Right: {name}.', { name: label(q.seg) }), 'right') : p(t('Not quite. You marked {given}. {right} is shown in green.', { given: label(given), right: label(q.seg) }), 'wrong'),
      el('div', { className: 'row' }, next, el('button', { textContent: t('Go to {name}', { name: q.seg }), onclick: show })));
    next.focus();
  }

  // ---- Check names: for the experienced reader. Hidden behind a warning, because it shows the answers.
  const KEY = () => `mucus-plug-trainer.check.${scan.meta.id}`;
  const saveReading = () => { try { localStorage.setItem(KEY(), JSON.stringify(reading)); } catch { /* the text below still works */ } };
  function checkMode() {
    reading = { by: '', marks: {} };
    try { reading = { ...reading, ...JSON.parse(localStorage.getItem(KEY()) ?? '{}') }; } catch { /* start again */ }
    outline.last = {};
    panel(p(t('This screen is for the radiologist who checks the names.')),
      p(t('If you are learning, stop here: it shows the answers on this scan.'), 'wrong'),
      el('button', { className: 'main', textContent: t('Start checking'), onclick: () => {
        segmentButtons($('#ctlist'), 'all', id => checkOne(id));
        view.zoomTo(CLOSE);
        checkOne(SEGMENTS.find(s => !reading.marks[s.id])?.id ?? 'RB1');
      } }));
  }
  // The result that is sent stays in English; on the screen `say` translates it.
  const verdictText = (m, say = x => x) => say(m.verdict) + (m.should ? `, ${say('should be')} ${m.should}` : '') + (m.note ? ` (${m.note})` : '');

  function checkOne(id) {
    const s = segment(id), origin = s.path[s.steps.at(-2).i], saved = reading.marks[id];
    $('#ctpanel').dataset.ask = id;
    pressed(id);
    for (const b of $('#ctlist').querySelectorAll('button')) b.classList.toggle('done', Boolean(reading.marks[b.dataset.id]));

    const save = verdict => {
      reading.marks[id] = { verdict, should: verdict === 'wrong' ? should.value : '', note: note.value.trim() };
      saveReading();
      const i = SEGMENTS.findIndex(x => x.id === id);
      checkOne([...SEGMENTS.slice(i + 1), ...SEGMENTS.slice(0, i)].find(x => !reading.marks[x.id])?.id ?? id);
    };
    const should = el('select', { id: 'should' }, el('option', { value: '', textContent: t('not sure which') }), ...SEGMENTS.filter(x => x.id !== id).map(x => el('option', { value: x.id, textContent: label(x.id) })));
    should.value = saved?.should ?? '';
    const note = el('input', { id: 'note', type: 'text', value: saved?.note ?? '', placeholder: t('optional, e.g. starts too far out') });
    const correction = el('div', { hidden: saved?.verdict !== 'wrong' },
      el('p', {}, el('label', { htmlFor: 'should', textContent: `${t('Should be')} ` }), should),
      el('button', { className: 'main', textContent: t('Save and go on'), onclick: () => save('wrong') }));
    const name = el('input', { id: 'reader', type: 'text', value: reading.by, oninput: () => { reading.by = name.value; saveReading(); result.value = resultText(); } });
    const result = el('textarea', { id: 'ctresult', readOnly: true, rows: 8, value: resultText() });
    result.setAttribute('aria-label', t('Result to send'));
    const copy = el('button', { textContent: t('Copy result'), onclick: async () => {
      try { await navigator.clipboard.writeText(result.value); copy.textContent = t('Copied'); } catch { result.select(); }
    } });

    panel(p(t('These are draft names, made from the shape of the airways. They are not an answer key. Untick “Show airways” to see the plain CT.'), 'note'),
      el('h2', { textContent: label(id) }),
      saved ? p(t('Saved: {what}.', { what: verdictText(saved, t) })) : null,
      s.unsure ? p(t('Please look closely: this one was less clear when drafted.'), 'wrong') : null,
      p(t('Is the yellow airway this segment?')),
      el('p', {}, el('label', { htmlFor: 'note', textContent: `${t('Note')} ` }), note),
      el('div', { className: 'row' }, el('button', { className: 'main', textContent: t('Correct'), onclick: () => save('right') }),
        el('button', { textContent: t('Wrong'), onclick: () => { correction.hidden = false; should.focus(); } }), el('button', { textContent: t('Not sure'), onclick: () => save('not sure') })),
      correction,
      el('p', {}, el('label', { htmlFor: 'reader', textContent: `${t('Your name')} ` }), name), result, copy);
    view.moveTo(origin, { centre: true });
    view.show({ path: s.path, marks: [{ at: origin, colour: YELLOW, text: label(id) }] });
    outline({ [id]: YELLOW });
  }
  function resultText() {
    const done = SEGMENTS.filter(s => reading.marks[s.id]);
    return [`Airway names on ${scan.meta.id}`, `Checked by: ${reading.by || '(name)'}, ${new Date().toISOString().slice(0, 10)}`, `${done.length} of ${SEGMENTS.length} looked at`,
      ...done.map(s => `${s.id}: ${verdictText(reading.marks[s.id])}`)].join('\n');
  }

  for (const i of document.querySelectorAll('#ct input[name=scan]')) i.onchange = open;
  for (const i of document.querySelectorAll('#ct input[name=ctmode]')) i.onchange = setMode;
  for (const i of document.querySelectorAll('#ct input[name=window]')) i.onchange = () => view.show({ window: choice('window') });
  $('#outline').onchange = () => outline();
  $('#fill').onchange = segments;
  $('#rim').onchange = () => view.show({ rim: $('#rim').checked ? [255, 214, 92] : null });
  $('#ctin').onclick = () => view.zoomBy(1.5);
  $('#ctout').onclick = () => view.zoomBy(1 / 1.5);
  $('#ctreset').onclick = () => view.reset();
  return { open };
}
