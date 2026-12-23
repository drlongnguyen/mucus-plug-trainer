// The 3D view: draws the tree, reports what is under the pointer, highlights branches.
import * as THREE from 'three';
import { OrbitControls } from '../vendor/three/controls/OrbitControls.js';
import { GLTFLoader } from '../vendor/three/loaders/GLTFLoader.js';
import { SEGMENTS, bronchus, byId, nodeId, segmentId } from './segments.js';
import { groupOf, segmentsOf, sideOf } from './anatomy.js';
import { t } from './i18n.js';
import { LOBE_COLOURS, ORGAN_COLOURS, SEGMENT_COLOURS, STRUCTURE, bronchusColour } from './colours.js';

const TRUNK = '#8b949c', PLAIN = '#aab2b8', FADED = '#4a5259', DIM_TRUNK = '#6d767d';
const VIEWS = { front: [0, 0, 1], back: [0, 0, -1], right: [-1, 0, 0], left: [1, 0, 0], above: [0, 1, 0], below: [0, -1, 0] };
const CLICK_MOVE = 5;          // pixels; more than this is a rotation, not a click
const NEAR = [0, 3, 6, 9];     // pixels; thin branches may be missed by this much

export async function createScene(box, { onPick, onHover }) {
  const renderer = new THREE.WebGLRenderer({ antialias: true });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  box.prepend(renderer.domElement);
  const canvas = renderer.domElement;
  const scene = new THREE.Scene();
  scene.background = new THREE.Color('#14181b');
  const camera = new THREE.PerspectiveCamera(30, 1, 10, 4000);
  scene.add(new THREE.HemisphereLight('#ffffff', '#3a4248', 2.2), camera);
  const lamp = new THREE.DirectionalLight('#ffffff', 1.6);
  lamp.position.set(0.4, 0.6, 1);
  camera.add(lamp);
  const controls = new OrbitControls(camera, canvas);
  controls.enablePan = false;

  // One tree, two ways to look at it: "bronchi" alone, or "lungs" with 18 see-through segments around it.
  // The lungs are loaded when first asked for.
  const byNode = new Map(SEGMENTS.map(s => [nodeId(s.id), s]));
  async function load(file, material) {
    const { scene: model } = await new GLTFLoader().loadAsync(file);
    const meshes = [];
    model.updateMatrixWorld(true);
    model.traverse(m => {
      if (!m.isMesh) return;
      const node = m.name || m.parent.name;
      const [kind] = node.split('_'), id = byNode.get(node.replace(/^(airway|region|artery|vein)_/, '').split('__')[0])?.id;
      const large = kind === 'trunk' ? node.slice(6) : null;
      // key: the name of the part everywhere else in the app, see anatomy.js. id: its segment, if it belongs to one
      m.userData = { node, id, large, key: large ?? (kind === 'airway' ? id : kind === 'region' ? segmentId(id) : node), region: kind === 'region' };
      m.material = material();
      meshes.push(m);
    });
    return { model, meshes };
  }
  const files = {};
  /** Load a file once and keep it; after a failure the next call tries again. */
  const once = (name, get) => (files[name] ??= get().catch(e => { delete files[name]; throw e; }));
  function frame(meshes) {
    const b = new THREE.Box3();
    meshes.forEach(m => b.expandByObject(m));
    return { middle: b.getCenter(new THREE.Vector3()), size: b.getSize(new THREE.Vector3()) };
  }
  const middleOf = m => new THREE.Box3().setFromObject(m).getCenter(new THREE.Vector3());

  const tree = await load('data/model.glb', () => new THREE.MeshStandardMaterial({ roughness: 0.65 }));
  scene.add(tree.model);
  const shapes = { bronchi: { name: 'bronchi', targets: tree.meshes, regions: [], ...frame(tree.meshes) } };
  const loadLungs = () => once('lungs', async () => {
    const { model, meshes } = await load('data/lungs.glb', glass);
    scene.add(model);
    // Drawn first and without colour: they hide every lung surface behind the nearest one, so colours do not mix.
    // The bronchi are solid and already drawn, so they stay visible.
    const nearest = new THREE.MeshBasicMaterial({ colorWrite: false, transparent: true, side: THREE.FrontSide });
    const covers = meshes.map(m => { const c = new THREE.Mesh(m.geometry, nearest); c.applyMatrix4(m.matrixWorld); c.renderOrder = 0; c.userData = m.userData; scene.add(c); return c; });
    [...meshes, ...covers].forEach(m => { m.visible = false; });
    return shapes.lungs = { name: 'lungs', regions: meshes, covers, targets: [...meshes, ...tree.meshes.filter(m => !m.userData.id)], ...frame([...meshes, ...tree.meshes]) };
  });
  let now = shapes.bronchi, wanted = 'bronchi';

  // Lung vessels, heart and great vessels: loaded when first asked for; they can be added to both views.
  let vessels = [], organs = [], shown = [], inside = [];
  const loadVessels = () => once('vessels', async () => {
    const { model, meshes } = await load('data/vessels.glb', () => new THREE.MeshStandardMaterial({ roughness: 0.55 }));
    meshes.forEach(m => { m.userData.vessel = m.userData.node.split('_')[0]; m.visible = false; });
    scene.add(model);
    return vessels = meshes;
  });
  const loadOrgans = () => once('heart', async () => {
    const { model, meshes } = await load('data/heart.glb', () => new THREE.MeshStandardMaterial({ roughness: 0.7, transparent: true }));
    meshes.forEach(m => { m.userData.organ = m.userData.node.split('_')[0]; m.visible = false; m.renderOrder = -1; });
    scene.add(model);
    return organs = meshes;
  });
  async function setVessels(kinds, current = () => true) {
    if (kinds.length) await loadVessels();
    if (!current()) return;
    shown = kinds;
    if (last) show();
  }
  /** kinds: 'heart', 'great' */
  async function setOrgans(kinds, current = () => true) {
    if (kinds.length) await loadOrgans();
    if (!current()) return;
    inside = kinds;
    if (last) show();
  }

  /** Where to write the name of a part: on a branch near its end, else in its middle; for a lobe or a lung in the middle of its segments. */
  const spots = new Map();
  function spotOf(key) {
    if (['lobe', 'lung'].includes(groupOf(key))) {
      const all = segmentsOf(key).map(s => spotOf(segmentId(s))).filter(Boolean);
      return all.length ? all.reduce((a, b) => a.add(b), new THREE.Vector3()).divideScalar(all.length) : null;
    }
    if (!spots.has(key)) {
      const m = [...tree.meshes, ...(shapes.lungs?.regions ?? []), ...vessels, ...organs].find(x => x.userData.key === key);
      if (!m) return null; // not loaded yet
      spots.set(key, m.userData.id && !m.userData.region ? farthestPoint(m, new THREE.Vector3()).lerp(middleOf(m), 0.35) : middleOf(m));
    }
    return spots.get(key);
  }

  // One lung at a time: everything that belongs to the other side disappears, and so does the trachea. Heart and great vessels stay.
  let side = 'both';
  const allowed = m => side === 'both' || sideOf(m.userData.key) === side;
  function setSide(name) {
    if (side === name) return;
    side = name;
    if (name === 'both' && VIEWS[viewName][1]) viewName = 'front';
    if (name === 'both') Object.assign(now, frame(now.name === 'lungs' ? [...now.regions, ...tree.meshes] : tree.meshes));
    else Object.assign(now, frame(now.regions.filter(allowed)));
    placeSides();
    setView(viewName);
    if (last) show();
  }

  // The level of the horizontal cut: a yellow frame around the chest with a faint pane in it.
  const level = new THREE.Group(), [W, D, FRONT] = [256, 210, 118];
  const pane = new THREE.Mesh(new THREE.PlaneGeometry(W, D).rotateX(-Math.PI / 2), new THREE.MeshBasicMaterial({ color: '#ffd65c', transparent: true, opacity: 0.1, side: THREE.DoubleSide, depthWrite: false }));
  pane.position.z = FRONT - D / 2;
  pane.renderOrder = 3;
  level.add(pane);
  for (const [w, d, x, z] of [[W, 1.4, 0, FRONT], [W, 1.4, 0, FRONT - D], [1.4, D, W / 2, FRONT - D / 2], [1.4, D, -W / 2, FRONT - D / 2]]) {
    const rod = new THREE.Mesh(new THREE.BoxGeometry(w, 1.4, d), new THREE.MeshBasicMaterial({ color: '#ffd65c' }));
    rod.position.set(x, 0, z);
    level.add(rod);
  }
  level.visible = false;
  scene.add(level);
  function setLevel(y) {
    level.visible = y !== null;
    level.position.y = y ?? 0;
    draw();
  }

  // ---- drawing, only when something changed
  let queued = false, labels = [];
  const draw = () => {
    if (queued) return;
    queued = true;
    requestAnimationFrame(() => { queued = false; renderer.render(scene, camera); placeLabels(); });
  };
  controls.addEventListener('change', draw);

  function placeLabels() {
    const w = canvas.clientWidth, h = canvas.clientHeight;
    const away = camera.position.clone().sub(controls.target).normalize(), fromSide = Math.abs(away.x) > 0.8, upright = Math.abs(away.y) < 0.8;
    for (const { el, at } of labels) {
      if (el.classList.contains('side')) el.hidden = el.classList.contains('depth') ? upright : fromSide; // else both would land in the middle
      const p = at.clone().project(camera);
      const x = (p.x + 1) / 2 * w, y = (1 - p.y) / 2 * h;
      const half = el.offsetWidth / 2 + 4, lift = el.classList.contains('lifted') ? 46 : 0; // above a short bronchus, with a line down to it
      el.style.transform = `translate(${Math.min(Math.max(x, half), w - half)}px, ${Math.min(Math.max(y - lift, 14), h - 14)}px) translate(-50%, -50%)`;
    }
  }
  function addLabel(text, at, cls, id) {
    const el = document.createElement('span');
    el.className = `tag ${cls}`;
    el.textContent = text;
    if (id) el.id = id;
    box.append(el);
    const item = { el, at };
    labels.push(item);
    return item;
  }
  const sides = [addLabel('R', new THREE.Vector3(), 'side', 'side-R'), addLabel('L', new THREE.Vector3(), 'side', 'side-L')];
  const depths = [addLabel(t('Front'), new THREE.Vector3(), 'side depth', 'side-front'), addLabel(t('Back'), new THREE.Vector3(), 'side depth', 'side-back')];
  function placeSides() {
    const { middle, size } = now;
    sides.forEach(({ at }, i) => at.set(middle.x + (i ? 1 : -1) * (size.x / 2 + (side === 'both' ? 12 : 26)), middle.y + size.y * 0.3, side === 'both' ? 0 : middle.z));
    depths.forEach(({ at }, i) => at.set(middle.x, middle.y, middle.z + (i ? -1 : 1) * (size.z / 2 + 24)));
  }
  placeSides();

  let viewName = '';
  function resize() {
    const w = box.clientWidth, h = box.clientHeight;
    if (!w || !h) return;
    renderer.setSize(w, h, false);
    const before = viewName && distance(viewName);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    if (before) { // a narrower view needs more distance; turning and zoom stay as they are
      const by = distance(viewName) / before;
      controls.minDistance *= by;
      controls.maxDistance *= by;
      camera.position.sub(controls.target).multiplyScalar(by).add(controls.target);
      controls.update();
    }
    draw();
  }
  new ResizeObserver(resize).observe(box);

  /** From how far away does everything fit into the picture? */
  function distance(name) {
    const half = Math.tan(THREE.MathUtils.degToRad(camera.fov / 2)), { size } = now, upright = !VIEWS[name][1];
    const width = Math.max(size.x, size.z) + 40, height = upright ? size.y + 24 : size.z + 60;
    return Math.max(height / 2 / half, width / 2 / half / camera.aspect) + (upright ? size.z : size.y) / 2;
  }
  function setView(name) {
    const d = distance(name), { middle } = now;
    viewName = name;
    controls.target.copy(middle);
    camera.position.copy(middle).addScaledVector(new THREE.Vector3(...VIEWS[name]), d);
    controls.minDistance = d * 0.25;
    controls.maxDistance = d * 1.6;
    controls.update();
    draw();
  }

  // ---- picking
  const ray = new THREE.Raycaster(), point = new THREE.Vector2();
  function at(e) {
    const r = canvas.getBoundingClientRect();
    let trunk = null;
    const targets = [...now.targets, ...vessels, ...organs].filter(m => m.visible);
    for (const d of NEAR) {
      for (let k = 0; k < (d ? 8 : 1); k++) {
        const x = e.clientX - r.left + d * Math.cos(k * Math.PI / 4), y = e.clientY - r.top + d * Math.sin(k * Math.PI / 4);
        ray.setFromCamera(point.set(x / r.width * 2 - 1, 1 - y / r.height * 2), camera);
        const hits = ray.intersectObjects(targets, false).map(h => h.object.userData), first = test => hits.find(test);
        const hit = (last?.marks.some(m => ['heart', 'great'].includes(groupOf(m.id))) && first(h => !h.region)) // a chosen chamber: the others can be reached through the lungs
          || (!d && first(h => h.vessel)) // so can the vessels
          || (last?.fade && first(h => !h.organ)) || hits[0]; // a dimmed heart does not catch what lies behind it
        if (hit?.id) return { kind: 'segment', key: hit.key, id: hit.id };
        if (hit && !d && (hit.vessel || hit.organ)) return { kind: 'trunk', key: hit.key };
        if (hit) trunk ??= { kind: 'trunk', key: hit.key };
      }
      if (trunk) return trunk;
    }
    return { kind: 'none' };
  }
  let down = null;
  canvas.addEventListener('pointerdown', e => { down = { x: e.clientX, y: e.clientY, far: false }; onHover(null); });
  canvas.addEventListener('pointermove', e => {
    if (down) {
      if (Math.hypot(e.clientX - down.x, e.clientY - down.y) > CLICK_MOVE) down.far = true;
    } else onHover(at(e), e);
  });
  canvas.addEventListener('pointerup', e => {
    const click = down && !down.far && e.button === 0;
    down = null;
    if (click) onPick(at(e));
  });
  canvas.addEventListener('pointercancel', () => { down = null; });
  canvas.addEventListener('pointerleave', () => onHover(null));

  /** colours: 'lobe' or 'plain'. marks: [{id, colour, text}] stand out; fade dims the rest, except the parts in `keep`.
   * While vessels are shown, everything is coloured by structure instead: red and blue would clash with S1 and S3. */
  let last = null;
  function show(next = last) {
    last = next;
    const { colours, marks = [], fade = false, keep = new Set() } = next;
    const marked = new Map(marks.map(m => [m.id, m])), lungs = now.name === 'lungs', structure = shown.length > 0;
    for (const t of tree.meshes) {
      t.visible = allowed(t);
      const { id, large, key } = t.userData, s = id && byId(id), strong = marked.get(key), kept = keep.has(key);
      // among the coloured lungs the large bronchi stay grey, because there a colour stands for a segment number
      const normal = structure ? (fade && !kept ? TRUNK : STRUCTURE.bronchus) : large ? (lungs || colours !== 'lobe' ? TRUNK : bronchusColour(bronchus(large)))
        : lungs ? SEGMENT_COLOURS[id] : colours === 'lobe' ? LOBE_COLOURS[s.lobe] : PLAIN;
      t.material.color.set(strong?.colour ?? (fade && !kept ? (large ? DIM_TRUNK : FADED) : normal));
      t.material.emissive.set(strong?.colour ?? '#000000');
      t.material.emissiveIntensity = 0.25;
    }
    for (const m of vessels) {
      m.visible = shown.includes(m.userData.vessel) && allowed(m);
      const { id, vessel, key } = m.userData, strong = marked.has(key), kept = keep.has(key), dim = fade && !strong && !kept;
      m.material.color.set(STRUCTURE[vessel]).multiplyScalar(dim ? (id ? 0.12 : 0.16) : 1);
      if (strong) m.material.color.lerp(new THREE.Color('#ffffff'), 0.45);
      m.material.emissive.set(strong || (fade && kept) ? STRUCTURE[vessel] : '#000000');
      m.material.emissiveIntensity = strong ? 0.6 : 0.35;
    }
    for (const m of organs) { // with a chosen segment they step back, so that nothing hides it
      m.visible = inside.includes(m.userData.organ);
      const strong = marked.has(m.userData.key), kept = keep.has(m.userData.key);
      m.material.color.set(ORGAN_COLOURS[m.userData.node]);
      if (strong) m.material.color.lerp(new THREE.Color('#ffffff'), 0.25);
      m.material.opacity = !fade || strong ? 1 : kept ? 0.4 : 0.16;
      m.material.depthWrite = !fade || strong;
    }
    for (const m of shapes.lungs?.regions ?? []) { // all see-through; the chosen one stands out, the others go dark
      m.visible = lungs && allowed(m);
      const strong = marked.has(m.userData.key) || keep.has(m.userData.key);
      m.material.color.set(fade && !strong ? '#39424a' : structure ? STRUCTURE.lung : SEGMENT_COLOURS[m.userData.id]);
      m.material.opacity = fade && !strong ? 0.05 : solid * (structure ? 0.3 : 1); // pale lungs, so the vessels stay clear
      m.renderOrder = strong ? 2 : 1;
    }
    for (const c of shapes.lungs?.covers ?? []) c.visible = lungs && !fade && allowed(c);
    labels = labels.filter(l => l.el.classList.contains('side') || (l.el.remove(), false));
    for (const m of marks) {
      const at = m.text && (side === 'both' || ['', side].includes(sideOf(m.id))) && spotOf(m.id);
      if (at) addLabel(m.text, at, bronchus(m.id) ? 'mark lifted' : 'mark').el.style.borderColor = m.colour;
    }
    draw();
  }

  /** 0 = solid lungs, 100 = almost invisible. */
  let solid = 0.6;
  function setSeeThrough(percent) {
    solid = 1 - 0.92 * percent / 100;
    if (last) show();
  }

  async function setShape(name) {
    wanted = name;
    if (name === 'lungs') await loadLungs();
    if (wanted !== name || now === shapes[name]) return;
    now = shapes[name];
    placeSides();
    setView(viewName);
  }

  resize();
  setView('front');
  return { show, setView, setShape, setSeeThrough, setVessels, setOrgans, setSide, setLevel, get shape() { return now.name; }, get side() { return side; } };
}

