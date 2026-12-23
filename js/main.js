import { SEGMENTS, LOBES, TEXT_CHECKED, beyond, branches, bronchus, byId, label, segmentId, segmentLabel, siblings, vesselLabel, wayBack } from './segments.js';
import { pickNext, makeAnswer, stats } from './quiz.js';
import { createStore, browserFetch } from './store.js';
import { createScene } from './scene.js';
import { createCut } from './cutview.js';
import { createCt, SCANS } from './ct.js';
import { ctStats } from './ctquiz.js';
import { $, el, segmentButtons } from './dom.js';

const ASKED = '#ffd65c', RIGHT = '#6fd08c', WRONG = '#f07f78', CHOSEN = '#ffffff';

let tab = 'explore', selected = null, view = null, ct = null, cut = null;
const quiz = { seg: null, answered: false };
// On this Mac a small local program saves answers to a file. Online there is none, so the browser keeps them.
const online = !['127.0.0.1', 'localhost'].includes(location.hostname);
const store = createStore({ onChange: showUnsaved, ...(online && { fetch: browserFetch({
  getItem: k => localStorage.getItem(k), setItem: (k, v) => localStorage.setItem(k, v) }) }) });
const choice = name => $(`input[name=${name}]:checked`).value;

// ---- Explore. `selected` is a segment (RB4) or a large bronchus (middle_lobe).
const nameOf = id => bronchus(id)?.name ?? label(id);
const toggle = id => select(id === selected ? null : id);
const links = (id, ids, text) => el('dd', { id, className: 'near' }, ...ids.map(n => el('button', { textContent: text(n), onclick: () => select(n) })));
const row = (title, text) => (text ? [el('dt', { textContent: title }), el('dd', { textContent: text })] : []);
const arises = (from, how) => (from ? [el('dt', { textContent: 'Arises from' }), el('dd', { id: 'from', className: 'near' }, el('button', { textContent: nameOf(from), onclick: () => select(from) }), how ? el('span', { textContent: how }) : '')] : []);
const footnotes = (title, sources) => [el('p', { className: 'check' }, `${title}: `, ...sources.flatMap((x, i) => [i ? '; ' : '', el('a', { href: x.url, target: '_blank', rel: 'noopener', textContent: x.text })]), '.'),
  el('p', { className: 'check', textContent: TEXT_CHECKED ? `Text checked by ${TEXT_CHECKED}.` : 'Draft text, not yet checked by a radiologist.' })];

