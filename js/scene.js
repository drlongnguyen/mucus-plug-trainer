// The 3D view: draws the tree, reports what is under the pointer, highlights branches.
import * as THREE from 'three';
import { OrbitControls } from '../vendor/three/controls/OrbitControls.js';
import { GLTFLoader } from '../vendor/three/loaders/GLTFLoader.js';
import { SEGMENTS, nodeId } from './segments.js';

export const LOBE_COLOURS = { RUL: '#58a6e0', RML: '#e8b44a', RLL: '#5dbb93', LUL: '#d98cb3', LLL: '#d9794f' };
const TRUNK = '#8b949c', PLAIN = '#aab2b8', FADED = '#4a5259';
const VIEWS = { front: [0, 0, 1], back: [0, 0, -1], right: [-1, 0, 0], left: [1, 0, 0] };
const TRUNK_NAMES = { trunk_trachea: 'Trachea', trunk_right: 'Right main bronchus, bronchus intermedius and lobar bronchi', trunk_left: 'Left main bronchus and lobar bronchi',
  trunk_middle_lobe: 'Middle lobe bronchus', trunk_lingula: 'Lingular bronchus', trunk_LB9_10: 'Common stem of LB9 and LB10' };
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

  const { scene: model } = await new GLTFLoader().loadAsync('data/model.glb');
  const airways = {}, regions = {}, targets = [], centre = {};
  model.updateMatrixWorld(true);
  model.traverse(m => {
    if (!m.isMesh) return;
    const name = m.name || m.parent.name;
    if (name.startsWith('region_')) {
      m.material = new THREE.MeshLambertMaterial({ transparent: true, opacity: 0.22, depthWrite: false });
      m.visible = false;
      regions[name.slice(7)] = m;
      return;
    }
    m.material = new THREE.MeshStandardMaterial({ roughness: 0.65 });
    targets.push(m);
    m.userData.node = name;
    if (name.startsWith('airway_')) airways[name.slice(7)] = m;
  });
  scene.add(model);
  for (const s of SEGMENTS) {
    s.node = nodeId(s.id);
    airways[s.node].userData.id = s.id;
    const b = new THREE.Box3().setFromObject(airways[s.node]);
    centre[s.id] = farthestPoint(airways[s.node], new THREE.Vector3(0, 0, 0)).lerp(b.getCenter(new THREE.Vector3()), 0.35);
  }
  const bounds = new THREE.Box3();
  targets.forEach(t => bounds.expandByObject(t));
  const middle = bounds.getCenter(new THREE.Vector3()), size = bounds.getSize(new THREE.Vector3());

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
    for (const { el, at } of labels) {
      const p = at.clone().project(camera);
      const x = (p.x + 1) / 2 * w, y = (1 - p.y) / 2 * h;
      const half = el.offsetWidth / 2 + 4;
      el.style.transform = `translate(${Math.min(Math.max(x, half), w - half)}px, ${Math.min(Math.max(y, 14), h - 14)}px) translate(-50%, -50%)`;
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
  const sideX = size.x / 2 + 12;
  addLabel('R', new THREE.Vector3(-sideX, middle.y + size.y * 0.3, 0), 'side', 'side-R').el.title = "Patient's right";
  addLabel('L', new THREE.Vector3(sideX, middle.y + size.y * 0.3, 0), 'side', 'side-L').el.title = "Patient's left";

  function resize() {
    const w = box.clientWidth, h = box.clientHeight;
    if (!w || !h) return;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    draw();
  }
  new ResizeObserver(resize).observe(box);

  function setView(name) {
    const half = Math.tan(THREE.MathUtils.degToRad(camera.fov / 2));
    const width = Math.max(size.x, size.z) + 40, height = size.y + 24;
    const d = Math.max(height / 2 / half, width / 2 / half / camera.aspect) + size.z / 2;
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
    for (const d of NEAR) {
      for (let k = 0; k < (d ? 8 : 1); k++) {
        const x = e.clientX - r.left + d * Math.cos(k * Math.PI / 4), y = e.clientY - r.top + d * Math.sin(k * Math.PI / 4);
        ray.setFromCamera(point.set(x / r.width * 2 - 1, 1 - y / r.height * 2), camera);
        const hit = ray.intersectObjects(targets, false)[0]?.object.userData;
        if (hit?.id) return { kind: 'segment', id: hit.id };
        if (hit) trunk ??= { kind: 'trunk', name: TRUNK_NAMES[hit.node] };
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

  /** colours: 'lobe' or 'plain'. marks: [{id, colour, text}] stand out; fade dims the rest. region: segment id. */
  function show({ colours, marks = [], fade = false, region = null }) {
    const marked = new Map(marks.map(m => [m.id, m]));
    for (const t of targets) {
      const id = t.userData.id, s = SEGMENTS.find(x => x.id === id);
      const normal = !s ? TRUNK : colours === 'lobe' ? LOBE_COLOURS[s.lobe] : PLAIN;
      t.material.color.set(marked.get(id)?.colour ?? (fade && s ? FADED : normal));
      t.material.emissive.set(marked.has(id) ? marked.get(id).colour : '#000000');
      t.material.emissiveIntensity = 0.25;
    }
    for (const s of SEGMENTS) {
      const m = regions[s.node];
      m.visible = s.id === region;
      m.material.color.set(LOBE_COLOURS[s.lobe]);
    }
    labels = labels.filter(l => l.el.classList.contains('side') || (l.el.remove(), false));
    for (const m of marks) if (m.text) addLabel(m.text, centre[m.id], 'mark').el.style.borderColor = m.colour;
    draw();
  }

  resize();
  setView('front');
  return { show, setView };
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
