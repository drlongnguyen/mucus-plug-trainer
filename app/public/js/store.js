import { byId } from './segments.js';
import { usableReading } from './readquiz.js';

// Keeps the quiz history and sends answers to the local server, or to the browser when online.
// Answers that cannot be saved wait here and are sent again later.
export function createStore({ fetch = (...a) => globalThis.fetch(...a), onChange = () => {} } = {}) {
  let queue = [], sending = null;
  const store = {
    history: [],
    skipped: 0,
    get unsaved() { return queue.length; },

    async load() {
      const r = await fetch('/api/answers');
      if (!r.ok) throw new Error(`history could not be read (${r.status})`);
      const { answers, skipped } = await r.json();
      store.history = answers;
      store.skipped = skipped;
    },

    add(answer) {
      store.history.push(answer);
      queue.push(answer);
      return store.retry();
    },

    retry() {
      sending ??= send().finally(() => { sending = null; });
      return sending;
    },
  };

  async function send() {
    while (queue.length) {
      const batch = [...queue];
      try {
        const r = await fetch('/api/answers', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(batch) });
        if (!r.ok) break;
      } catch { break; }
      queue = queue.slice(batch.length);
    }
    onChange();
  }
  return store;
}

const KEY = 'mucus-plug-trainer.answers';
const usable = a => usableReading(a) || Boolean(a && byId(a.seg) && byId(a.given) && ['name', 'find', 'ct-name', 'ct-find'].includes(a.mode) && typeof a.correct === 'boolean');

/** Stands in for the local server when the app is a plain web page: keeps answers in this browser. */
export function browserFetch(storage) {
  function read() {
    let text = null;
    try { text = storage.getItem(KEY); } catch { /* storage is blocked: start empty */ }
    if (text === null) return { answers: [], skipped: 0 };
    try {
      const all = JSON.parse(text), answers = all.filter(usable);
      return { answers, skipped: all.length - answers.length };
    } catch { return { answers: [], skipped: 1 }; }
  }
  return async (url, options) => {
    if (options?.method !== 'POST') return Response.json(read());
    const { answers } = read(), known = new Set(answers.map(a => a.id));
    const fresh = JSON.parse(options.body).filter(a => !known.has(a.id));
    storage.setItem(KEY, JSON.stringify([...answers, ...fresh])); // throws when full or blocked: stays unsaved
    return Response.json({ saved: fresh.length });
  };
}
