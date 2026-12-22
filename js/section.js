// Horizontal cuts through closed surfaces: which outlines does a mesh show at a given height?

/** Prepare meshes for cutting, as one body: parts = [{positions, index}]. Our files store a corner once per side of a sharp edge, and
 * neighbouring parts each have their own; here they are joined again, so that the outlines close.
 * Every part is closed by a lid where the next one begins. A lid is not a wall: when several parts are joined, lids are left out. */
export function join(parts) {
  const ids = new Map(), points = [], faces = [], part = [], lids = [];
  let low = Infinity, high = -Infinity;
  parts.forEach(({ positions, index }, n) => {
    const to = new Uint32Array(positions.length / 3);
    for (let i = 0; i < to.length; i++) {
      const x = positions[3 * i], y = positions[3 * i + 1], z = positions[3 * i + 2], key = `${x},${y},${z}`;
      let id = ids.get(key);
      if (id === undefined) { ids.set(key, id = ids.size); points.push(x, y, z); low = Math.min(low, y); high = Math.max(high, y); }
      to[i] = id;
    }
    const end = parts.length > 1 ? skin(index, to.length) : index.length;
    for (let i = end; i < index.length; i += 3) if (index[i + 2] !== index[i - 1] || i === end) lids.push([...positions.subarray(3 * index[i + 2], 3 * index[i + 2] + 3)]);
    for (let i = 0; i < end; i += 3) { faces.push(to[index[i]], to[index[i + 1]], to[index[i + 2]]); part.push(n); }
  });
  return { points: new Float64Array(points), faces: new Uint32Array(faces), part, low, high, lids };
}

/** Where do the lids begin? app/tools/blend.py writes them last: each is a fan around a point of its own, and these points are the last ones. */
function skin(index, count) {
  let end = index.length;
  for (let middle = count - 1; ; middle--) {
    let i = end;
    while (i > 0 && index[i - 1] === middle) i -= 3;
    if (end - i < 9 || index[i] !== index[end - 2]) return end; // no closed fan
    end = i;
  }
}

/** Outlines at height y, each a list of [x, z, number of the part that this piece belongs to]. All outer outlines run the same way round,
 * holes the other way, so that overlapping bodies fill as one with the "nonzero" rule. A tube that is open at an end gives an open line. */
export function cut({ points, faces, part, low, high }, y) {
  if (y <= low || y >= high) return [];
  const count = points.length / 3, up = p => points[3 * p + 1] >= y;
  const key = (a, b) => (a < b ? a * count + b : b * count + a);
  const from = new Map(), out = []; // edge where the outline enters a triangle -> where it leaves; now and then two bodies touch in one edge
  for (let i = 0; i < faces.length; i += 3) {
    const a = faces[i], b = faces[i + 1], c = faces[i + 2], A = up(a), B = up(b), C = up(c);
    if (A === B && B === C) continue;
    let enter, leave;
    for (const [p, q, P, Q] of [[a, b, A, B], [b, c, B, C], [c, a, C, A]]) if (P !== Q) { if (P) enter = [p, q]; else leave = [p, q]; }
    const k = key(...enter), step = { next: key(...leave), at: enter, part: part[i / 3] };
    if (from.has(k)) from.get(k).push(step); else from.set(k, [step]);
  }
  const point = ([p, q]) => {
    const t = (y - points[3 * p + 1]) / (points[3 * q + 1] - points[3 * p + 1]);
    return [points[3 * p] + t * (points[3 * q] - points[3 * p]), points[3 * p + 2] + t * (points[3 * q + 2] - points[3 * p + 2])];
  };
  const reached = new Set([...from.values()].flat().map(s => s.next));
  const walk = start => {
    const line = [];
    let k = start;
    do {
      const s = from.get(k)?.pop();
      if (!s) break;
      line.push([...point(s.at), s.part]);
      k = s.next;
    } while (k !== start);
    line.closed = k === start;
    if (line.length > 2) out.push(line);
  };
  for (const k of [...from.keys()]) if (!reached.has(k)) walk(k); // open lines first, from their beginning
  for (const k of from.keys()) while (from.get(k).length) walk(k);
  return link(out);
}

const CRACK = 2.5; // mm
/** Where three parts meet, the skin has fine cracks: open lines that end beside the beginning of another belong together. */
function link(lines) {
  const open = lines.filter(l => !l.closed), done = lines.filter(l => l.closed), gap = (a, b) => Math.hypot(a.at(-1)[0] - b[0][0], a.at(-1)[1] - b[0][1]);
  while (open.length) {
    const line = open.pop();
    for (;;) {
      const next = open.reduce((a, b) => (gap(line, b) < gap(line, a ?? line) ? b : a), null);
      if (!next || gap(line, next) > CRACK) break;
      open.splice(open.indexOf(next), 1);
      line.push(...next);
    }
    line.closed = gap(line, line) <= CRACK;
    done.push(line);
  }
  return done;
}

/** Share one outline among its parts: first the part with the longest piece of it, with the whole outline, then each other piece, closed by a
 * straight line. Drawn in this order, every part covers its own side. */
export function divide(line) {
  const start = line.findIndex((p, i) => p[2] !== line[(i || line.length) - 1][2]);
  if (start < 0) return line.length ? [{ part: line[0][2], line }] : [];
  const pieces = [];
  for (let i = 0; i < line.length; i++) {
    const p = line[(start + i) % line.length];
    if (pieces.at(-1)?.part !== p[2]) { pieces.at(-1)?.line.push(p); pieces.push({ part: p[2], line: [] }); }
    pieces.at(-1).line.push(p);
  }
  pieces.at(-1).line.push(line[start]);
  const long = {}, length = l => l.slice(1).reduce((a, p, i) => a + Math.hypot(p[0] - l[i][0], p[1] - l[i][1]), 0);
  for (const { part, line: l } of pieces) long[part] = (long[part] ?? 0) + length(l);
  const first = Number(Object.keys(long).reduce((a, b) => (long[b] > long[a] ? b : a)));
  return [{ part: first, line }, ...pieces.filter(p => p.part !== first)];
}

/** Area inside one outline; negative for a hole. */
export function area(line) {
  let sum = 0;
  for (let i = 0; i < line.length; i++) { const [a, b] = line[i], [c, d] = line[(i + 1) % line.length]; sum += a * d - c * b; }
  return -sum / 2;
}

/** A good place for a name: the point inside the largest outline that lies farthest from every edge and from the points in `others`.
 * inside(x, z) tells whether a point belongs to the part. */
export function middle(loops, inside, others = []) {
  const big = loops.reduce((a, b) => (area(b) > area(a) ? b : a)), xs = big.map(p => p[0]), zs = big.map(p => p[1]);
  const x0 = Math.min(...xs), x1 = Math.max(...xs), z0 = Math.min(...zs), z1 = Math.max(...zs), edge = [...loops.flat(), ...others.filter(([x, z]) => x > x0 && x < x1 && z > z0 && z < z1)];
  let best = null, room = 0;
  for (let i = 1; i < 18; i++) for (let k = 1; k < 18; k++) {
    const x = x0 + (x1 - x0) * i / 18, z = z0 + (z1 - z0) * k / 18;
    if (!inside(x, z)) continue;
    let near = Infinity;
    for (const [a, b] of edge) near = Math.min(near, (a - x) ** 2 + (b - z) ** 2);
    if (near > room) { room = near; best = [x, z]; }
  }
  return best && { at: best, room: Math.sqrt(room) };
}
