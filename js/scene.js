// The 3D view: draws the tree, reports what is under the pointer, highlights branches.
import * as THREE from 'three';
import { OrbitControls } from '../vendor/three/controls/OrbitControls.js';
import { GLTFLoader } from '../vendor/three/loaders/GLTFLoader.js';
import { SEGMENTS, nodeId } from './segments.js';
import { LOBE_COLOURS, SEGMENT_COLOURS, STRUCTURE } from './colours.js';

const TRUNK = '#8b949c', PLAIN = '#aab2b8', FADED = '#4a5259';
const VIEWS = { front: [0, 0, 1], back: [0, 0, -1], right: [-1, 0, 0], left: [1, 0, 0] };
const TRUNK_NAMES = { trunk_trachea: 'Trachea', trunk_right: 'Right main bronchus, bronchus intermedius and lobar bronchi', trunk_left: 'Left main bronchus and lobar bronchi',
  trunk_middle_lobe: 'Middle lobe bronchus', trunk_lingula: 'Lingular bronchus', trunk_LB9_10: 'Common stem of LB9 and LB10',
  artery_trunk: 'Pulmonary trunk', artery_right: 'Right pulmonary artery', artery_left: 'Left pulmonary artery',
  vein_right_superior: 'Right superior pulmonary vein', vein_right_inferior: 'Right inferior pulmonary vein',
  vein_left_superior: 'Left superior pulmonary vein', vein_left_inferior: 'Left inferior pulmonary vein' };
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
      // a vein between two segments carries both: vein_RB4__RB5
      const ids = node.replace(/^(airway|region|artery|vein)_/, '').split('__').map(n => byNode.get(n)?.id).filter(Boolean);
      m.userData = { node, id: ids[0], ids };
      m.material = material();
      meshes.push(m);
    });
    return { model, meshes };
  }
  function frame(meshes) {
    const b = new THREE.Box3();
    meshes.forEach(m => b.expandByObject(m));
    return { middle: b.getCenter(new THREE.Vector3()), size: b.getSize(new THREE.Vector3()) };
  }
  const middleOf = m => new THREE.Box3().setFromObject(m).getCenter(new THREE.Vector3());

  const tree = await load('data/model.glb', () => new THREE.MeshStandardMaterial({ roughness: 0.65 }));
  scene.add(tree.model);
  const shapes = { bronchi: { name: 'bronchi', targets: tree.meshes, regions: [], centre: {}, ...frame(tree.meshes) } };
  for (const m of tree.meshes) if (m.userData.id) shapes.bronchi.centre[m.userData.id] = farthestPoint(m, new THREE.Vector3()).lerp(middleOf(m), 0.35);
  async function loadLungs() {
    const { model, meshes } = await load('data/lungs.glb', glass);
    scene.add(model);
    // Drawn first and without colour: they hide every lung surface behind the nearest one, so colours do not mix.
    // The bronchi are solid and already drawn, so they stay visible.
    const nearest = new THREE.MeshBasicMaterial({ colorWrite: false, transparent: true, side: THREE.FrontSide });
    const covers = meshes.map(m => { const c = new THREE.Mesh(m.geometry, nearest); c.applyMatrix4(m.matrixWorld); c.renderOrder = 0; scene.add(c); return c; });
    [...meshes, ...covers].forEach(m => { m.visible = false; });
    return { name: 'lungs', regions: meshes, covers, targets: [...meshes, ...tree.meshes.filter(m => !m.userData.id)],
      centre: Object.fromEntries(meshes.map(m => [m.userData.id, middleOf(m)])), ...frame([...meshes, ...tree.meshes]) };
  }
  let now = shapes.bronchi, wanted = 'bronchi';

  // Arteries and veins, loaded when first asked for; they can be added to both views.
  let vessels = null, shown = [];
  async function setVessels(kinds, current = () => true) {
    if (kinds.length && !vessels) {
      const { model, meshes } = await load('data/vessels.glb', () => new THREE.MeshStandardMaterial({ roughness: 0.55 }));
      if (!vessels) {
        meshes.forEach(m => { m.userData.vessel = m.userData.node.split('_')[0]; m.visible = false; });
        scene.add(model);
        vessels = meshes;
      }
    }
    if (!current()) return;
    shown = kinds;
    for (const m of vessels ?? []) m.visible = shown.includes(m.userData.vessel);
    if (last) show();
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
    const fromSide = Math.abs(camera.position.x - controls.target.x) > 0.8 * camera.position.distanceTo(controls.target);
    for (const { el, at } of labels) {
      if (el.classList.contains('side')) el.hidden = fromSide; // R and L would both land in the middle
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
  const sides = [addLabel('R', new THREE.Vector3(), 'side', 'side-R'), addLabel('L', new THREE.Vector3(), 'side', 'side-L')];
  function placeSides() {
    sides.forEach(({ at }, i) => at.set((i ? 1 : -1) * (now.size.x / 2 + 12), now.middle.y + now.size.y * 0.3, 0));
  }
  placeSides();

  function resize() {
    const w = box.clientWidth, h = box.clientHeight;
    if (!w || !h) return;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    draw();
  }
  new ResizeObserver(resize).observe(box);

  let viewName = 'front';
  function setView(name) {
    const half = Math.tan(THREE.MathUtils.degToRad(camera.fov / 2));
    viewName = name;
    const { size, middle } = now, width = Math.max(size.x, size.z) + 40, height = size.y + 24;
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
        const hit = ray.intersectObjects(shown.length ? [...now.targets, ...vessels.filter(m => m.visible)] : now.targets, false)[0]?.object.userData;
        if (hit?.id) return { kind: 'segment', id: hit.id, ids: hit.ids, vessel: hit.vessel };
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

  /** colours: 'lobe' or 'plain'. marks: [{id, colour, text}] stand out; fade dims the rest.
   * While vessels are shown, everything is coloured by structure instead: red and blue would clash with S1 and S3. */
  let last = null;
  function show(next = last) {
    last = next;
    const { colours, marks = [], fade = false } = next;
    const marked = new Map(marks.map(m => [m.id, m])), lungs = now.name === 'lungs', structure = shown.length > 0;
    for (const t of tree.meshes) {
      const id = t.userData.id, s = id && byNode.get(nodeId(id)), strong = marked.get(id);
      const normal = structure ? (fade ? TRUNK : STRUCTURE.bronchus) : !s ? TRUNK : lungs ? SEGMENT_COLOURS[id] : colours === 'lobe' ? LOBE_COLOURS[s.lobe] : PLAIN;
      t.material.color.set(strong?.colour ?? (fade && s ? FADED : normal));
      t.material.emissive.set(strong?.colour ?? '#000000');
      t.material.emissiveIntensity = 0.25;
    }
    for (const m of vessels ?? []) if (m.visible) {
      const { id, ids, vessel } = m.userData, strong = ids.some(i => marked.has(i)), dim = fade && !strong;
      m.material.color.set(STRUCTURE[vessel]).multiplyScalar(dim ? (id ? 0.12 : 0.16) : 1);
      m.material.emissive.set(strong ? STRUCTURE[vessel] : '#000000');
      m.material.emissiveIntensity = 0.35;
    }
    for (const m of now.regions) { // all see-through; the chosen one stands out, the others go dark
      const strong = marked.has(m.userData.id);
      m.material.color.set(fade && !strong ? '#39424a' : structure ? STRUCTURE.lung : SEGMENT_COLOURS[m.userData.id]);
      m.material.opacity = fade && !strong ? 0.05 : solid * (structure ? 0.3 : 1); // pale lungs, so the vessels stay clear
      m.renderOrder = strong ? 2 : 1;
    }
    for (const c of shapes.lungs?.covers ?? []) c.visible = lungs && !fade;
    labels = labels.filter(l => l.el.classList.contains('side') || (l.el.remove(), false));
    for (const m of marks) if (m.text) addLabel(m.text, now.centre[m.id], 'mark').el.style.borderColor = m.colour;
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
    if (name === 'lungs') shapes.lungs ??= await loadLungs();
    if (wanted !== name || now === shapes[name]) return;
    now = shapes[name];
    shapes.lungs?.regions.forEach(m => { m.visible = name === 'lungs'; });
    placeSides();
    setView(viewName);
  }

  resize();
  setView('front');
  return { show, setView, setShape, setSeeThrough, setVessels, get shape() { return now.name; } };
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
