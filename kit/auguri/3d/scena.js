/* STUDIO 4 MEDIA — scene 3D di Natale (three.js), fondo trasparente, colori Studio 4.
   Le fotografa kit/auguri/3d/rendi.js; kit/auguri/rendi_3d.py le ritaglia e le salva in kit/assets/auguri/.
   Parametri della pagina:  ?scena=albero|pallina|regali  &px=<lato in pixel>  &c=<colore della pallina, esadecimale senza #>
   - albero:  abete a palchi con l'orlo a lobi, palline arancio/oro/panna, stella a facce, vaso di terracotta, tre regali
   - pallina: una pallina lucida col tappo dorato (da appendere a un filo disegnato nella pagina)
   - regali:  tre pacchi e due palline (decorazione in basso)
   Le ombre a terra non ci sono: le aggiunge la pagina con drop-shadow, come per le foto dei prodotti. */
import * as THREE from 'three';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { mergeVertices } from 'three/addons/utils/BufferGeometryUtils.js';

const Q = new URLSearchParams(location.search);
const PX = Number(Q.get('px') || 700);
const SCENA = Q.get('scena') || 'albero';
const col = (n, d) => new THREE.Color('#' + (Q.get(n) || d));

const VERDE = '#1B9A4B', ARANCIO = '#DF502E', ORO = '#F6B93B', PANNA = '#FFF6E8';

const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, preserveDrawingBuffer: true });
renderer.setPixelRatio(1);
renderer.setSize(PX, PX);
renderer.setClearColor(0x000000, 0);
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.NeutralToneMapping;
renderer.toneMappingExposure = Number(Q.get('esp') || 1.0);
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
document.body.appendChild(renderer.domElement);

const scene = new THREE.Scene();
const pmrem = new THREE.PMREMGenerator(renderer);
scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
scene.environmentIntensity = Number(Q.get('amb') || 0.55);

const lucida = (c, extra = {}) => new THREE.MeshPhysicalMaterial({ color: c, metalness: 0.2, roughness: 0.2, clearcoat: 1, clearcoatRoughness: 0.12, ...extra });
const opaca = (c, extra = {}) => new THREE.MeshStandardMaterial({ color: c, roughness: 0.62, metalness: 0.0, ...extra });
const metallo = (c, extra = {}) => new THREE.MeshStandardMaterial({ color: c, roughness: 0.26, metalness: 0.9, ...extra });

function ombre(o) { o.traverse(m => { if (m.isMesh) { m.castShadow = true; m.receiveShadow = true; } }); return o; }

function luci(raggio, centroY) {
  const key = new THREE.DirectionalLight(0xfff2e0, 2.3);
  key.position.set(-4.2, centroY + 6.5, 6.5);
  key.target.position.set(0, centroY, 0);
  key.castShadow = true;
  key.shadow.mapSize.set(2048, 2048);
  key.shadow.radius = 5;
  key.shadow.bias = -0.0004;
  key.shadow.normalBias = 0.02;
  const c = key.shadow.camera;
  c.left = -raggio; c.right = raggio; c.top = raggio; c.bottom = -raggio; c.near = 0.5; c.far = 40;
  scene.add(key, key.target);
  const fill = new THREE.DirectionalLight(0xd8ecff, 0.55);
  fill.position.set(5, centroY + 1.5, 4);
  scene.add(fill);
  const rim = new THREE.DirectionalLight(0xffffff, 1.1);
  rim.position.set(3, centroY + 4, -6);
  scene.add(rim);
  scene.add(new THREE.HemisphereLight(0xffffff, 0x9fb7a6, 0.35));
}

function suolo(y, opacita = 0.2) {
  const p = new THREE.Mesh(new THREE.PlaneGeometry(40, 40), new THREE.ShadowMaterial({ opacity: opacita }));
  p.rotation.x = -Math.PI / 2;
  p.position.y = y;
  p.receiveShadow = true;
  scene.add(p);
}

/* ---- un palco della chioma: campana con l'orlo a lobi ---- */
function palco(rB, rT, h, lobi, fase, colore) {
  const pts = [];
  const N = 30;
  pts.push(new THREE.Vector2(0.0005, h));
  for (let i = 0; i <= N; i++) {
    const t = i / N;
    pts.push(new THREE.Vector2(Math.max(rT + (rB - rT) * Math.pow(t, 1.32), 0.0005), h * (1 - t)));
  }
  pts.push(new THREE.Vector2(rB * 0.975, -0.05));
  pts.push(new THREE.Vector2(rB * 0.88, -0.08));
  pts.push(new THREE.Vector2(rB * 0.6, -0.04));
  pts.push(new THREE.Vector2(0.0005, -0.01));
  let g = new THREE.LatheGeometry(pts, 144);
  g.deleteAttribute('uv');
  g.deleteAttribute('normal');
  g = mergeVertices(g, 1e-5);
  const p = g.attributes.position;
  for (let i = 0; i < p.count; i++) {
    const x = p.getX(i), y = p.getY(i), z = p.getZ(i);
    const th = Math.atan2(z, x);
    const t = THREE.MathUtils.clamp(1 - y / h, 0, 1.15);
    const k = THREE.MathUtils.smoothstep(t, 0.2, 1.0);
    const onda = Math.cos(lobi * th + fase);
    const w = 1 + 0.09 * k * onda;
    p.setXYZ(i, x * w, y - 0.06 * k * onda, z * w);
  }
  g.computeVertexNormals();
  const m = new THREE.Mesh(g, opaca(colore, { side: THREE.DoubleSide, roughness: 0.58 }));
  const gruppo = new THREE.Group();
  gruppo.add(m);
  gruppo.userData = { rB, lobi, fase };
  return gruppo;
}

