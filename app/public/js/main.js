import { SEGMENTS, LOBES, TEXT_CHECKED, beyond, branches, bronchus, byId, label, segmentId, segmentLabel, siblings, vesselLabel, wayBack } from './segments.js';
import { pickNext, makeAnswer, stats } from './quiz.js';
import { createStore, browserFetch } from './store.js';
import { createScene } from './scene.js';
import { loadCut } from './cutdata.js';
import { createCut } from './cutview.js';
import { createCt, SCANS } from './ct.js';
import { ctStats } from './ctquiz.js';
import { $, el, segmentButtons } from './dom.js';
import { LANGUAGES, lang, phrase, setLanguage, t, translatePage } from './i18n.js';

translatePage();

const ASKED = '#ffd65c', RIGHT = '#6fd08c', WRONG = '#f07f78', CHOSEN = '#ffffff';

let tab = 'explore', selected = null, view = null, ct = null, cut = null;
const quiz = { seg: null, answered: false };
// On this Mac a small local program saves answers to a file. Online there is none, so the browser keeps them.
const online = !['127.0.0.1', 'localhost'].includes(location.hostname);
const store = createStore({ onChange: showUnsaved, ...(online && { fetch: browserFetch({
  getItem: k => localStorage.getItem(k), setItem: (k, v) => localStorage.setItem(k, v) }) }) });
const choice = name => $(`input[name=${name}]:checked`).value;

// ---- Explore. `selected` is a segment (RB4) or a large bronchus (middle_lobe).
const nameOf = id => (bronchus(id) ? t(bronchus(id).name) : label(id));
const toggle = id => select(id === selected ? null : id);
const links = (id, ids, text) => el('dd', { id, className: 'near' }, ...ids.map(n => el('button', { textContent: text(n), onclick: () => select(n) })));
const row = (title, text) => (text ? [el('dt', { textContent: t(title) }), el('dd', { textContent: t(text) })] : []);
const arises = (from, how) => (from ? [el('dt', { textContent: t('Arises from') }), el('dd', { id: 'from', className: 'near' }, el('button', { textContent: nameOf(from), onclick: () => select(from) }), how ? el('span', { textContent: t(how) }) : '')] : []);
const footnotes = (title, sources) => [el('p', { className: 'check' }, `${t(title)}: `, ...sources.flatMap((x, i) => [i ? '; ' : '', el('a', { href: x.url, target: '_blank', rel: 'noopener', textContent: t(x.text) })]), '.'),
  el('p', { className: 'check', textContent: TEXT_CHECKED ? t('Text checked by {who}.', { who: TEXT_CHECKED }) : t('Draft text, not yet checked by a radiologist.') })];

function select(id) {
  selected = id;
  const side = id && (bronchus(id) ?? byId(id)).side;
  if (id && view && view.side !== 'both' && view.side !== side) { $(`input[name=side][value=${side || 'both'}]`).checked = true; setSide(); }
  for (const b of $('#list').querySelectorAll('button')) b.setAttribute('aria-pressed', b.dataset.id === id);
  if (!id) {
    $('#card').replaceChildren(el('p', { className: 'hint', textContent: t('Click a branch or a lung segment, or choose one below. Drag to rotate, scroll to zoom. Click the background, or the same branch again, to see everything in colour.') }),
      el('p', { className: 'check', textContent: t('This trainer uses the score with 18 segments: on the left, S1 and S2 count as one (S1+2), and so do S7 and S8 (S7+8). Some published scores count 20.') }));
  } else if (bronchus(id)) {
    const b = bronchus(id), all = beyond(id).filter(byId).map(segmentId);
    const lobe = LOBES.find(l => l.id === b.lobe)?.name;
    $('#card').replaceChildren(
      el('h2', {}, el('b', { textContent: t(b.name) })),
      el('p', { className: 'supplies', textContent: `${lobe ? `${t(lobe)}. ` : ''}${t('Supplies {what}.', { what: id === 'trachea' ? t('both lungs') : all.length > 9 ? t('the whole right lung') : id === 'left_main' ? t('the whole left lung') : all.join(', ') })}` }),
      el('dl', {}, ...arises(b.from),
        el('dt', { textContent: t('Divides into') }), links('into', branches(id), nameOf),
        ...row('How it runs', b.course), ...row('On horizontal CT slices', b.ct), ...row('Usual size', b.size), ...row('If it is blocked', b.blocked),
        ...row('Common variants', b.variants), ...row('About this 3D model', b.model)),
      ...footnotes('Sources', b.sources));
  } else {
    const s = byId(id);
    const family = siblings(id);
    $('#card').replaceChildren(
      el('h2', {}, el('b', { textContent: s.id }), ` ${t(s.name)}`),
      el('p', { className: 'supplies', textContent: t('Bronchus {bronchus} supplies segment {segment}.', { bronchus: s.id, segment: segmentId(s.id) }) }),
      el('dl', {},
        el('dt', { textContent: t('Lobe') }), el('dd', { textContent: t(LOBES.find(l => l.id === s.lobe).name) }),
        ...arises(s.from, s.how),
        el('dt', { textContent: t('Sibling bronchi (same parent)') }),
        family.length ? links('siblings', family, label) : el('dd', { id: 'siblings', textContent: t('None. It arises on its own.') }),
        el('dt', { textContent: t('Neighbouring segments (some lie across a fissure)') }),
        links('neighbours', [...s.neighbours, ...s.mayTouch], n => segmentLabel(n) + (s.mayTouch.includes(n) ? ` ${t('(contact varies)')}` : '')),
        ...row('Common variants', s.variants), ...row('About this 3D model', s.model)),
      ...footnotes('Percentages', s.sources));
  }
  paint();
}

