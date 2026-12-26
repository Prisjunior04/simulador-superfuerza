// Biblioteca de módulos (los GLB de assets/mundo) y dibujo instanciado: cada pieza se dibuja una vez por
// nivel de detalle, con todas sus copias visibles dentro de un mismo búfer.
import * as THREE from 'three';
import { matMundo, matHojas, matSombraMod, uMundo } from './mundo_mat.js';

/** Búfer de instancias que crece solo; 8 números por copia. */
class Lote {
  constructor(mallas, grupo, capas) { this.n = 0; this.cap = 0; this.a = null; this.mallas = mallas.map(([geo, mat, base]) => { const g = new THREE.InstancedBufferGeometry(); for (const [k, v] of Object.entries(geo.attributes)) g.setAttribute(k, v); g.setIndex(geo.index); const m = new THREE.Mesh(g, mat); m.matrix.copy(base); m.matrixWorld.copy(base); m.matrixAutoUpdate = m.matrixWorldAutoUpdate = false; m.frustumCulled = false; m.visible = false; if (capas) m.renderOrder = capas; grupo.add(m); return m; }); this.tri = mallas.reduce((s, [g]) => s + g.index.count / 3, 0); }
  poner(O, k) { if (this.n === this.cap) this.#crecer(); const a = this.a, j = this.n++ * 8; for (let i = 0; i < 8; i++) a[j + i] = O[k + i]; }
  #crecer() {
    const cap = Math.max(16, this.cap * 2), a = new Float32Array(cap * 8); if (this.a) a.set(this.a); this.a = a; this.cap = cap; this.b = new THREE.InstancedInterleavedBuffer(a, 8).setUsage(THREE.DynamicDrawUsage);
    for (const m of this.mallas) { delete m.geometry._maxInstanceCount;      // three.js recuerda el primer tamaño y recortaría el lote al crecer
      m.geometry.setAttribute('iA', new THREE.InterleavedBufferAttribute(this.b, 4, 0)); m.geometry.setAttribute('iB', new THREE.InterleavedBufferAttribute(this.b, 4, 4)); }
  }
  listo() { const n = this.n; for (const m of this.mallas) { m.visible = n > 0; m.geometry.instanceCount = n; } if (n) { this.b.clearUpdateRanges(); this.b.addUpdateRange(0, n * 8); this.b.needsUpdate = true; } }
}
export class Modulos {
  constructor(meta, gltf, url) {
    this.meta = meta; this.gltf = gltf; this.url = url; this.grupo = new THREE.Group(); this.sombra = new THREE.Scene(); this.sombra.matrixWorldAutoUpdate = false; this.mat = { mundo: matMundo(), hojas: matHojas() }; this.matS = { mundo: matSombraMod(false), hojas: matSombraMod(true) }; this.P = {}; this.cargados = new Set(); this.version = 0;
    for (const [k, m] of Object.entries(meta)) { const cx = Math.max(-m.min[0], m.max[0]), cz = Math.max(-m.min[2], m.max[2]), h = m.max[1] - m.min[1]; this.P[k] = { k, m, n: m.n, lod: m.lod, lejos: m.lejos, alto: m.max[1], cy: (m.max[1] + m.min[1]) / 2, r: Math.hypot(cx, cz, h / 2), L: null, S: null, S2: null }; }
  }
  async paquete(nombre) {
    if (this.cargados.has(nombre)) return; const g = await this.gltf.loadAsync(this.url(`mundo/mod_${nombre}.glb`)); g.scene.updateMatrixWorld(true); const nodos = {}; g.scene.traverse(o => { if (o.isMesh) nodos[o.name] = o; });
    for (const p of Object.values(this.P)) if (p.m.p === nombre) {
      const niv = []; for (let i = 0; i < p.n; i++) { const s = i ? '_' + i : ''; niv.push([p.k + s, p.k + s + '_h'].filter(k => nodos[k]).map(k => [nodos[k].geometry, nodos[k].material.name.startsWith('hojas') ? 'hojas' : 'mundo', nodos[k].matrixWorld])); }
      if (!niv[0].length) { console.error('Falta el módulo ' + p.k + ' en ' + nombre); continue; } for (let i = 1; i < niv.length; i++) if (!niv[i].length) niv[i] = niv[i - 1];
      const lote = (l, mats, g, c) => new Lote(l.map(([q, m, b]) => [q, mats[m], b]), g, c);
      p.L = niv.map(l => lote(l, this.mat, this.grupo, 1)); const cerca = niv[Math.min(1, p.n - 1)], lejos = niv[p.n - 1]; p.S = lote(cerca, this.matS, this.sombra); p.S2 = lote(lejos, this.matS, this.sombra);
    }
    this.cargados.add(nombre); this.version++;
  }
}
/** La tira vertical de texturas pasa a ser una textura por capas: un solo enlace para todo el mundo. */
export async function cargarCapas(renderer, url, hojas) {
  const im = await new Promise((ok, mal) => { const i = new Image(); i.onload = () => ok(i); i.onerror = mal; i.src = url('mundo/capas.webp'); }), t = im.width, n = im.height / t, c = document.createElement('canvas'); c.width = t; c.height = im.height; const g = c.getContext('2d', { willReadFrequently: true }); g.drawImage(im, 0, 0);
  const a = new THREE.DataArrayTexture(new Uint8Array(g.getImageData(0, 0, t, im.height).data.buffer), t, t, n); a.colorSpace = THREE.NoColorSpace; a.wrapS = a.wrapT = THREE.RepeatWrapping; a.minFilter = THREE.LinearMipmapLinearFilter; a.magFilter = THREE.LinearFilter; a.generateMipmaps = true; a.anisotropy = Math.min(8, renderer.capabilities.getMaxAnisotropy()); a.needsUpdate = true; uMundo.uCapas.value = a; uMundo.uHojas.value = hojas;
}