function pallina(r, colore) {
  const g = new THREE.Group();
  g.add(new THREE.Mesh(new THREE.SphereGeometry(r, 48, 32), lucida(colore)));
  const tappo = new THREE.Mesh(new THREE.CylinderGeometry(r * 0.2, r * 0.22, r * 0.2, 20), metallo(ORO));
  tappo.position.y = r * 1.02;
  g.add(tappo);
  return g;
}

function stella(R, r, sp) {
  // stella a facce: dieci punte sul piano, due vertici al centro (davanti e dietro)
  const v = [];
  for (let i = 0; i < 10; i++) {
    const a = Math.PI / 2 + i * Math.PI / 5, q = i % 2 === 0 ? R : r;
    v.push([Math.cos(a) * q, Math.sin(a) * q, 0]);
  }
  const pos = [];
  for (let i = 0; i < 10; i++) {
    const a = v[i], b = v[(i + 1) % 10];
    pos.push(0, 0, sp, ...a, ...b);
    pos.push(0, 0, -sp, ...b, ...a);
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.computeVertexNormals();
  return new THREE.Mesh(g, new THREE.MeshStandardMaterial({ color: '#FFB81F', roughness: 0.34, metalness: 0.65, flatShading: true, emissive: '#7a4300', emissiveIntensity: 0.28 }));
}

function regalo(w, h, d, cScatola, cNastro, fiocco = true) {
  const g = new THREE.Group();
  const corpo = new THREE.Mesh(new RoundedBoxGeometry(w, h, d, 5, Math.min(w, h, d) * 0.07), opaca(cScatola, { roughness: 0.5 }));
  corpo.position.y = h / 2;
  g.add(corpo);
  const coperchio = new THREE.Mesh(new RoundedBoxGeometry(w * 1.07, h * 0.2, d * 1.07, 5, Math.min(w, h, d) * 0.05), opaca(cScatola, { roughness: 0.5 }));
  coperchio.position.y = h * 0.96;
  g.add(coperchio);
  const nm = lucida(cNastro, { roughness: 0.35, clearcoat: 0.4 });
  const n1 = new THREE.Mesh(new THREE.BoxGeometry(w * 0.2, h * 1.085, d * 1.085), nm); n1.position.y = h * 0.535; g.add(n1);
  const n2 = new THREE.Mesh(new THREE.BoxGeometry(w * 1.085, h * 1.085, d * 0.2), nm); n2.position.y = h * 0.535; g.add(n2);
  if (!fiocco) return g;
  const rr = Math.min(w, d) * 0.19;
  for (const s of [-1, 1]) {
    const f = new THREE.Mesh(new THREE.TorusGeometry(rr, rr * 0.36, 14, 28), nm);
    f.scale.set(1, 0.72, 1);
    f.position.set(s * rr * 0.95, h * 1.08 + rr * 0.55, 0);
    f.rotation.set(0, 0.35 * s, s * 0.5);
    g.add(f);
  }
  const nodo = new THREE.Mesh(new THREE.SphereGeometry(rr * 0.42, 20, 14), nm);
  nodo.position.set(0, h * 1.08 + rr * 0.3, 0);
  g.add(nodo);
  return g;
}

function vaso() {
  const g = new THREE.Group();
  const pts = [[0.001, 0], [0.4, 0], [0.43, 0.02], [0.535, 0.5], [0.6, 0.5], [0.63, 0.53], [0.645, 0.66], [0.63, 0.7], [0.56, 0.7], [0.54, 0.64], [0.001, 0.64]]
    .map(([x, y]) => new THREE.Vector2(x, y));
  g.add(new THREE.Mesh(new THREE.LatheGeometry(pts, 96), opaca('#C8623A', { roughness: 0.78, side: THREE.DoubleSide })));
  const terra = new THREE.Mesh(new THREE.CircleGeometry(0.545, 64), opaca('#3A2616', { roughness: 0.95 }));
  terra.rotation.x = -Math.PI / 2; terra.position.y = 0.645;
  g.add(terra);
  return g;
}

let camera;

if (SCENA === 'albero') {
  const albero = new THREE.Group();
  albero.add(vaso());
  const tronco = new THREE.Mesh(new THREE.CylinderGeometry(0.085, 0.11, 0.6, 24), opaca('#6E4526', { roughness: 0.85 }));
  tronco.position.y = 0.9;
  albero.add(tronco);

  // dal basso in alto: raggio dell'orlo, raggio in cima, altezza, quota dell'orlo, lobi, colore
  const palchi = [
    [1.20, 0.40, 0.98, 1.12, 11, '#14803F'],
    [1.02, 0.33, 0.93, 1.66, 10, '#178A44'],
    [0.84, 0.25, 0.88, 2.18, 9, '#1B9A4B'],
    [0.65, 0.16, 0.82, 2.67, 8, '#22A553'],
    [0.46, 0.012, 0.78, 3.12, 7, '#2BB05C'],
  ];
  const colori = [ARANCIO, ORO, PANNA];
  let n = 0;
  palchi.forEach(([rB, rT, h, y, lobi, c], i) => {
    const fase = i * 1.9;
    const p = palco(rB, rT, h, lobi, fase, c);
    p.position.y = y;
    albero.add(p);
    // palline appese alle punte dei lobi (una sì e una no, sfalsate per palco)
    for (let k = 0; k < lobi; k++) {
      if ((k + i) % 2) continue;
      const th = (2 * Math.PI * k - fase) / lobi;
      const R = rB * 0.975 * 1.09 * 0.97;
      const r = 0.122 - i * 0.009;
      const b = pallina(r, colori[n++ % colori.length]);
      b.position.set(Math.cos(th) * R, y - 0.11 - r * 1.25, Math.sin(th) * R);
      albero.add(b);
    }
  });
  const st = stella(0.36, 0.15, 0.13);
  st.position.set(0, 4.17, 0); st.rotation.y = 0.18;
  albero.add(st);

  const r1 = regalo(0.62, 0.5, 0.62, PANNA, ARANCIO); r1.position.set(-1.18, 0, 0.95); r1.rotation.y = 0.5; albero.add(r1);
  const r2 = regalo(0.5, 0.4, 0.5, ARANCIO, PANNA); r2.position.set(1.05, 0, 1.05); r2.rotation.y = -0.4; albero.add(r2);
  const r3 = regalo(0.4, 0.62, 0.4, ORO, '#FFFFFF'); r3.position.set(1.5, 0, 0.25); r3.rotation.y = 0.25; albero.add(r3);

  scene.add(ombre(albero));
  if (Q.get('suolo')) suolo(0, 0.2);
  luci(4.2, 2.1);
  camera = new THREE.PerspectiveCamera(25, 1, 0.1, 100);
  camera.position.set(0, 3.0, 12.9);
  camera.lookAt(0, 2.12, 0);
} else if (SCENA === 'pallina') {
  const b = new THREE.Group();
  const r = 1;
  b.add(new THREE.Mesh(new THREE.SphereGeometry(r, 96, 64), lucida(col('c', 'DF502E'))));
  const tappo = new THREE.Mesh(new THREE.CylinderGeometry(0.2, 0.23, 0.2, 40), metallo(ORO));
  tappo.position.y = 1.05;
  b.add(tappo);
  const anello = new THREE.Mesh(new THREE.TorusGeometry(0.1, 0.022, 12, 32), metallo(ORO));
  anello.position.y = 1.22;
  b.add(anello);
  scene.add(ombre(b));
  luci(2.5, 0);
  camera = new THREE.PerspectiveCamera(22, 1, 0.1, 100);
  camera.position.set(0, 0.25, 7.2);
  camera.lookAt(0, 0.14, 0);
} else if (SCENA === 'regali') {
  const g = new THREE.Group();
  const a = regalo(1.25, 0.8, 1.25, VERDE, ORO, false); a.position.set(-0.35, 0, 0); a.rotation.y = 0.32; g.add(a);
  const b = regalo(0.7, 0.5, 0.7, ARANCIO, PANNA); b.position.set(-0.42, 0.85, 0.03); b.rotation.y = -0.28; g.add(b);
  const c = regalo(0.72, 0.98, 0.72, PANNA, ARANCIO); c.position.set(0.98, 0, 0.42); c.rotation.y = -0.5; g.add(c);
  const p1 = pallina(0.21, ORO); p1.position.set(-1.42, 0.21, 0.78); p1.rotation.z = 0.9; p1.rotation.y = 0.4; g.add(p1);
  const p2 = pallina(0.16, ARANCIO); p2.position.set(0.22, 0.16, 1.12); p2.rotation.z = -0.7; g.add(p2);
  scene.add(ombre(g));
  if (Q.get('suolo')) suolo(0, 0.2);
  luci(3.2, 0.8);
  camera = new THREE.PerspectiveCamera(25, 1, 0.1, 100);
  camera.position.set(0.2, 2.5, 9.4);
  camera.lookAt(-0.1, 0.72, 0);
}

renderer.render(scene, camera);
window.__png = renderer.domElement.toDataURL('image/png');
window.__fatto = true;
