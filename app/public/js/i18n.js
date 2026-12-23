// Languages. The English text itself is the key; vi.js holds the Vietnamese for each one. A change of language loads the page again.
export const LANGUAGES = { en: 'English', vi: 'Tiếng Việt' };
const KEY = 'mucus-plug-trainer.language', known = code => (code in LANGUAGES ? code : null);

/** ?lang=vi in the address, then the last choice, then the language of the browser. */
export function choose({ search = '', saved = null, browser = '' } = {}) {
  return known(new URLSearchParams(search).get('lang')) ?? known(saved) ?? known(browser.slice(0, 2)) ?? 'en';
}
const read = () => { try { return localStorage.getItem(KEY); } catch { return null; } };
export const lang = typeof document === 'undefined' ? 'en' : choose({ search: location.search, saved: read(), browser: navigator.language });
const words = lang === 'vi' ? (await import('./vi.js')).VI : null;

/** Texts that were shown but have no translation; the tests look here. */
export const missing = new Set();
const find = text => {
  if (!words || !text) return text;
  if (!(text in words)) missing.add(text);
  return words[text] ?? text;
};
/** The text in the chosen language. {name} is filled in from `values`. */
export const t = (text, values = {}) => find(text).replace(/\{(\w+)\}/g, (all, k) => values[k] ?? all);
/** The same with page elements in the gaps: a list for append(). */
export const phrase = (text, nodes) => find(text).split(/(\{\w+\})/).filter(Boolean).map(p => nodes[p.slice(1, -1)] ?? p);

/** Translate what stands in index.html. */
export function translatePage(root = document.documentElement) {
  root.lang = lang;
  if (!words) return;
  const walk = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, { acceptNode: n => (/\p{L}/u.test(n.data) && !n.parentElement.closest('script, style, [translate=no]') ? NodeFilter.FILTER_ACCEPT : NodeFilter.FILTER_SKIP) });
  for (let n; (n = walk.nextNode());) n.data = n.data.replace(n.data.trim(), t(n.data.trim().replace(/\s+/g, ' ')));
  for (const a of ['title', 'aria-label', 'placeholder']) for (const n of root.querySelectorAll(`[${a}]`)) n.setAttribute(a, t(n.getAttribute(a)));
}

export function setLanguage(code) {
  try { localStorage.setItem(KEY, code); } catch { /* private window: the address keeps it */ }
  const to = new URL(location.href);
  to.searchParams.delete('lang');
  if (read() !== code) to.searchParams.set('lang', code);
  if (to.href === location.href) location.reload(); else location.href = to;
}