function farthestPoint(mesh, from) {
  const p = mesh.geometry.attributes.position, v = new THREE.Vector3(), best = new THREE.Vector3();
  let far = -1;
  for (let i = 0; i < p.count; i++) {
    v.fromBufferAttribute(p, i).applyMatrix4(mesh.matrixWorld);
    const d = v.distanceToSquared(from);
    if (d > far) { far = d; best.copy(v); }
  }
  return best;
}

/** See-through surface whose edges are denser than its middle, like glass, so the shape stays readable. */
function glass() {
  const m = new THREE.MeshLambertMaterial({ transparent: true, depthWrite: false });
  m.onBeforeCompile = shader => {
    shader.vertexShader = shader.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vEdgeNormal;\nvarying vec3 vEdgeView;')
      .replace('#include <project_vertex>', '#include <project_vertex>\nvEdgeNormal = normalize(normalMatrix * normal);\nvEdgeView = normalize(-mvPosition.xyz);');
    shader.fragmentShader = shader.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec3 vEdgeNormal;\nvarying vec3 vEdgeView;')
      .replace('#include <opaque_fragment>', '#include <opaque_fragment>\ngl_FragColor.a = min(1.0, opacity * (1.0 + 1.2 * pow(1.0 - abs(dot(normalize(vEdgeNormal), normalize(vEdgeView))), 2.5)));');
  };
  return m;
}
