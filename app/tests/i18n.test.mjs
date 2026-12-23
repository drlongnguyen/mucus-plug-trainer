import test from 'node:test';
import assert from 'node:assert/strict';
import { choose, phrase, t } from '../public/js/i18n.js';
import { VI } from '../public/js/vi.js';
import { texts } from './texts.mjs';

const gaps = s => [...s.matchAll(/\{\w+\}/g)].map(m => m[0]).sort();
const codes = s => [...new Set([...s.matchAll(/\b[RL][BSA]\d+(?:\+\d+)?|\bA\d+\b/g)].map(m => m[0]))].sort(); // a name may be repeated instead of “it”
const numbers = s => [...s.replace(/\{\w+\}/g, '').replace(/\b[RL]?[BSA]\d+(?:\+\d+)?/g, '').replace(/(\d)[.,](\d{3})\b/g, '$1$2').replace(/(\d),(\d)/g, '$1.$2').matchAll(/\d+(?:\.\d+)?/g)].map(m => m[0]).sort();

test('every text of the app has a Vietnamese version, and no translation is left over', () => {
  const all = texts();
  assert.deepEqual([...all].filter(([x]) => !(x in VI)).map(([x, where]) => `${where}: ${x}`), []);
  assert.deepEqual(Object.keys(VI).filter(x => !all.has(x) && !/rib \d+$|^Vertebra|kidney/.test(x)), []);
});

test('gaps, segment names and numbers are the same in both languages', () => {
  for (const [en, vi] of Object.entries(VI)) {
    assert.deepEqual(gaps(vi), gaps(en), en);
    assert.deepEqual(codes(vi), codes(en), en);
    assert.deepEqual(numbers(vi), numbers(en), en);
  }
});

test('the language comes from the address, then the last choice, then the browser', () => {
  assert.equal(choose({ search: '?lang=vi', saved: 'en', browser: 'en-US' }), 'vi');
  assert.equal(choose({ saved: 'en', browser: 'vi-VN' }), 'en');
  assert.equal(choose({ browser: 'vi-VN' }), 'vi');
  assert.equal(choose({ search: '?lang=xx', browser: 'fr' }), 'en');
});

test('gaps are filled with words or with page elements', () => {
  assert.equal(t('{n} of {all}', { n: 3, all: 18 }), '3 of 18');
  assert.deepEqual(phrase('Click the bronchus of {name}.', { name: { a: 1 } }), ['Click the bronchus of ', { a: 1 }, '.']);
});
