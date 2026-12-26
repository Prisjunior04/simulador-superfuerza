// Modelos rompibles: carga las fracturas preparadas en Blender (assets/mundo/fracturas), reserva sitio en la
// textura de piezas y las dibuja. Cada tipo dañado es una llamada de dibujo, tenga los trozos que tenga.
import * as THREE from 'three';
import { matMundo, matHojas, matSombraMod } from './mundo_mat.js';
import { matEscenario, matFollaje, uRoto, ANCHO_PIEZAS as AN, CABEZA } from './materiales.js';

const ALTO = 128, POR = 16;      // filas de la textura (8192 piezas a la vez) y números por copia
const MAPAS = { ladrillo: 'ladrillo', revoque: 'revoque', letreros: 'letreros', teja: 'teja', madera: 'revoque' }, TIPO = { vidrio: 'vidrio', farol: 'farol', madera: 'madera' };

/** Todas las copias rotas de un tipo. Cada copia son 16 números: sitio, tinte y escala, UV y luz. */
class LoteRoto {
  constructor(prims, grupo, sombra, dinamica) {
    this.l = []; this.n = 0; this.cap = 0; this.sucio = true; this.tri = prims.reduce((s, p) => s + p.geo.index.count / 3, 0);
    const hacer = (mat, padre, sale) => { for (const p of prims) { const g = new THREE.InstancedBufferGeometry(); for (const [k, v] of Object.entries(p.geo.attributes)) g.setAttribute(k, v); g.setIndex(p.geo.index); g.instanceCount = 0; const m = new THREE.Mesh(g, mat(p)); m.matrix.copy(p.base); m.matrixWorld.copy(p.base); m.matrixAutoUpdate = m.matrixWorldAutoUpdate = false; m.frustumCulled = false; m.visible = false; m.renderOrder = 1; padre.add(m); sale.push(m); } };
    this.mallas = []; this.mS = []; this.mD = []; hacer(p => p.mat, grupo, this.mallas); hacer(p => p.matS, sombra, this.mS); hacer(p => p.matD, dinamica, this.mD); this.todas = [...this.mallas, ...this.mS, ...this.mD];
  }
  poner(i) { this.l.push(i); this.sucio = true; }
  quitar(i) { const k = this.l.indexOf(i); if (k >= 0) { this.l.splice(k, 1); this.sucio = true; } }
  actualizar() {
    if (!this.sucio) return; this.sucio = false; const n = this.n = this.l.length;
    if (n > this.cap || !this.b) { this.cap = Math.max(2, n * 2); this.b = new THREE.InstancedInterleavedBuffer(new Float32Array(this.cap * POR), POR).setUsage(THREE.DynamicDrawUsage); for (const m of this.todas) { delete m.geometry._maxInstanceCount; ['iA', 'iB', 'iC', 'iD'].forEach((k, i) => m.geometry.setAttribute(k, new THREE.InterleavedBufferAttribute(this.b, 4, i * 4))); } }
    const a = this.b.array; this.l.forEach((i, k) => a.set([i.x, i.y, i.z, i.rot, i.tinte[0], i.tinte[1], i.tinte[2], i.escala, i.base, i.R.uv[0], i.R.uv[1], i.R.uv[2], i.luz[0], i.luz[1], i.luz[2], 0], k * POR)); this.b.needsUpdate = true; for (const m of this.todas) m.geometry.instanceCount = n; for (const m of [...this.mallas, ...this.mD]) m.visible = n > 0;
  }
  /** Interfaz de sombra_mundo.js. */
  listo() { for (const m of this.mS) m.visible = this.n > 0; }
  liberar() { for (const m of this.todas) { m.parent?.remove(m); m.geometry.dispose(); } }
}
export class Rotos {
  constructor(gltf, url, tex, sombra) {
    this.entera = false;
    this.gltf = gltf; this.url = url; this.tex = tex; this.sombra = sombra; this.grupo = new THREE.Group(); this.dinamica = new THREE.Scene(); this.dinamica.matrixWorldAutoUpdate = false; this.T = new Map(); this.pide = new Map(); this.reloj = 0;
    this.d = new Float32Array(AN * ALTO * 4); const t = this.t = new THREE.DataTexture(this.d, AN, ALTO, THREE.RGBAFormat, THREE.FloatType); t.needsUpdate = true; t.onUpdate = () => { this.entera = false; }; uRoto.uPiezas.value = t; uRoto.uGrieta.value = tex.grieta; this.libres = [[0, AN * ALTO]]; this.min = 1e9; this.max = -1;
    this.mat = {}; this.S = [matSombraMod(false, 1), matSombraMod(true, 1), matSombraMod(false, 2), matSombraMod(true, 2)];
  }
  #material(tipo, n, luz) {      // el mismo sombreado que tenía la pieza intacta
    const plaza = /^(p_|plaza_)/.test(tipo), k = (plaza ? 'p' : 'm') + n + (luz ? 'L' : ''); return this.mat[k] ??= n === 'mundo' ? matMundo({ piezas: true }) : n === 'hojas' ? (plaza ? matFollaje(this.tex.hojas, false, true) : matHojas({ piezas: true })) : matEscenario({ mapa: tipo.startsWith('plaza_') ? this.tex[MAPAS[n]] ?? null : null, luz: luz ? this.tex.luz_edificios : null, tipo: TIPO[n] ?? 'liso', piezas: true });
  }
  /** Mallas mínimas con cada sombreador, para compilarlos antes de empezar. */
  muestras() { const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(9, 3)); const l = [['x', 'mundo'], ['x', 'hojas'], ['p_x', 'liso'], ['p_x', 'farol'], ['p_x', 'hojas'], ...['liso', 'vidrio', 'ladrillo', 'revoque', 'letreros', 'teja', 'madera'].map(n => ['plaza_x', n, 1])]; return [...l.map(a => this.#material(...a)), ...this.S].map(t => { const m = new THREE.Mesh(g, t); m.frustumCulled = false; return m; }); }
  /** El mismo pavimento con otra textura de suelo (13 = la que trae el modelo). */
  variante(R, cod) {
    const k = 'pavimento_' + cod, prims = R.prims.map(p => { const g = new THREE.BufferGeometry(); for (const [n, a] of Object.entries(p.geo.attributes)) g.setAttribute(n, a); g.setIndex(p.geo.index); const c = p.geo.attributes.color, b = new Uint8Array(c.count * 4); for (let i = 0; i < c.count; i++) { for (let q = 0; q < 4; q++) b[i * 4 + q] = Math.round(c.getComponent(i, q) * 255); if (Math.floor(b[i * 4 + 3] / 255 * 16) === 13) b[i * 4 + 3] = (cod + .5) / 16 * 255; } g.setAttribute('color', new THREE.BufferAttribute(b, 4, true)); return { ...p, geo: g }; }); const Q = { ...R, k, prims, lote: new LoteRoto(prims, this.grupo, this.sombra, this.dinamica) }; this.T.set(k, Q);
  }
  listo(tipo) { const R = this.T.get(tipo); if (R) R.uso = this.reloj; return R; }
  cargar(tipo) {
    const R = this.T.get(tipo); if (R) return Promise.resolve(R); let p = this.pide.get(tipo); if (p) return p;
    p = this.gltf.loadAsync(this.url(`mundo/fracturas/${tipo}.glb`)).then(g => { this.pide.delete(tipo); const R = this.#preparar(tipo, g); this.T.set(tipo, R); return R; }, e => { console.error('No se pudo cargar la fractura ' + tipo, e); setTimeout(() => this.pide.delete(tipo), 8000); return null; }); this.pide.set(tipo, p); return p;
  }
  #preparar(tipo, g) {
    g.scene.updateMatrixWorld(true); let ficha; const prims = [], rayo = []; g.scene.traverse(o => {
      if (o.userData.ficha) ficha = JSON.parse(o.userData.ficha); if (!o.isMesh) return; const n = o.material.name.replace(/\.\d+$/, ''), geo = o.geometry, hoja = n === 'hojas' ? 1 : 0; prims.push({ geo, base: o.matrixWorld, mat: this.#material(tipo, n, geo.attributes.uv1), matS: this.S[hoja], matD: this.S[2 + hoja], n });
      if (!hoja) rayo.push([geo, o.matrixWorld]);
    });
    const n = ficha.p.length, R = { k: tipo, n, uv: [ficha.uv[0], 1 - ficha.uv[1] - ficha.uv[2], ficha.uv[2]], mat: ficha.m, clase: ficha.c, libre: !!ficha.libre, colFijo: !!ficha.fijo, uso: this.reloj, prims };
    const c = R.c = new Float32Array(n * 3), h = R.h = new Float32Array(n * 3); R.vol = new Float32Array(n); R.fijo = new Uint8Array(n); R.apoyo = new Uint8Array(n); R.choque = [];
    ficha.p.forEach((p, i) => { c.set(p.slice(0, 3), i * 3); h.set(p.slice(3, 6), i * 3); R.vol[i] = p[6]; R.fijo[i] = p[7]; R.apoyo[i] = p[8]; R.choque.push(p.length > 9 ? p.slice(9) : null); });
    R.vec = Array.from({ length: n }, () => []); ficha.v.forEach((l, i) => { for (const j of l) { R.vec[i].push(j); R.vec[j].push(i); } }); this.#unir(R); this.#triangulos(R, rayo); R.lote = new LoteRoto(prims, this.grupo, this.sombra, this.dinamica); for (const m of R.lote.mallas) m.visible = true; R.lote.sucio = true; return R;      // visible un fotograma sin copias: sube la geometría antes del golpe
  }
  /** Lo que en el modelo intacto está suelto (un letrero, una maceta) cuelga del trozo más próximo. */
  #unir(R) {
    const n = R.n, vis = new Uint8Array(n), P = []; for (let i = 0; i < n; i++) if (R.apoyo[i] || R.fijo[i]) { vis[i] = 1; P.push(i); } if (!P.length) { let m = 0; for (let i = 1; i < n; i++) if (R.c[i * 3 + 1] - R.h[i * 3 + 1] < R.c[m * 3 + 1] - R.h[m * 3 + 1]) m = i; R.apoyo[m] = vis[m] = 1; P.push(m); }
    const hueco = (i, j) => { let s = 0; for (let q = 0; q < 3; q++) s += Math.max(0, Math.abs(R.c[i * 3 + q] - R.c[j * 3 + q]) - R.h[i * 3 + q] - R.h[j * 3 + q]) ** 2; return s; };
    for (;;) { while (P.length) { const i = P.pop(); for (const j of R.vec[i]) if (!vis[j]) { vis[j] = 1; P.push(j); } } let a = -1, b = -1, m = 1e9; for (let i = 0; i < n; i++) if (!vis[i]) for (let j = 0; j < n; j++) if (vis[j]) { const d = hueco(i, j); if (d < m) { m = d; a = i; b = j; } } if (a < 0) break; R.vec[a].push(b); R.vec[b].push(a); vis[a] = 1; P.push(a); }
  }
  /** Copia de los triángulos agrupados por trozo, en metros, para saber dónde toca el puño. */
  #triangulos(R, l) {
    let t = 0; for (const [g] of l) t += g.index.count / 3; const P = new Float32Array(t * 9), k = new Uint16Array(t), cu = new Uint32Array(R.n + 1), v = new THREE.Vector3(); let q = 0;
    for (const [g, m] of l) { const a = g.attributes.position, z = g.attributes._pieza, I = g.index.array, X = new Float32Array(a.count * 3); for (let i = 0; i < a.count; i++) v.fromBufferAttribute(a, i).applyMatrix4(m).toArray(X, i * 3); for (let i = 0; i < I.length; i += 3) { for (let e = 0; e < 3; e++) for (let w = 0; w < 3; w++) P[q * 9 + e * 3 + w] = X[I[i + e] * 3 + w]; cu[(k[q++] = Math.round(z.getX(I[i]))) + 1]++; } }
    for (let i = 0; i < R.n; i++) cu[i + 1] += cu[i]; const pos = cu.slice(), O = new Float32Array(P.length); for (let i = 0; i < t; i++) O.set(P.subarray(i * 9, i * 9 + 9), pos[k[i]]++ * 9); R.tri = O; R.ini = cu;
  }
  // ------------------------------------------------------------ textura de piezas
  reservar(n) { const e = CABEZA + n * 2; for (let i = 0; i < this.libres.length; i++) { const l = this.libres[i]; if (l[1] < e) continue; const b = l[0]; l[0] += e; l[1] -= e; if (!l[1]) this.libres.splice(i, 1); this.d.fill(0, b * 4, (b + CABEZA) * 4); for (let k = 0; k < n; k++) this.pieza(b, k, 0, 0, 0, 1, 0, 0, 0, 1); this.#toca(b, b + CABEZA); return b; } return -1; }
  soltar(b, n) { this.libres.push([b, CABEZA + n * 2]); this.libres.sort((a, c) => a[0] - c[0]); for (let i = this.libres.length - 1; i > 0; i--) { const a = this.libres[i - 1], c = this.libres[i]; if (a[0] + a[1] === c[0]) { a[1] += c[1]; this.libres.splice(i, 1); } } }
  #toca(a, b) { if (a < this.min) this.min = a; if (b > this.max) this.max = b; }
  /** Escala negativa = en movimiento: no cuenta para la sombra fija. */
  pieza(b, k, x, y, z, e, qx, qy, qz, qw) { const i = b + CABEZA + k * 2, j = i * 4, d = this.d; d[j] = x; d[j + 1] = y; d[j + 2] = z; d[j + 3] = e; d[j + 4] = qx; d[j + 5] = qy; d[j + 6] = qz; d[j + 7] = qw; this.#toca(i, i + 2); }
  impacto(b, i, x, y, z, r, nx, ny, nz) { const j = (b + i * 2) * 4; this.d.set([x, y, z, r, nx, ny, nz, 0], j); this.#toca(b + i * 2, b + i * 2 + 2); }
  radio(b, i, r) { this.d[(b + i * 2) * 4 + 3] = r; this.#toca(b + i * 2, b + i * 2 + 1); }
  actualizar(dt) {
    this.reloj += dt; if (this.max >= 0) { const f0 = Math.floor(this.min / AN), f1 = Math.ceil(this.max / AN); if (this.t.version > 1 && !this.entera) { for (let f = f0; f < f1; f++) this.t.addUpdateRange(f * AN * 4, AN * 4); if (this.t.updateRanges.length > ALTO) { this.t.clearUpdateRanges(); this.entera = true; } } this.t.needsUpdate = true; this.min = 1e9; this.max = -1; }
    for (const R of this.T.values()) R.lote.actualizar();
    if (this.T.size > 44) { let v = null; for (const R of this.T.values()) if (!R.lote.l.length && !R.k.startsWith('pavimento') && this.reloj - R.uso > 25 && (!v || R.uso < v.uso)) v = R; if (v) { this.T.delete(v.k); v.lote.liberar(); for (const p of v.prims) p.geo.dispose(); } }      // la memoria del celular es limitada: se descarta lo que hace rato no se ve
  }
  *lotes() { for (const R of this.T.values()) if (R.lote.n) yield R.lote; }
}