// ---- Quiz
function ask() {
  const mode = choice('mode'), scope = choice('scope');
  quiz.seg = pickNext(store.history, { mode, scope, last: quiz.seg });
  quiz.answered = false;
  $('#question').dataset.ask = quiz.seg;
  $('#question').replaceChildren(...(mode === 'name'
    ? phrase('Which segment does the {branch} supply?', { branch: el('mark', { textContent: t('yellow branch') }) })
    : phrase('Click the bronchus of {name}.', { name: el('strong', { textContent: label(quiz.seg) }) })));
  $('#feedback').replaceChildren();
  $('#next').hidden = true;
  $('#answers').hidden = mode === 'find';
  segmentButtons($('#answers'), scope, answer);
  paint();
}

function answer(given) {
  if (quiz.answered) return;
  quiz.answered = true;
  const a = makeAnswer({ mode: choice('mode'), seg: quiz.seg, given, scope: choice('scope') });
  quiz.given = given;
  store.add(a);
  $('#feedback').replaceChildren(a.correct
    ? el('p', { className: 'right', textContent: t('Right: {name}.', { name: label(a.seg) }) })
    : el('p', { className: 'wrong', textContent: choice('mode') === 'name'
      ? t('Not quite. The branch is {right}; you chose {given}. Both are shown on the tree.', { right: label(a.seg), given: label(given) })
      : t('Not quite. You clicked {given}. {right} is shown in green.', { right: label(a.seg), given: label(given) }) }));
  for (const b of $('#answers').querySelectorAll('button')) {
    b.disabled = true;
    if (b.dataset.id === a.seg) b.classList.add('right');
    else if (b.dataset.id === given) b.classList.add('wrong');
  }
  $('#next').hidden = false;
  $('#next').focus();
  paint();
}