function select(id) {
  selected = id;
  const side = id && (bronchus(id) ?? byId(id)).side;
  if (id && view && view.side !== 'both' && view.side !== side) { $(`input[name=side][value=${side || 'both'}]`).checked = true; setSide(); }
  for (const b of $('#list').querySelectorAll('button')) b.setAttribute('aria-pressed', b.dataset.id === id);
  if (!id) {
    $('#card').replaceChildren(el('p', { className: 'hint', textContent: 'Click a branch or a lung segment, or choose one below. Drag to rotate, scroll to zoom. Click the background, or the same branch again, to see everything in colour.' }),
      el('p', { className: 'check', textContent: 'This trainer uses the score with 18 segments: on the left, S1 and S2 count as one (S1+2), and so do S7 and S8 (S7+8). Some published scores count 20.' }));
  } else if (bronchus(id)) {
    const b = bronchus(id), all = beyond(id).filter(byId).map(segmentId);
    const lobe = LOBES.find(l => l.id === b.lobe)?.name;
    $('#card').replaceChildren(
      el('h2', {}, el('b', { textContent: b.name })),
      el('p', { className: 'supplies', textContent: `${lobe ? `${lobe}. ` : ''}Supplies ${id === 'trachea' ? 'both lungs' : all.length > 9 ? 'the whole right lung' : id === 'left_main' ? 'the whole left lung' : all.join(', ')}.` }),
      el('dl', {}, ...arises(b.from),
        el('dt', { textContent: 'Divides into' }), links('into', branches(id), nameOf),
        ...row('How it runs', b.course), ...row('On horizontal CT slices', b.ct), ...row('Usual size', b.size), ...row('If it is blocked', b.blocked),
        ...row('Common variants', b.variants), ...row('About this 3D model', b.model)),
      ...footnotes('Sources', b.sources));
  } else {
    const s = byId(id);
    const family = siblings(id);
    $('#card').replaceChildren(
      el('h2', {}, el('b', { textContent: s.id }), ` ${s.name}`),
      el('p', { className: 'supplies', textContent: `Bronchus ${s.id} supplies segment ${segmentId(s.id)}.` }),
      el('dl', {},
        el('dt', { textContent: 'Lobe' }), el('dd', { textContent: LOBES.find(l => l.id === s.lobe).name }),
        ...arises(s.from, s.how),
        el('dt', { textContent: 'Sibling bronchi (same parent)' }),
        family.length ? links('siblings', family, label) : el('dd', { id: 'siblings', textContent: 'None. It arises on its own.' }),
        el('dt', { textContent: 'Neighbouring segments (some lie across a fissure)' }),
        links('neighbours', [...s.neighbours, ...s.mayTouch], n => segmentLabel(n) + (s.mayTouch.includes(n) ? ' (contact varies)' : '')),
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
    ? ['Which segment does the ', el('mark', { textContent: 'yellow branch' }), ' supply?']
    : ['Click the bronchus of ', el('strong', { textContent: label(quiz.seg) }), '.']));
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
    ? el('p', { className: 'right', textContent: `Right: ${label(a.seg)}.` })
    : el('p', { className: 'wrong', textContent: choice('mode') === 'name'
      ? `Not quite. The branch is ${label(a.seg)}; you chose ${label(given)}. Both are shown on the tree.`
      : `Not quite. You clicked ${label(given)}. ${label(a.seg)} is shown in green.` }));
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
  const box = $('#progress');
  const notes = store.skipped
    ? [el('p', { className: 'note', textContent: `${store.skipped} damaged line${store.skipped > 1 ? 's' : ''} in the progress file could not be read. The other answers are kept.` })] : [];
  if (!store.history.length) {
    box.replaceChildren(el('h2', { textContent: 'Progress' }), ...notes, el('p', { textContent: 'No answers yet. Start a quiz and your results will appear here.' }));
    return;
  }
  const anyWeak = Object.values(perSegment).some(s => s.name.weak || s.find.weak);
  const bar = el('div', { className: 'bar' }, el('i'), el('u'));
  bar.firstChild.style.width = `${last40.pct ?? 0}%`;
  const cell = c => el('td', { className: c.weak ? 'weak' : '' },
    c.n ? `${c.correct}/${c.n}` : 'not tried');
  box.replaceChildren(
    el('h2', { textContent: 'Stage 1: last 40 questions' }), ...notes,
    el('p', { className: 'score' }, el('b', { textContent: last40.pct === null ? 'No result yet' : `${last40.pct}%` }),
      ` ${last40.correct} of ${last40.n} right. Target: 90% over 40 questions.`),
    bar,
    el('p', { textContent: ready ? 'Target reached. You are ready for stage 2, tracing airways on CT.'
      : last40.n < 40 ? `${40 - last40.n} more question${last40.n === 39 ? '' : 's'} with “All 18” to complete the set.` : `Keep going.${anyWeak ? ' The segments marked below need the most practice.' : ''}` }),
    el('p', { className: 'note', textContent: 'Only questions with “All 18” count here. Segments you get wrong are asked more often, so this result is a little harder than a random test.' }),
    el('h2', { textContent: 'By segment, all answers' }),
    el('table', {},
      el('thead', {}, el('tr', {}, ...['Segment', 'Name the branch', 'Find the branch'].map(t => el('th', { textContent: t })))),
      el('tbody', {}, ...SEGMENTS.map(s => el('tr', {}, el('th', { scope: 'row' }, el('b', { textContent: s.id }), ` ${s.name}`),
        cell(perSegment[s.id].name), cell(perSegment[s.id].find))))),
    el('h2', { textContent: 'Stage 2: found on the test CT' }),
    ...(onCt.of ? [el('p', { className: 'score' }, el('b', { textContent: `${onCt.count} of ${onCt.of}` }), ` segments found without labels.${onCt.ready ? (onCt.of === SEGMENTS.length ? ' Target reached.' : ' All that can be tested on this scan.') : ''}`),
      ...(onCt.of < SEGMENTS.length ? [el('p', { className: 'note', textContent: `${SEGMENTS.map(s => s.id).filter(id => !(id in onCt.located)).join(', ')} are not tested, because their names are in doubt on this scan.` })] : []),
      el('p', { className: 'chips' }, ...Object.entries(onCt.located).map(([id, ok]) => el('span', { className: { true: 'right', false: 'wrong' }[ok] ?? '', textContent: id })))]
      : [el('p', { textContent: testNames ? 'Locked until a radiologist has checked the airway names on the test scan.' : 'The test scan is not available here.' })]));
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
  say(want === 'lungs' && view.shape !== 'lungs' ? 'Loading the 3D lungs…' : '');
  if (want === 'bronchi') setSide('both');
  try {
    await view.setShape(want);
    if (call !== shapeCall) return; // something else was chosen meanwhile
    say('');
  } catch (e) {
    if (call !== shapeCall) return;
    console.warn(e);
    say('The 3D lungs could not be loaded. The bronchi still work.');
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
  for (const v of ['right', 'left']) $(`[data-view=${v}]`).textContent = side === 'both' ? { right: 'Right', left: 'Left' }[v] : v === side ? 'Outer side' : 'Inner side';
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
      say(`The ${name} could not be loaded. Everything else still works.`);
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
const setCut = adding({ '#cutting': 'cut' }, 'horizontal cut', async (kinds, current) => {
  if (!kinds.length || cut) return;
  $('#shapeproblem').textContent = 'Loading the horizontal cut…';
  $('#shapeproblem').hidden = false;
  const parts = await view.parts();
  if (!current()) return;
  $('#cut').hidden = false; // it needs a size before it can draw
  cut = createCut($('#cut'), { parts, onPick: id => (id ? toggle(id) : select(null)), onLevel: y => view.setLevel(y) });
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
  $('#unsaved').textContent = n ? `${n} answer${n > 1 ? 's' : ''} not saved yet. ${online ? 'This browser does not allow saving, for example in a private window. Your results will be lost when you close this page.' : 'Open “Start Trainer” again and keep this page open; they will be saved automatically.'}` : '';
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
  else if (hit.kind === 'trunk') $('#feedback').replaceChildren(el('p', { textContent: `That is part of: ${hit.name}. Go further out, to a segmental branch.` }));
  else $('#feedback').replaceChildren(el('p', { textContent: 'No branch there. Rotate or zoom if you need to, then click a segmental branch.' }));
}

function onHover(hit, e) {
  const tip = $('#tip');
  tip.hidden = tab !== 'explore' || !hit || hit.kind === 'none';
  if (tip.hidden) return;
  tip.textContent = hit.vessel && hit.kind === 'segment' ? vesselLabel(hit.ids, hit.vessel) : hit.kind === 'segment' ? (view.shape === 'lungs' ? segmentLabel : label)(hit.id) : hit.name;
  const r = $('#view').getBoundingClientRect();
  const x = e.clientX - r.left, y = e.clientY - r.top;
  tip.style.left = `${Math.min(x + 14, r.width - tip.offsetWidth - 6)}px`;
  tip.style.top = `${Math.max(y - 34, 6)}px`;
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
  if (online) $('footer').append(' Your quiz answers are saved only in this browser.');
  segmentButtons($('#list'), 'all', toggle, { large: true });
  select(null);
  try {
    await store.load();
    view = await createScene($('#view'), { onPick, onHover });
    $('#loading').remove();
    view.setSeeThrough(Number($('#seethrough input').value));
    await setShape();
    await setVessels();
    await setOrgans();
    await setCut();
    document.body.dataset.ready = 'true';
  } catch (e) {
    console.error(e);
    $('#loading').textContent = `The trainer could not start: ${e.message}. ${online ? 'Reload the page' : 'Close this page, open “Start Trainer” again'}, and use an up-to-date Chrome or Safari.`;
  }
}
start();
