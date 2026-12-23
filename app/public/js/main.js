import { SEGMENTS, label } from './segments.js';
import { groupOf, inShape, nameOf, related, segmentsOf, sideOf } from './anatomy.js';
import { cardOf, drawList } from './cards.js';
import { pickNext, makeAnswer, stats } from './quiz.js';
import { createStore, browserFetch } from './store.js';
import { createScene } from './scene.js';
import { loadCut } from './cutdata.js';
import { createCut } from './cutview.js';
import { createCt, SCANS } from './ct.js';
import { ctStats } from './ctquiz.js';
import { CASES, readingStats } from './readquiz.js';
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

// ---- Explore. `selected` is one part, see anatomy.js: a bronchus (RB4, middle_lobe), lung, lobe or lung segment (RS4), vessel, or part of the heart.
const toggle = id => select(id === selected ? null : id);
const SWITCH = { artery: '#arteries', vein: '#veins', heart: '#heart', great: '#great' };

function select(id) {
  selected = id;
  reveal(id);
  const side = id && sideOf(id);
  if (id && view && view.side !== 'both' && view.side !== side && !['heart', 'great'].includes(groupOf(id))) { $(`input[name=side][value=${side || 'both'}]`).checked = true; setSide(); }
  const card = $('#card');
  card.replaceChildren(...cardOf(id, select));
  if (id && card.getBoundingClientRect().top < Math.max($('aside').getBoundingClientRect().top, 0)) card.scrollIntoView(); // chosen further down in the list
  press();
  paint();
}

/** A bronchus is shown with the bronchi, a lung segment with the lungs; a vessel or a part of the heart is switched on. */
function reveal(id) {
  const g = id && groupOf(id), shape = { bronchus: 'bronchi', segment: 'lungs', lobe: 'lungs', lung: 'lungs' }[g];
  if (shape && choice('shape') !== shape) { $(`input[name=shape][value=${shape}]`).checked = true; setShape(); }
  if (SWITCH[g] && !$(SWITCH[g]).checked) { $(SWITCH[g]).checked = true; (g === 'artery' || g === 'vein' ? setVessels : setOrgans)(); }
}

const press = () => { for (const b of $('#list').querySelectorAll('button')) b.setAttribute('aria-pressed', b.dataset.id === selected); };
function list() {
  drawList($('#list'), { shape: view?.shape ?? 'bronchi', kinds: Object.keys(SWITCH).filter(k => $(SWITCH[k]).checked) }, toggle);
  press();
}
/** What was chosen is no longer shown: go to the segment it belongs to, or to nothing. */
function follow() {
  if (tab !== 'explore') return;
  const g = selected && groupOf(selected), hidden = SWITCH[g] && !$(SWITCH[g]).checked, own = hidden && segmentsOf(selected);
  const now = inShape(hidden ? (own.length === 1 ? own[0] : null) : selected, view.shape);
  list();
  if (now !== selected) select(now);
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
  const cases = readingStats(store.history);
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
      : [el('p', { textContent: t(testNames ? 'Locked until a radiologist has checked the airway names on the test scan.' : 'The test scan is not available here.') })]),
    title('Reading cases: mucus plugs, first reading'),
    ...(cases.read ? [el('p', { className: 'score' }, el('b', { textContent: t('{n} of {all}', { n: cases.read, all: CASES.length }) }), ` ${t('cases read.')}`),
      el('p', { textContent: t('Plugs found: {found} of {of}. Marks that are not in the key: {extra}. Cases without a mistake: {clean}.', cases) }),
      el('p', { className: 'chips', id: 'casechips' }, ...CASES.map((id, i) => { const a = cases.first.get(id); return el('span', { className: !a ? '' : a.found === a.of && !a.extra ? 'right' : 'wrong', textContent: String(i + 1), title: a ? t('Read: {found} of {of} plugs found', a) : t('not tried') }); }))]
      : [el('p', { textContent: t('No case read yet. Open CT, then “Reading cases”.') })]));
}

// ---- shared
function paint() {
  if (!view) return;
  if (tab === 'explore') cut?.show(selected);
  if (tab === 'explore') {
    view.show({ colours: 'lobe', fade: Boolean(selected), keep: selected ? related(selected) : new Set(), marks: selected ? [{ id: selected, colour: CHOSEN, text: nameOf(selected) }] : [] });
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
    follow();
    return;
  }
  $('#shapenote').hidden = $('#seethrough').hidden = $('#sides').hidden = view.shape !== 'lungs';
  setSide();
  $('#view').dataset.shape = $('#explore').dataset.shape = view.shape;
  follow();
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
      kinds.length = 0;
    }
    then(kinds);
  };
}
const setVessels = adding({ '#arteries': 'artery', '#veins': 'vein' }, 'vessels', (...a) => view.setVessels(...a), kinds => {
  $('#view').dataset.vessels = $('#explore').dataset.vessels = kinds.join(' ');
  $('#legend').hidden = !kinds.length;
  follow();
});
const setOrgans = adding({ '#heart': 'heart', '#great': 'great' }, 'heart', (...a) => view.setOrgans(...a), kinds => {
  $('#view').dataset.organs = kinds.join(' ');
  $('#organnote').hidden = !kinds.includes('heart');
  follow();
});
const setCut = adding({ '#cutting': 'cut' }, 'CT slices', async (kinds, current) => {
  if (!kinds.length || cut) return;
  $('#shapeproblem').textContent = t('Loading the CT slices… {n}%', { n: 0 });
  $('#shapeproblem').hidden = false;
  const data = await loadCut('cut', { onProgress: f => { if (current()) $('#shapeproblem').textContent = t('Loading the CT slices… {n}%', { n: Math.round(100 * f) }); } });
  if (!current()) return;
  $('#cut').hidden = false; // it needs a size before it can draw
  cut = createCut($('#cut'), { cut: data, onPick: id => (id ? toggle(inShape(id, view.shape)) : select(null)), onLevel: y => view.setLevel(y) });
}, kinds => {
  if (!cut) return;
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
  if (tab === 'explore') {
    const id = hit.key && inShape(hit.key, view.shape);
    if (id || !hit.key) toggle(id ?? null); // the trachea belongs to no lung
    return;
  }
  if (choice('mode') !== 'find' || quiz.answered) return;
  if (hit.kind === 'segment') answer(hit.id);
  else if (hit.kind === 'trunk') $('#feedback').replaceChildren(el('p', { textContent: t('That is part of: {name}. Go further out, to a segmental branch.', { name: nameOf(hit.key) }) }));
  else $('#feedback').replaceChildren(el('p', { textContent: t('No branch there. Rotate or zoom if you need to, then click a segmental branch.') }));
}

function onHover(hit, e) {
  const tip = $('#tip');
  tip.hidden = tab !== 'explore' || !hit || hit.kind === 'none';
  if (tip.hidden) return;
  tip.textContent = nameOf(hit.key);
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
  $('#showcredits').onclick = () => $('#credits').showModal();
  $('#creditsclose').onclick = () => $('#credits').close();
  $('#credits').onclick = e => { if (e.target === e.currentTarget) e.currentTarget.close(); }; // beside the box
  if (online) $('footer').append(` ${t('Your quiz answers are saved only in this browser.')}`);
  languages();
  const back = comeBack();
  select(groupOf(back.selected) ? back.selected : null);
  list();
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
