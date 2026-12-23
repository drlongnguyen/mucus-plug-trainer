// Every text the app can show, gathered from the page, the code and the data. Used by i18n.test.mjs.
import { readFileSync, readdirSync } from 'node:fs';
import { BRONCHI, LOBES, ORGAN_NAMES, SEGMENTS, STEM_NAMES } from '../public/js/segments.js';
import { LISTS, card } from '../public/js/anatomy.js';

const at = path => new URL(`../public/${path}`, import.meta.url), read = path => readFileSync(at(path), 'utf8');

export function texts() {
  const all = new Map(), add = (text, where) => { if (text && /[a-z]/i.test(text)) all.set(text, where); };
  // the page
  const html = read('index.html').replace(/<head>[\s\S]*<\/head>|<!--[\s\S]*?-->/g, '').replace(/<a [^>]*translate="no"[^>]*>[^<]*<\/a>/g, '');
  for (const m of html.matchAll(/>([^<]+)</g)) add(m[1].trim().replace(/\s+/g, ' ').replaceAll('&amp;', '&'), 'index.html');
  for (const m of html.matchAll(/ (?:title|aria-label|placeholder)="([^"]+)"/g)) add(m[1], 'index.html');
  add('Mucus Plug Trainer', 'index.html');
  // the code: every quoted text inside t(...) and phrase(...)
  for (const f of readdirSync(at('js')).filter(f => !['vi.js', 'vi-anatomy.js', 'i18n.js'].includes(f))) {
    const code = read(`js/${f}`);
    for (const m of code.matchAll(/\b(?:t|phrase|title|row|footnotes)\(/g)) {
      let depth = 1, i = m.index + m[0].length, quote = null, text = '';
      const start = i;
      for (; depth && i < code.length; i++) {
        const c = code[i];
        if (quote) { if (c === '\\') { text += code[++i]; } else if (c === quote) { if (/[a-z]{2}/i.test(text) && /[A-Z {(]/.test(text) && !/^#|_/.test(text)) add(text, `${f}:${start}`); quote = null; } else text += c; } else if (c === "'") { quote = c; text = ''; } else if (c === '(') depth++; else if (c === ')') depth--;
      }
    }
  }
  // put together from pieces
  for (const x of ['vessels', 'heart', 'CT slices']) add(`The ${x} could not be loaded. Everything else still works.`, 'main.js');
  for (const x of ['Axial', 'Coronal', 'Sagittal']) [x, `${x} slice. Arrow keys scroll.`, `${x} slice number`].forEach(y => add(y, 'ctview.js'));
  for (const x of ['1 to 2', '3 or more', 'or', 'found', 'missed']) add(x, 'reading.js');
  for (const x of ['Top', 'Base', 'Front', 'Back', 'Right', 'Left']) add(x, 'volume.js');
  for (const x of ['Segment', 'practise', 'right', 'wrong', 'not sure', 'should be']) add(x, 'main.js, ct.js');
  // the data
  for (const s of SEGMENTS) [s.name, s.how, s.variants, s.model, ...s.sources.map(x => x.text)].forEach(x => add(x, s.id));
  for (const b of BRONCHI) [b.name, b.course, b.ct, b.size, b.blocked, b.variants, b.model, ...b.sources.map(x => x.text)].forEach(x => add(x, b.id));
  for (const l of LOBES) add(l.name, l.id);
  for (const n of [...Object.values(ORGAN_NAMES), ...Object.values(STEM_NAMES)]) add(n, 'names');
  const say = (x, where) => { if (typeof x === 'string') add(x, where); else if (x?.t) add(x.t, where); else if (Array.isArray(x)) { add(x[0], where); Object.values(x[1]).forEach(v => v.t && add(v.t, where)); } };
  for (const id of Object.values(LISTS).flat()) {
    const c = card(id);
    [c.name, c.lead, ...c.sources.map(s => s.text)].forEach(x => say(x, id));
    for (const [title, x] of c.rows) { add(title, id); say(x, id); }
  }
  for (const m of read('js/cutview.js').matchAll(/(?:HEART|LUNG_VESSELS) = '([^']+)'|note: '([^']+)'/g)) add(m[1] ?? m[2], 'cutview.js');
  const cut = JSON.parse(read('cut/meta.json'));
  for (const p of cut.parts) add(p.name, 'cut');
  add(cut.remark, 'cut');
  for (const scan of ['aeropath-4', 'aeropath-7']) try { for (const q of JSON.parse(read(`scans/${scan}/meta.json`)).trunks) add(q.label, scan); } catch { /* the scans are not in the public repository */ }
  return all;
}
