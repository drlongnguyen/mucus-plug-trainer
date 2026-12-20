import test from 'node:test';
import assert from 'node:assert/strict';
import { createStore, browserFetch } from '../public/js/store.js';

// A stand-in server that can be switched off, like closing the Terminal window.
function server() {
  const s = { up: true, saved: [], skipped: 0, async fetch(url, o) {
    if (!s.up) throw new TypeError('Failed to fetch');
    if (o?.method === 'POST') { const x = JSON.parse(o.body); s.saved.push(...x); return Response.json({ saved: x.length }); }
    return Response.json({ answers: [...s.saved], skipped: s.skipped });
  } };
  return s;
}
const make = s => createStore({ fetch: (...a) => s.fetch(...a) });

test('loads the saved history and the number of damaged lines', async () => {
  const s = server(); s.saved.push({ id: 'a' }); s.skipped = 2;
  const st = make(s); await st.load();
  assert.deepEqual([st.history, st.skipped], [[{ id: 'a' }], 2]);
});

test('an answer is saved and counts at once', async () => {
  const s = server(), st = make(s); await st.load();
  await st.add({ id: 'b' });
  assert.deepEqual([s.saved.length, st.history.length, st.unsaved], [1, 1, 0]);
});

test('answers wait while the server is off and are all sent when it is back', async () => {
  const s = server(), st = make(s); await st.load();
  s.up = false;
  await st.add({ id: 'c' }); await st.add({ id: 'd' });
  assert.deepEqual([st.unsaved, st.history.length], [2, 2]);
  s.up = true;
  await st.retry();
  assert.deepEqual([st.unsaved, s.saved.map(x => x.id)], [0, ['c', 'd']]);
});

test('a refused save also counts as unsaved', async () => {
  const st = createStore({ fetch: async (u, o) => o ? new Response('{}', { status: 500 }) : Response.json({ answers: [], skipped: 0 }) });
  await st.load(); await st.add({ id: 'e' });
  assert.equal(st.unsaved, 1);
});

test('an answer given while another is being sent is not lost', async () => {
  const s = server(), st = make(s); await st.load();
  await Promise.all([st.add({ id: 'f' }), st.add({ id: 'g' })]);
  await st.retry();
  assert.deepEqual([st.unsaved, s.saved.map(x => x.id).sort()], [0, ['f', 'g']]);
});

// ---- online version: answers live in the visitor's browser
const memory = (start = {}) => ({ data: { ...start }, getItem(k) { return this.data[k] ?? null; }, setItem(k, v) { this.data[k] = v; } });
const answer = id => ({ id, t: '2026-12-20T10:00:00Z', mode: 'name', seg: 'RB1', given: 'RB1', correct: true, scope: 'all' });

test('online, answers are still there after the page is reopened', async () => {
  const box = memory();
  const first = createStore({ fetch: browserFetch(box) }); await first.load();
  await first.add(answer('a')); await first.add(answer('b'));
  const again = createStore({ fetch: browserFetch(box) }); await again.load();
  assert.deepEqual([again.history.map(x => x.id), first.unsaved], [['a', 'b'], 0]);
});

test('online, damaged saved data does not stop the app', async () => {
  for (const bad of ['{cut off', '5', 'null', '[{"seg":"RB99"}]']) {
    const st = createStore({ fetch: browserFetch(memory({ 'mucus-plug-trainer.answers': bad })) });
    await st.load();
    assert.deepEqual([st.history, st.skipped], [[], 1], bad);
  }
});

test('online, a browser that refuses to save shows answers as unsaved', async () => {
  const box = { getItem() { throw new Error('blocked'); }, setItem() { throw new Error('blocked'); } };
  const st = createStore({ fetch: browserFetch(box) }); await st.load(); await st.add(answer('a'));
  assert.deepEqual([st.history.length, st.unsaved], [1, 1]);
});