// ---- Progress
let testNames = null; // segments confirmed on the test scan; null when the scan is not here
async function confirmedOn(scan) {
  try { return (await (await fetch(`scans/${scan}/meta.json`)).json()).check?.confirmed ?? []; } catch { return null; }
}
function showProgress() {
  const { perSegment, last40, ready } = stats(store.history);
  const onCt = ctStats(store.history, SCANS.test, testNames ?? []);
  const box = $('#progress'), title = text => el('h2', { textContent: t(text) }), note = text => el('p', { className: 'note', textContent: text });
  const notes = store.skipped ? [note(t(store.skipped > 1 ? '{n} damaged lines in the progress file could not be read. The other answers are kept.' : '{n} damaged line in the progress file could not be read. The other answers are kept.', { n: store.skipped }))] : [];
  if (!store.history.length) {
    box.replaceChildren(title('Progress'), ...notes, el('p', { textContent: t('No answers yet. Start a quiz and your results will appear here.') }));
    return;
  }
  const anyWeak = Object.values(perSegment).some(s => s.name.weak || s.find.weak), left = 40 - last40.n;
  const bar = el('div', { className: 'bar' }, el('i'), el('u'));
  bar.firstChild.style.width = `${last40.pct ?? 0}%`;
  const cell = c => { const td = el('td', { className: c.weak ? 'weak' : '' }, c.n ? `${c.correct}/${c.n}` : t('not tried')); if (c.weak) td.dataset.weak = t('practise'); return td; };
  const next = ready ? t('Target reached. You are ready for stage 2, tracing airways on CT.')
    : left > 0 ? t(left === 1 ? '{n} more question with “All 18” to complete the set.' : '{n} more questions with “All 18” to complete the set.', { n: left })
      : [t('Keep going.'), anyWeak && t('The segments marked below need the most practice.')].filter(Boolean).join(' ');
  const done = onCt.ready ? ` ${t(onCt.of === SEGMENTS.length ? 'Target reached.' : 'All that can be tested on this scan.')}` : '';
  box.replaceChildren(
    title('Stage 1: last 40 questions'), ...notes,
    el('p', { className: 'score' }, el('b', { textContent: last40.pct === null ? t('No result yet') : `${last40.pct}%` }),
      ` ${t('{right} of {n} right. Target: 90% over 40 questions.', { right: last40.correct, n: last40.n })}`),
    bar,
    el('p', { textContent: next }),
    note(t('Only questions with “All 18” count here. Segments you get wrong are asked more often, so this result is a little harder than a random test.')),
    title('By segment, all answers'),
    el('table', {},
      el('thead', {}, el('tr', {}, ...['Segment', 'Name the branch', 'Find the branch'].map(h => el('th', { textContent: t(h) })))),
      el('tbody', {}, ...SEGMENTS.map(s => el('tr', {}, el('th', { scope: 'row' }, el('b', { textContent: s.id }), ` ${t(s.name)}`),
        cell(perSegment[s.id].name), cell(perSegment[s.id].find))))),
    title('Stage 2: found on the test CT'),
    ...(onCt.of ? [el('p', { className: 'score' }, el('b', { textContent: t('{n} of {all}', { n: onCt.count, all: onCt.of }) }), ` ${t('segments found without labels.')}${done}`),
      ...(onCt.of < SEGMENTS.length ? [note(t('{list} are not tested, because their names are in doubt on this scan.', { list: SEGMENTS.map(s => s.id).filter(id => !(id in onCt.located)).join(', ') }))] : []),
      el('p', { className: 'chips' }, ...Object.entries(onCt.located).map(([id, ok]) => el('span', { className: { true: 'right', false: 'wrong' }[ok] ?? '', textContent: id })))]
      : [el('p', { textContent: t(testNames ? 'Locked until a radiologist has checked the airway names on the test scan.' : 'The test scan is not available here.') })]));
}

// ---- shared
function paint() {
  if (!view) return;
  if (tab === 'explore') cut?.show(selected);
  if (tab === 'explore') {
    // the way back to the trachea keeps its colours; behind a large bronchus also everything it supplies
    view.show({ colours: 'lobe', fade: Boolean(selected), keep: new Set(selected ? [...wayBack(selected), ...(bronchus(selected) ? beyond(selected) : [])] : []),
      marks: selected ? [{ id: selected, colour: CHOSEN, text: view.shape === 'lungs' && byId(selected) ? segmentLabel(selected) : nameOf(selected) }] : [] });
  } else if (tab === 'quiz') {
    const marks = [];
    if (quiz.answered) {
      marks.push({ id: quiz.seg, colour: RIGHT, text: label(quiz.seg) });
      if (quiz.given !== quiz.seg) marks.push({ id: quiz.given, colour: WRONG, text: label(quiz.given) });
    } else if (choice('mode') === 'name') marks.push({ id: quiz.seg, colour: ASKED });
    view.show({ colours: 'plain', marks });
  }
}

/** Explore can show the bronchi or the whole lungs; the quiz always uses the bronchi. */
let shapeCall = 0;
async function setShape() {
  if (!view) return;
  const call = ++shapeCall, want = tab === 'quiz' ? 'bronchi' : choice('shape'), say = text => { $('#shapeproblem').textContent = text; $('#shapeproblem').hidden = !text; };
  say(want === 'lungs' && view.shape !== 'lungs' ? t('Loading the 3D lungs…') : '');
  if (want === 'bronchi') setSide('both');
  try {
    await view.setShape(want);
    if (call !== shapeCall) return; // something else was chosen meanwhile
    say('');
  } catch (e) {
    if (call !== shapeCall) return;
    console.warn(e);
    say(t('The 3D lungs could not be loaded. The bronchi still work.'));
    $('input[name=shape][value=bronchi]').checked = true;
    return;
  }
  $('#shapenote').hidden = $('#seethrough').hidden = $('#sides').hidden = view.shape !== 'lungs';
  setSide();
  $('#view').dataset.shape = $('#explore').dataset.shape = view.shape;
  paint();
}

/** One lung at a time, only while the lungs are shown. With one lung, "Right" and "Left" become its outer and inner side. */
function setSide(side = view.shape === 'lungs' ? choice('side') : 'both') {
  view.setSide(side);
  $('#view').dataset.side = side;
  for (const v of ['right', 'left']) $(`[data-view=${v}]`).textContent = t(side === 'both' ? { right: 'Right', left: 'Left' }[v] : v === side ? 'Outer side' : 'Inner side');
  for (const v of ['above', 'below']) $(`[data-view=${v}]`).hidden = side === 'both';
  $('.views').dataset.side = side; // the outer side comes first
}

/** Things that can be added to the 3D view belong to Explore only; the quiz never shows them.
 * boxes: {'#checkbox': kind}; apply loads and shows them; then runs with the kinds that are on. */
function adding(boxes, name, apply, then) {
  let last = 0;
  const say = text => { $('#shapeproblem').textContent = text; $('#shapeproblem').hidden = !text; };
  return async () => {
    if (!view) return;
    const call = ++last, kinds = tab === 'explore' ? Object.keys(boxes).filter(b => $(b).checked).map(b => boxes[b]) : [];
    try {
      await apply(kinds, () => call === last);
      if (call !== last) return;
      if (kinds.length) say('');
    } catch (e) {
      if (call !== last) return;
      console.warn(e);
      say(t(`The ${name} could not be loaded. Everything else still works.`));
      for (const b in boxes) $(b).checked = false;
      return;
    }
    then(kinds);
  };
}
const setVessels = adding({ '#arteries': 'artery', '#veins': 'vein' }, 'vessels', (...a) => view.setVessels(...a), kinds => {
  $('#view').dataset.vessels = $('#explore').dataset.vessels = kinds.join(' ');
  $('#legend').hidden = !kinds.length;
});
const setOrgans = adding({ '#heart': 'heart', '#great': 'great' }, 'heart', (...a) => view.setOrgans(...a), kinds => {
  $('#view').dataset.organs = kinds.join(' ');
  $('#organnote').hidden = !kinds.includes('heart');
});
const setCut = adding({ '#cutting': 'cut' }, 'CT slices', async (kinds, current) => {
  if (!kinds.length || cut) return;
  $('#shapeproblem').textContent = t('Loading the CT slices… {n}%', { n: 0 });
  $('#shapeproblem').hidden = false;
  const data = await loadCut('cut', { onProgress: f => { if (current()) $('#shapeproblem').textContent = t('Loading the CT slices… {n}%', { n: Math.round(100 * f) }); } });
  if (!current()) return;
  $('#cut').hidden = false; // it needs a size before it can draw
  cut = createCut($('#cut'), { cut: data, onPick: id => (id ? toggle(id) : select(null)), onLevel: y => view.setLevel(y) });
}, kinds => {
  $('#cut').hidden = !kinds.length;
  view.setLevel(kinds.length ? cut.level() : null);
  if (kinds.length) cut.show(selected);
});

function showTab(name) {
  tab = document.body.dataset.tab = name;
  for (const b of document.querySelectorAll('[role=tab]')) b.setAttribute('aria-selected', b.dataset.tab === name);
  $('#explore').hidden = name !== 'explore';
  $('#quiz').hidden = name !== 'quiz';
  $('#progress').hidden = name !== 'progress';
  $('#ct').hidden = name !== 'ct';
  $('#view').hidden = $('aside').hidden = name === 'progress' || name === 'ct';
  $('#tip').hidden = true;
  if (name === 'progress') { showProgress(); confirmedOn(SCANS.test).then(names => { testNames = names; if (tab === 'progress') showProgress(); }); }
  else if (name === 'ct') (ct ??= createCt({ store })).open();
  else if (name === 'quiz' && (!quiz.seg || quiz.answered)) ask();
  else paint();
  if (view) { if (name === 'explore' || name === 'quiz') { setShape(); setVessels(); setOrgans(); } setCut(); }
}

function showUnsaved() {
  const n = store.unsaved;
  $('#unsaved').hidden = !n;
  $('#unsaved').textContent = n ? `${t(n > 1 ? '{n} answers not saved yet.' : '{n} answer not saved yet.', { n })} ${t(online ? 'This browser does not allow saving, for example in a private window. Your results will be lost when you close this page.' : 'Open “Start Trainer” again and keep this page open; they will be saved automatically.')}` : '';
}
setInterval(() => { if (store.unsaved) store.retry(); }, 5000);
addEventListener('beforeunload', e => { if (store.unsaved) e.preventDefault(); });

function onPick(hit) {
  if (tab === 'explore') { // a shared vein: each click goes to the other of its two segments
    if (hit.large) toggle(hit.large);
    else if (hit.kind !== 'trunk') select((hit.vessel && hit.ids.find(id => id !== selected)) || (hit.id ?? null));
    return;
  }
  if (choice('mode') !== 'find' || quiz.answered) return;
  if (hit.kind === 'segment') answer(hit.id);
  else if (hit.kind === 'trunk') $('#feedback').replaceChildren(el('p', { textContent: t('That is part of: {name}. Go further out, to a segmental branch.', { name: t(hit.name) }) }));
  else $('#feedback').replaceChildren(el('p', { textContent: t('No branch there. Rotate or zoom if you need to, then click a segmental branch.') }));
}

function onHover(hit, e) {
  const tip = $('#tip');
  tip.hidden = tab !== 'explore' || !hit || hit.kind === 'none';
  if (tip.hidden) return;
  tip.textContent = hit.vessel && hit.kind === 'segment' ? vesselLabel(hit.ids, hit.vessel) : hit.kind === 'segment' ? (view.shape === 'lungs' ? segmentLabel : label)(hit.id) : t(hit.name);
  const r = $('#view').getBoundingClientRect();
  const x = e.clientX - r.left, y = e.clientY - r.top;
  tip.style.left = `${Math.min(x + 14, r.width - tip.offsetWidth - 6)}px`;
  tip.style.top = `${Math.max(y - 34, 6)}px`;
}

// ---- language: the page loads again in the other one, at the same place
const PLACE = 'mucus-plug-trainer.place';
function languages() {
  $('#language').replaceChildren(...Object.entries(LANGUAGES).map(([code, name]) => {
    const b = el('button', { textContent: code.toUpperCase(), title: name, lang: code, onclick: () => {
      if (code === lang) return;
      try { sessionStorage.setItem(PLACE, JSON.stringify({ tab, selected })); } catch { /* then it starts at the beginning */ }
      setLanguage(code);
    } });
    b.setAttribute('aria-pressed', code === lang);
    b.setAttribute('aria-label', name);
    return b;
  }));
}
function comeBack() {
  try { const place = JSON.parse(sessionStorage.getItem(PLACE) ?? '{}'); sessionStorage.removeItem(PLACE); return place; } catch { return {}; }
}

async function start() {
  for (const b of document.querySelectorAll('[role=tab]')) b.onclick = () => showTab(b.dataset.tab);
  for (const b of document.querySelectorAll('[data-view]')) b.onclick = () => view?.setView(b.dataset.view);
  for (const i of document.querySelectorAll('#quiz input')) i.onchange = ask;
  for (const i of document.querySelectorAll('#shape input[name=shape]')) i.onchange = setShape;
  for (const i of document.querySelectorAll('#shape input[name=side]')) i.onchange = () => setSide();
  $('#arteries').onchange = $('#veins').onchange = setVessels;
  $('#heart').onchange = $('#great').onchange = setOrgans;
  $('#cutting').onchange = setCut;
  $('#seethrough input').oninput = e => view?.setSeeThrough(Number(e.target.value));
  $('#next').onclick = ask;
  if (online) $('footer').append(` ${t('Your quiz answers are saved only in this browser.')}`);
  segmentButtons($('#list'), 'all', toggle, { large: true });
  languages();
  const back = comeBack();
  select(back.selected ?? null);
  try {
    await store.load();
    view = await createScene($('#view'), { onPick, onHover });
    $('#loading').remove();
    view.setSeeThrough(Number($('#seethrough input').value));
    await setShape();
    await setVessels();
    await setOrgans();
    await setCut();
    if (back.tab) showTab(back.tab);
    document.body.dataset.ready = 'true';
  } catch (e) {
    console.error(e);
    $('#loading').textContent = t(online ? 'The trainer could not start: {problem}. Reload the page, and use an up-to-date Chrome or Safari.' : 'The trainer could not start: {problem}. Close this page, open “Start Trainer” again, and use an up-to-date Chrome or Safari.', { problem: e.message });
  }
}
start();
