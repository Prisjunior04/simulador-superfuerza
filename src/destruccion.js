// Destrucción del escenario. Un golpe busca el triángulo exacto que toca, cambia el objeto por su versión fracturada
// (idéntica a la vista), agrieta desde ese punto, suelta los trozos que no aguantan, deja caer lo que se queda sin
// apoyo y, a los 60 segundos del último impacto en esa sección, lo devuelve todo a su sitio.
import * as THREE from 'three';
import { Rotos } from './roto.js';
import { Fisica, Cuerpo } from './fisica.js';
import { RAFAGA, SERIO } from './heroe.js';

const FUERZA = [1, 1.12, 1.55, .38, 2.6];      // directo, cruzado, gancho, cada puño de la lluvia y golpe serio; con superfuerza, por cinco
export const RESTAURA = 60, VUELTA = 1;      // segundos hasta quedar como estaba, y cuánto dura la reconstrucción
// aguante de un trozo de ~1,2 m, cuánto vuela sin apoyo (m), y rapidez a la que un bloque se parte al chocar
const MAT = { piedra: { hp: 2.5, vuelo: 5.2, parte: 6.5 }, madera: { hp: 1.35, vuelo: 6, parte: 9 }, metal: { hp: 1.9, vuelo: 11, parte: 13 }, hoja: { hp: .45, vuelo: 9, parte: 99 }, pavimento: { hp: 2, vuelo: 9, parte: 99 } };
const COLOR = { piedra: [.80, .75, .69], madera: [.74, .60, .43], metal: [.80, .80, .82], hoja: [.50, .66, .36], pavimento: [.70, .63, .55] };
const LOSA = { 0: 13, 1: 1, 7: 12, 8: 13, 9: 14 }, UV_LOSA = { 1: .4, 12: .33, 13: 1 / 2.6, 14: .2 };
const az = (a, b) => a + Math.random() * (b - a), lim = (v, a, b) => v < a ? a : v > b ? b : v, V = new THREE.Vector3(), W = new THREE.Vector3(), H = new THREE.Vector3(), S = [0, 0, 0];

export class Destruccion {
  constructor(j, R, gltf, url) {
    this.j = j; this.reloj = 0; this.nRaf = 0; this.I = new Set(); this.crecen = []; this.vuelven = new Set(); this.p = { cuerpos: 70, rotos: 48 }; this.tCarga = 0; this.tPolvo = 0; this.tSon = 0; this.pend = 0; this.suelos = R.terreno.u;
    this.rotos = new Rotos(gltf, url, R.tex, j.mundo.mod.sombra); j.escena.scene.add(this.rotos.grupo); j.mundo.rotos = this.rotos; j.mundo.alSoltar = s => { for (const i of [...this.I]) if (i.ent.sector === s.k) this.#cerrar(i); };
    this.fisica = new Fisica({ suelo: (x, z) => j.escena.base(x, z), estaticos: (x, z, r, c) => this.#estaticos(x, z, r, c) }); this.#plaza(R); this.tri = this.#repartoPlaza(); this.pav = this.rotos.cargar('pavimento').then(q => { if (q) for (const c of [1, 12, 13, 14]) this.rotos.variante(q, c); });
  }
  calidad(p) { this.p = { cuerpos: p.cuerpos, rotos: p.rotos }; this.fisica.max = p.cuerpos; }
  // ------------------------------------------------------------ la plaza también se rompe
  #plaza(R) {
    const { escena, mundo } = this.j, L = this.fijas = []; for (let i = 0; i < 23; i++) { const cols = i === 22 ? mundo.plazaCol.slice(22) : [mundo.plazaCol[i]], b = cols[0], ent = { tipo: 'plaza_' + i, x: 0, y: 0, z: 0, cx: b.x, cz: b.z, radio: Math.hypot(b.hw, b.hd), alto: Math.max(...cols.map(c => c.max)), rot: 0, esc: 1, cols, plaza: i }; cols.forEach(c => { c.dueno = ent; }); L.push(ent); }
    // los obstáculos de la plaza, como cajas y círculos para los escombros; o.nada = ahora mismo no estorba
    const C = escena.cj, K = escena.ci; this.obst = []; const y0 = -1; for (let i = 0; i < C.length; i += 5) this.obst.push({ t: 0, x: (C[i] + C[i + 2]) / 2, z: (C[i + 1] + C[i + 3]) / 2, hw: (C[i + 2] - C[i]) / 2, hd: (C[i + 3] - C[i + 1]) / 2, c: 1, s: 0, y0, y1: C[i + 4], max: C[i + 4], ref: [C, i + 4, C[i + 4]] }); for (let i = 0; i < K.length; i += 4) this.obst.push({ x: K[i], z: K[i + 1], r: K[i + 2], y0, y1: K[i + 3], max: K[i + 3], ref: [K, i + 3, K[i + 3]] });
    for (const t of escena.inst.tipos) if (/^(maceta|farola|banco|papelera|bolardo|jardinera|jacaranda|arbol|cipres|valla)$/.test(t.k)) for (let i = 0; i < t.n; i++) {
      const [x, y, z, rot, esc] = R.datos.instancias[t.k].l[i], arb = /jacaranda|arbol|cipres/.test(t.k), ent = { tipo: 'p_' + t.k, x, y, z, cx: x, cz: z, radio: R.datos.instancias[t.k].r * esc, alto: y + R.datos.instancias[t.k].h * esc, rot, esc, inst: [t, i], cols: [] };
      for (const o of this.obst) if (!o.dueno && (o.r !== undefined ? Math.hypot(o.x - x, o.z - z) < .3 && (t.k === 'jardinera') === (o.r === 1.65) : !arb && t.k === 'banco' && Math.abs(o.x - x) < .4 && Math.abs(o.z - z) < .4)) { o.dueno = ent; ent.cols.push(o); } L.push(ent);
    }
  }
  /** Esconde el original (o lo devuelve). Los edificios de la plaza son una sola malla: se anulan sus triángulos. */
  #mostrar(e, si) {
    if (e.A) { if (si) e.A[e.k + 7] = e.escala; else { e.escala = e.A[e.k + 7]; e.A[e.k + 7] = 0; } } else if (e.inst) { const [t, i] = e.inst; if (si) t.oculto.delete(i); else t.oculto.add(i); t.marca = '?'; }
    else if (e.plaza !== undefined) { for (const { g, n, d } of this.tri) { const a = g.index.array, o = g.userData.orig ??= a.slice(); for (let q = 0; q < d.length; q++) if (d[q] === e.plaza) for (let k = q * n; k < q * n + n; k++) a[k] = si ? o[k] : 0; g.index.needsUpdate = true; } }
    this.j.mundo.vRoto++;
  }
  #repartoPlaza() {      // de qué edificio es cada triángulo: el mismo reparto que en blender/12_fracturas.py
    const B = this.fijas.filter(e => e.plaza !== undefined).map(e => e.cols[0]), v = new THREE.Vector3(), c = new THREE.Vector3(), T = []; const de = (x, z) => { let m = 1e9, k = -1; B.forEach((b, i) => { const d = Math.hypot(Math.max(Math.abs(x - b.x) - b.hw, 0), Math.max(Math.abs(z - b.z) - b.hd, 0)); if (d < m) { m = d; k = i; } }); return [k, m]; };
    const hacer = (g, m, n, hoja) => { const I = g.index.array, p = g.attributes.position, d = new Int8Array(I.length / n); for (let q = 0; q < d.length; q++) { c.set(0, 0, 0); for (let k = 0; k < n; k++) c.add(v.fromBufferAttribute(p, I[q * n + k])); c.divideScalar(n).applyMatrix4(m); const [k, e] = de(c.x, c.z); d[q] = hoja && (e >= .95 || c.y < 2 && e > .5) ? -1 : k; } T.push({ g, n, d }); };
    for (const o of this.j.escena.edificios) hacer(o.geometry, o.matrixWorld, 3, false); for (const o of this.j.escena.hojasPlaza) hacer(o.geometry, o.matrixWorld, 6, true); return T;
  }
  #estorba(o, si) { o.nada = !si; if (o.ref) o.ref[0][o.ref[1]] = si ? o.ref[2] : -99; }
  // ------------------------------------------------------------ consultas
  #cerca(x, z, r) { const l = [], M = this.j.mundo; for (const e of this.fijas) if (Math.hypot(e.cx - x, e.cz - z) < r + e.radio) l.push(e); for (const s of M.S.values()) if (s.entidades && M.dist(s.k, x, z) < r + 30) for (const g of [s.entidades, s.matas]) for (const e of g) if (Math.abs(e.x - x) < r + e.radio && Math.abs(e.z - z) < r + e.radio) l.push(e); return l; }
  #estaticos(x, z, r, c) {
    const col = this.j.mundo.col, l = [], vis = new Set(), ver = o => { if (vis.has(o) || o.nada) return; vis.add(o); if (c.inst && o.dueno === c.inst.ent && c.edad < .22) return; const e = (o.r ?? Math.hypot(o.hw, o.hd)) + r; if ((o.x - x) ** 2 + (o.z - z) ** 2 < e * e && o.y0 < c.y + r + 1 && o.max > c.y - r - 1.5) l.push(o); };
    for (const [a, b] of [[-r, -r], [r, -r], [-r, r], [r, r], [0, 0]]) { const g = col.celda(x + a, z + b); if (g) for (const o of g) ver(o); } if (Math.abs(x) < 60 && Math.abs(z) < 64) for (const o of this.obst) ver(o); return l;
  }
  /** Rayo contra los triángulos de un objeto (solo trozos que siguen en su sitio). */
  #rayo(e, o, d, largo) {
    const R = this.rotos.listo(e.tipo), i = e.roto; if (!R) return null; const c = Math.cos(e.rot), s = Math.sin(e.rot), k = 1 / e.esc, x = (o.x - e.x) * k, z = (o.z - e.z) * k, O = [x * c - z * s, (o.y - e.y) * k, x * s + z * c], D = [d.x * c - d.z * s, d.y, d.x * s + d.z * c]; let m = largo * k, r = null; const T = R.tri;
    for (let p = 0; p < R.n; p++) {
      if (i && i.est[p]) continue; let a = 0, b = m, no = false; for (let q = 0; q < 3; q++) { const u = R.c[p * 3 + q] - R.h[p * 3 + q] - O[q], v = R.c[p * 3 + q] + R.h[p * 3 + q] - O[q]; if (Math.abs(D[q]) < 1e-7) { if (u > 0 || v < 0) { no = true; break; } } else { const f = u / D[q], g = v / D[q]; a = Math.max(a, Math.min(f, g)); b = Math.min(b, Math.max(f, g)); } } if (no || a > b) continue;
      for (let t = R.ini[p] * 9; t < R.ini[p + 1] * 9; t += 9) {
        const ax = T[t + 3] - T[t], ay = T[t + 4] - T[t + 1], az_ = T[t + 5] - T[t + 2], bx = T[t + 6] - T[t], by = T[t + 7] - T[t + 1], bz = T[t + 8] - T[t + 2], px = D[1] * bz - D[2] * by, py = D[2] * bx - D[0] * bz, pz = D[0] * by - D[1] * bx, det = ax * px + ay * py + az_ * pz; if (Math.abs(det) < 1e-9) continue; const f = 1 / det, tx = O[0] - T[t], ty = O[1] - T[t + 1], tz = O[2] - T[t + 2], u = (tx * px + ty * py + tz * pz) * f; if (u < 0 || u > 1) continue;
        const qx = ty * az_ - tz * ay, qy = tz * ax - tx * az_, qz = tx * ay - ty * ax, v = (D[0] * qx + D[1] * qy + D[2] * qz) * f; if (v < 0 || u + v > 1) continue; const l = (bx * qx + by * qy + bz * qz) * f; if (l > 0 && l < m) { m = l; r = [ay * bz - az_ * by, az_ * bx - ax * bz, ax * by - ay * bx]; }
      }
    }
    if (!r) return null; const l = Math.hypot(...r) || 1, g = r[0] * D[0] + r[1] * D[1] + r[2] * D[2] > 0 ? -1 / l : 1 / l; return { e, l: m * e.esc, n: new THREE.Vector3((r[0] * c + r[2] * s) * g, r[1] * g, (-r[0] * s + r[2] * c) * g) };
  }
  /** Mientras la fractura no ha llegado, vale la caja de choque: así el golpe nunca se pierde. */
  #rayoCaja(e, o, d, largo) { let m = null; for (const b of e.cols) { if (b.nada) continue; for (let l = 0; l <= largo; l += .06) { const x = o.x + d.x * l - b.x, y = o.y + d.y * l, z = o.z + d.z * l - b.z; if (y < b.y0 || y > b.max) continue; if (b.r !== undefined ? x * x + z * z < b.r * b.r : Math.abs(x * b.c - z * b.s) < b.hw && Math.abs(x * b.s + z * b.c) < b.hd) { if (!m || l < m.l) m = { e, l, n: new THREE.Vector3(-d.x, 0, -d.z).normalize() }; break; } } } return m; }
  // ------------------------------------------------------------ entradas: puñetazo y caída
  /** P = puño, D = dirección horizontal, DA = dirección con su alza. Devuelve lo que tocó, o null. */
  golpe(P, D, DA) {
    const { heroe: h } = this.j, p = h.raiz.position, super_ = h.mov.fuerza, n = h.nGolpe, raf = n === RAFAGA, serio = n === SERIO, E = FUERZA[n] * (super_ ? 5 : 1) * (1 + Math.min(.5, h.mov.v * .02)), fx = !raf || this.nRaf++ % 4 === 0; H.set(p.x, P.y, p.z); const largo = Math.hypot(P.x - p.x, P.z - p.z) + (super_ ? serio ? 3 : 1.05 : .42), lado = V.set(D.z, 0, -D.x).clone(); let m = null, b = null;
    const L = this.#cerca(p.x, p.z, largo + .3).filter(e => e.y - .5 < P.y && (e.alto ?? 1e9) > P.y - 1.2);
    for (const [u, v] of [[0, 0], [.2, 0], [-.2, 0], [0, .24], [0, -.3]]) { W.copy(H).addScaledVector(lado, u); W.y += v; for (const c of this.fisica.l) { const l = c.espera > 0 ? null : rayoCuerpo(c, W, D, largo); if (l !== null && (!b || l < b.l)) b = { c, l, p: W.clone().addScaledVector(D, l) }; } for (const e of L) { const r = this.rotos.listo(e.tipo) ? this.#rayo(e, W, D, largo) : this.#rayoCaja(e, W, D, largo); if (r && (!m || r.l + Math.abs(u) + Math.abs(v) < m.l)) { m = r; m.l += Math.abs(u) + Math.abs(v); m.p = W.clone().addScaledVector(D, r.l - Math.abs(u) - Math.abs(v)); } } }
    if (b && (!m || b.l < m.l)) { this.#empujar(b.c, b.p, DA, E); if (super_ && !raf) this.#alrededor(b.p, DA, E * .8, null); if (fx) this.#polvo(b.c.inst.R.mat, b.p, D, E, null); return { p: b.p, mat: b.c.inst.R.mat, E }; }
    if (!m) { if (super_ && !raf) this.#alrededor(P, DA, E * .8, null); if (super_ && !raf && n !== 2) this.crater(V.set(p.x + D.x * 1.5, p.y, p.z + D.z * 1.5).clone(), 1.25, .5); return null; }
    this.#recibir(m.e, m.p, DA, E, super_ ? 1 + E * .27 : .62, fx ? m.n : null); if (super_ && !raf) { this.#alrededor(m.p, DA, E * .8, m.e); this.crater(V.set(p.x + D.x * .4, p.y, p.z + D.z * .4).clone(), .9 + E * .06, .35); }
    const R = this.rotos.listo(m.e.tipo), mat = R?.mat ?? 'piedra'; if (fx) this.#polvo(mat, m.p, D, E, m.n); return { p: m.p, mat, E };
  }
  /** La superfuerza alcanza también a lo que esté junto al punto de impacto. */
  #alrededor(p, d, E, menos) { for (const e of this.#cerca(p.x, p.z, .7 + E * .2)) if (e !== menos && p.y > e.y - 1 && p.y < (e.alto ?? 1e9) + 1) this.#recibir(e, p, d, E, .9 + E * .3, null, 0); }
  /** Caída de superfuerza: f = 0..1. Rompe la cubierta de lo que pise, o levanta el pavimento. */
  pisoton(p, f) {
    const { escena } = this.j, y = escena.altura(p.x, p.z, p.y + .3), o = escena.origen, e = o?.dueno?.tipo ? o.dueno : null, q = new THREE.Vector3(p.x, y, p.z), E = 2.4 + 5 * f; if (e) this.#recibir(e, q, ABAJO, f > .75 ? E : 1.2, 1 + 1.5 * f, ARRIBA); else this.crater(q, 1.5 + 2 * f, 1);
    const r = 1.2 + 2.4 * f; for (const a of this.#cerca(q.x, q.z, r)) { if (a === e || a.y > y + 2 || a.y < y - 2.5 || /^(viejo|costa|alto|casa|torre|plaza_)/.test(a.tipo)) continue; const d = Math.hypot(a.x - q.x, a.z - q.z) || .1; this.#recibir(a, new THREE.Vector3(q.x, y + .35, q.z), new THREE.Vector3((a.x - q.x) / d, .55, (a.z - q.z) / d).normalize(), E * .75, r, null, 0); }
  }
  /** Aplica un impacto a un objeto; si su fractura aún no está en memoria, en cuanto llegue. */
  #recibir(e, p, d, E, radio, n, gen = 0) { if (this.rotos.listo(e.tipo)) return this.romper(e, p, d, E, radio, n, gen); const t = this.reloj, a = [e, p.clone(), d.clone(), E, radio, n?.clone() ?? null, gen]; this.rotos.cargar(e.tipo).then(R => { if (R && this.reloj - t < 1.5 && (!e.sector || this.j.mundo.S.get(e.sector)?.entidades)) this.romper(...a); }); }
  // ------------------------------------------------------------ romper
  #abrir(e, uv) {
    const R = this.rotos.listo(e.tipo); if (this.I.size >= this.p.rotos) this.#hacerSitio(); let base = this.rotos.reservar(R.n); if (base < 0) { this.#hacerSitio(R.n); base = this.rotos.reservar(R.n); } if (base < 0) return null;
    const A = e.A, k = e.k, t = e.inst, i = { R: uv ? { ...R, uv } : R, ent: e, x: e.x, y: e.y, z: e.z, rot: e.rot, esc: e.esc, c: Math.cos(e.rot), s: Math.sin(e.rot), base, n: R.n, est: new Uint8Array(R.n), dano: new Float32Array(R.n), sec: new Array(R.n).fill(null), secs: new Set(), cols: null, imp: 0, tinte: [1, 1, 1], escala: e.esc, luz: [1, 1, 1] };
    if (A) { i.tinte = [A[k + 4], A[k + 5], A[k + 6]]; i.escala = A[k + 7]; } else if (t) { i.tinte = [...t[0].tinte.slice(t[1] * 3, t[1] * 3 + 3)]; i.luz = [...t[0].luz.slice(t[1] * 3, t[1] * 3 + 3)]; } else if (e.tinte) i.tinte = e.tinte;
    e.roto = i; this.I.add(i); R.lote.poner(i); if (!e.suelo) this.#mostrar(e, false); return i;
  }
  #cerrar(i) {      // el original vuelve con su geometría, materiales y choques de siempre
    const e = i.ent; for (const b of this.fisica.l.filter(b => b.inst === i)) this.fisica.quitar(b); if (i.cols) { this.j.mundo.col.quitar(i.cols.filter(o => o?.k)); if (this.j.mundo.S.get(e.sector)?.entidades || !e.sector) this.#originales(e, true); } this.rotos.T.get(e.tipo)?.lote.quitar(i); this.rotos.soltar(i.base, i.n); for (const s of i.secs) this.vuelven.delete(s); this.crecen = this.crecen.filter(c => c.i !== i); e.roto = null; this.I.delete(i); if (!e.suelo) this.#mostrar(e, true);
  }
  #hacerSitio() { const p = this.j.heroe.raiz.position; let m = null, d = -1; for (const i of this.I) { const e = i.ent, q = Math.hypot((e.cx ?? e.x) - p.x, (e.cz ?? e.z) - p.z); if (q > d && !this.#dentro(i, p)) { d = q; m = i; } } if (m) this.#cerrar(m); }
  #originales(e, si) { const M = e.cols.filter(o => !o.ref); for (const o of e.cols) this.#estorba(o, si); if (!M.length) return; if (si) this.j.mundo.col.anadir(M); else this.j.mundo.col.quitar(M); }
  /** Cambia las cajas del original por las de sus trozos: por el hueco ya se puede pasar. */
  #trocear(i) {
    if (i.cols || i.R.colFijo || !i.ent.cols.length) return; const { R, c, s, esc } = i; this.#originales(i.ent, false); i.cols = R.choque.map((q, k) => { if (!q || i.est[k]) return null; const [x, y, z, a, b, d] = q, y1 = i.y + (y + b) * esc; return { t: 0, x: i.x + (x * c + z * s) * esc, z: i.z + (-x * s + z * c) * esc, hw: a * esc, hd: d * esc, c, s, y0: i.y + (y - b) * esc, y1, max: y1, dueno: i.ent, pieza: k }; }); this.j.mundo.col.anadir(i.cols.filter(o => o));
  }
  #centro(i, k, v) { const { c } = i.R, x = c[k * 3] * i.esc, z = c[k * 3 + 2] * i.esc; return v.set(x * i.c + z * i.s, c[k * 3 + 1] * i.esc, -x * i.s + z * i.c); }
  /** Distancia de un punto (en ejes del modelo, metros del modelo) a la caja de un trozo. */
  #lejos(R, k, q) { let s = 0; for (let a = 0; a < 3; a++) s += Math.max(0, Math.abs(q[a] - R.c[k * 3 + a]) - R.h[k * 3 + a]) ** 2; return Math.sqrt(s); }
  #alModelo(i, p) { const x = (p.x - i.x) / i.esc, z = (p.z - i.z) / i.esc; return [x * i.c - z * i.s, (p.y - i.y) / i.esc, x * i.s + z * i.c]; }
  #seccion(i, q, radio) {      // golpear otra vez la misma zona reinicia su cuenta
    let s = null; for (const o of i.secs) { if (o.fase) continue; let toca = false; for (const k of o.piezas) if (this.#lejos(i.R, k, q) * i.esc < radio + .5) { toca = true; break; } if (!toca) continue; if (!s) s = o; else { for (const k of o.piezas) { s.piezas.add(k); i.sec[k] = s; } for (const x of o.imp) s.imp.add(x); i.secs.delete(o); } }
    if (!s) i.secs.add(s = { i, piezas: new Set(), imp: new Set(), fase: 0, vence: 0 }); s.vence = this.reloj + RESTAURA; return s;
  }
  romper(e, p, d, E, radio, n, gen = 0) {
    const R0 = this.rotos.listo(e.tipo), M = MAT[R0.mat], pre = e.roto, q = this.#alModelo(pre ?? { x: e.x, y: e.y, z: e.z, esc: e.esc, c: Math.cos(e.rot), s: Math.sin(e.rot) }, p), toca = []; for (let k = 0; k < R0.n; k++) { if (pre && pre.est[k]) continue; const l = this.#lejos(R0, k, q) * e.esc; if (l < radio) toca.push([k, 1 - l / radio]); } if (!toca.length) return null;
    const i = pre ?? this.#abrir(e); if (!i) return null; const R = i.R, s = this.#seccion(i, q, radio), suelta = [], unir = k => { const o = i.sec[k]; if (o && o !== s && !o.fase) { for (const x of o.piezas) { s.piezas.add(x); i.sec[x] = s; } for (const x of o.imp) s.imp.add(x); i.secs.delete(o); } i.sec[k] = s; s.piezas.add(k); };
    for (const [k, w] of toca) { const g = lim(Math.cbrt(8 * R.h[k * 3] * R.h[k * 3 + 1] * R.h[k * 3 + 2]) * e.esc / 1.2, .55, 1.6); i.dano[k] += E * w ** 1.25; unir(k); if (!R.fijo[k] && i.dano[k] >= M.hp * g) suelta.push(k); }
    // grieta desde el punto exacto; se guardan las cuatro últimas del objeto
    if (n && R.clase !== 'planta') { const a = i.imp++ % 4, r = Math.min(4.2, .55 + E * .32) * (R.mat === 'metal' ? .5 : 1); for (const o of i.secs) o.imp.delete(a); s.imp.add(a); this.rotos.impacto(i.base, a, p.x - i.x, p.y - i.y, p.z - i.z, .05, n.x, n.y, n.z); this.crecen.push({ i, a, r, t: 0 }); }
    const cae = suelta.length || R.libre && E > .9 ? this.#sinApoyo(i, new Set(suelta), q) : []; for (const k of cae) unir(k); if (!suelta.length && !cae.length) return i;
    const fuera = [...suelta, ...cae]; if (!R.colFijo) { this.#trocear(i); if (i.cols) { const l = fuera.map(k => i.cols[k]).filter(o => o); this.j.mundo.col.quitar(l); for (const o of l) o.k = null; for (const k of fuera) i.cols[k] = null; } } for (const k of fuera) i.est[k] = 1; if (!R.colFijo && !i.cols) this.#originales(e, false);
    const hueco = Math.max(6, this.p.cuerpos - this.fisica.activos), J = 1400 * E ** 1.9, vm = 2.4 + 2.1 * E;
    // lo golpeado sale con el puño: hacia delante y abriéndose desde el punto de impacto
    const salir = (b, w) => { const rx = b.x - p.x, ry = b.y - p.y, rz = b.z - p.z, l = Math.hypot(rx, ry, rz) || 1, v = Math.min(J / b.m, vm) * (.45 + .55 * w), a = .22 * v / Math.max(1, l); b.vx = d.x * v + rx * a + az(-.25, .25); b.vy = d.y * v + ry * a + Math.min(2.2, v * .16); b.vz = d.z * v + rz * a + az(-.25, .25); const g = .5 / Math.max(.3, b.r); b.wx = (ry * d.z - rz * d.y) * v * g + az(-1, 1); b.wy = (rz * d.x - rx * d.z) * v * g + az(-1, 1); b.wz = (rx * d.y - ry * d.x) * v * g + az(-1, 1); b.gen = gen; };
    const peso = new Map(toca); suelta.sort((a, b) => peso.get(b) - peso.get(a)); const solo = Math.ceil(hueco * .6), uno = suelta.slice(0, solo), resto = suelta.slice(solo); for (const k of uno) salir(this.#cuerpo(i, [k]), peso.get(k)); for (const g of this.#grupos(i, resto, Math.ceil(resto.length / Math.max(1, hueco * .15)))) salir(this.#cuerpo(i, g), .4);
    // lo que se queda sin apoyo se desploma, de abajo arriba y arrastrado un poco por el golpe
    if (cae.length) {
      const entero = R.libre || R.clase === 'planta' || R.clase === 'chapa' && cae.length < 14, L = this.#grupos(i, cae, entero ? 1e3 : Math.max(2, Math.ceil(cae.length / (hueco * .4)))); let mb = 0;
      for (const g of L) { const b = this.#cuerpo(i, g), h = b.y - p.y; mb += b.m; if (R.libre) salir(b, .9); else { const v = Math.min(J / b.m, vm) * .32; b.vx = d.x * v; b.vz = d.z * v; b.vy = Math.max(0, d.y) * v * .5; b.wx = d.z * Math.min(1.4, .25 + v * .22) + az(-.12, .12); b.wz = -d.x * Math.min(1.4, .25 + v * .22) + az(-.12, .12); if (!entero) b.espera = Math.min(.55, Math.max(0, h) * .035 + az(0, .08)); } b.gen = gen; }
      if (!R.libre && mb > 6000) { this.j.sonido.derrumbe(Math.min(1, mb / 6e4)); const c = this.j.heroe.raiz.position, k = Math.min(.8, mb / 5e4) * Math.exp(-Math.hypot(p.x - c.x, p.z - c.z) / 25); if (k > .08) this.j.camara.golpeSuelo(k); }
    }
    this.fisica.sacudir(p.x, p.y, p.z, radio + 1); this.pend = .1; return i;
  }
  #grupos(i, l, tam) { if (!l.length) return []; const q = new Set(l), G = []; l = [...l].sort((a, b) => i.R.c[a * 3 + 1] - i.R.c[b * 3 + 1]); for (const k of l) { if (!q.delete(k)) continue; const g = [k]; for (let a = 0; a < g.length && g.length < tam; a++) for (const v of i.R.vec[g[a]]) if (g.length < tam && q.delete(v)) g.push(v); G.push(g); } return G; }
  /** Trozos que ya no aguantan: cuánto cuesta llegar al suelo pasando por los que siguen en pie. */
  #sinApoyo(i, fuera, q) {
    const R = i.R, n = R.n, c = R.c, M = MAT[R.mat]; if (R.libre) return Array.from({ length: n }, (_, k) => k).filter(k => !i.est[k] && !fuera.has(k)); const no = k => i.est[k] || fuera.has(k), total = [];
    const costes = (no, afloja) => { const C = new Float32Array(n).fill(1e6), P = []; for (let k = 0; k < n; k++) if (!no(k) && (R.apoyo[k] || R.fijo[k])) { C[k] = 0; P.push(k); } for (let a = 0; a < P.length; a++) { const k = P[a]; for (const v of R.vec[k]) { if (no(v)) continue; const dy = c[v * 3 + 1] - c[k * 3 + 1], h = Math.hypot(c[v * 3] - c[k * 3], c[v * 3 + 2] - c[k * 3 + 2]), t = C[k] + (dy > h * .5 ? h * .15 : dy < -h * .5 ? h - dy * 1.6 : h) * (afloja?.[v] ? 1.7 : 1); if (t < C[v] - 1e-3) { C[v] = t; P.push(v); } } } return C; };
    const C0 = R.coste0 ??= costes(() => false);
    for (let v = 0; v < 6; v++) {
      const sueltos = new Uint8Array(n); for (let k = 0; k < n; k++) if (!no(k)) for (const b of R.vec[k]) if (no(b) && c[b * 3 + 1] < c[k * 3 + 1] - .2) { sueltos[k] = 1; break; }
      const C = costes(no, sueltos), l = []; for (let k = 0; k < n; k++) if (!no(k) && !R.fijo[k] && !(R.apoyo[k] && C[k] === 0) && C[k] > Math.max(M.vuelo, C0[k] * 1.2 + .8) * (1 + .07 * Math.max(0, c[k * 3 + 1] - q[1]))) l.push(k); if (!l.length) break; for (const k of l) { fuera.add(k); total.push(k); }
    } return total;
  }
  #cuerpo(i, l) {
    const { R, esc } = i, cm = [0, 0, 0], lo = [1e9, 1e9, 1e9], hi = [-1e9, -1e9, -1e9]; let vol = 0; for (const k of l) { const v = R.vol[k] + 1e-4; vol += v; for (let a = 0; a < 3; a++) cm[a] += R.c[k * 3 + a] * v; } for (let a = 0; a < 3; a++) cm[a] /= vol; const f0 = R.clase === 'planta' ? (l.length > 1 ? .62 : .5) : .90; for (const k of l) { const f = f0 === .90 ? .64 + .26 * lim(2 * R.vol[k] / (8 * R.h[k * 3] * R.h[k * 3 + 1] * R.h[k * 3 + 2] + 1e-6), 0, 1) : f0; for (let a = 0; a < 3; a++) { lo[a] = Math.min(lo[a], (R.c[k * 3 + a] - R.h[k * 3 + a] * f - cm[a]) * esc); hi[a] = Math.max(hi[a], (R.c[k * 3 + a] + R.h[k * 3 + a] * f - cm[a]) * esc); } }      // un trozo hueco o en ángulo usa una caja menor: así no parece flotar
    const x = cm[0] * esc, z = cm[2] * esc, c0 = [x * i.c + z * i.s, cm[1] * esc, -x * i.s + z * i.c], b = new Cuerpo(i.x + c0[0], i.y + c0[1], i.z + c0[2], i.rot, lo, hi, vol * esc ** 3, R.mat); b.c0 = c0; b.inst = i; b.piezas = l; b.gen = 0; return this.fisica.anadir(b);
  }
  #empujar(b, p, d, E) {
    const R = b.inst.R; for (const k of b.piezas) { const s = b.inst.sec[k]; if (s && !s.fase) s.vence = this.reloj + RESTAURA; } if (b.piezas.length > 1 && E > MAT[R.mat].hp * 1.4) { const l = this.#partir(b); for (const c of l) this.#empujon(c, p, d, E * .8); } else this.#empujon(b, p, d, E);
  }
  #empujon(b, p, d, E) { const v = Math.min(1400 * E ** 1.9 / b.m, 2.4 + 2.1 * E); b.despertar(); b.edad = Math.min(b.edad, 1); b.vx += d.x * v; b.vy += d.y * v + v * .2; b.vz += d.z * v; const x = b.x - p.x, z = b.z - p.z; b.wy += (z * d.x - x * d.z) * v * .4; b.wx += d.z * v * .3; b.wz -= d.x * v * .3; }
  /** Un bloque que choca fuerte se deshace en sus trozos, que siguen con el mismo movimiento. */
  #partir(b) {
    this.fisica.quitar(b); const r = []; for (const k of b.piezas) { const c = this.#cuerpo(b.inst, [k]), x = c.c0[0] - b.c0[0], y = c.c0[1] - b.c0[1], z = c.c0[2] - b.c0[2], [i, j, l, w] = b.q, tx = 2 * (j * z - l * y), ty = 2 * (l * x - i * z), tz = 2 * (i * y - j * x), X = x + w * tx + j * tz - l * ty, Y = y + w * ty + l * tx - i * tz, Z = z + w * tz + i * ty - j * tx; c.x = b.x + X; c.y = b.y + Y; c.z = b.z + Z; c.q = [...b.q]; c.vx = b.vx + b.wy * Z - b.wz * Y + X * .5; c.vy = b.vy + b.wz * X - b.wx * Z + .4; c.vz = b.vz + b.wx * Y - b.wy * X + Z * .5; c.wx = b.wx + az(-1.2, 1.2); c.wy = b.wy + az(-1.2, 1.2); c.wz = b.wz + az(-1.2, 1.2); c.gen = b.gen; c.edad = .2; c.esquinas(); r.push(c); } return r;
  }
  // ------------------------------------------------------------ pavimento
  /** Qué hay bajo los pies: textura y tono para que las losas levantadas sean del mismo suelo. */
  #suelo(x, z) {
    const { escena } = this.j, y = escena.altura(x, z, escena.ref + .4), o = escena.origen; if (o === 1) return { y, c: Math.abs(x) < 15.5 && Math.abs(z) < 13 ? 12 : 13, t: [1, 1, 1] }; if (o === 2) return { y, c: 14, t: [1, 1, 1] }; if (o && typeof o === 'object') return o.losa === undefined ? null : { y, c: LOSA[o.losa] ?? 13, t: [(o.tono >> 16) / 255, (o.tono >> 8 & 255) / 255, (o.tono & 255) / 255] };
    if (y < this.j.mundo.terreno.nivelAgua(x, z) + .1) return null; const g = this.g ??= Object.assign(document.createElement('canvas'), { width: 1, height: 1 }).getContext('2d', { willReadFrequently: true }), px = t => { const i = this.suelos[t].value.image, k = i.width / 1025; g.clearRect(0, 0, 1, 1); g.drawImage(i, Math.floor((x + 2050) / 4 * k), Math.floor((z + 2050) / 4 * k), 1, 1, 0, 0, 1, 1); return g.getImageData(0, 0, 1, 1).data; };
    const v = px('uVias'), q = px('uZonas'); if (v[0] / 255 * 32 < 5 || q[0] > 127) return { y, c: 14, t: [1, 1, 1] }; if (v[2] / 255 * 32 < 2) return { y, c: 1, t: [.80, .64, .46] }; if (q[1] > 120) return { y, c: 1, t: [.93, .84, .66] }; if (q[2] < 80) return { y, c: 1, t: [.92, .71, .50] }; const b = lim((q[2] / 255 - .54) / .32, 0, 1); return { y, c: 1, t: [.58 - .24 * b, .77 - .20 * b, .36 - .07 * b] };
  }
  crater(p, r, fuerza) {
    const { escena } = this.j, q = this.#suelo(p.x, p.z); if (!q || Math.abs(q.y - p.y) > .6 || !this.rotos.listo('pavimento_' + q.c)) return; const N = escena.normal(p.x, p.z, W, .8); if (N.y < .95) return;
    const borde = r => { for (let a = 0; a < 6.2; a += .785) if (Math.abs(escena.altura(p.x + Math.cos(a) * r, p.z + Math.sin(a) * r, p.y + .3) - q.y) > .10 + r * .06) return true; return false; }; while (r > .6 && borde(r)) r *= .8; if (r <= .6) return;      // no se sale de una acera ni se mete en un muro
    const L = [...this.I].filter(i => i.ent.suelo); for (const i of L) if (Math.hypot(i.x - p.x, i.z - p.z) < Math.max(i.esc, r) * .85) { const s = [...i.secs][0]; if (s && !s.fase) { s.vence = this.reloj + RESTAURA; if (r <= i.esc * 1.15) { for (const b of this.fisica.l) if (b.inst === i) { b.despertar(); b.vy += 3 * fuerza; } return; } } this.#cerrar(i); }
    if (L.length >= 8) { const v = L.reduce((a, b) => ([...a.secs][0]?.vence ?? 0) < ([...b.secs][0]?.vence ?? 0) ? a : b); if (this.I.has(v)) this.#cerrar(v); }
    const u = UV_LOSA[q.c] * r, e = { tipo: 'pavimento_' + q.c, x: p.x, y: q.y + .012, z: p.z, rot: az(0, 6.28), esc: r, cols: [], suelo: true, tinte: q.t }, R = this.rotos.listo(e.tipo), i = this.#abrir(e, [R.uv[0] * u, R.uv[1] * u, R.uv[2] * u]); if (!i) return; const s = { i, piezas: new Set(), imp: new Set(), fase: 0, vence: this.reloj + RESTAURA }; i.secs.add(s); i.pose = [];
    const Q = new THREE.Quaternion().setFromUnitVectors(ARRIBA, N), A = new THREE.Quaternion(), X = new THREE.Vector3(); for (let k = 0; k < i.n; k++) {
      i.sec[k] = s; s.piezas.add(k); this.#centro(i, k, V); const l = Math.hypot(V.x, V.z), w = l / r; if (k && w < .42 * fuerza + .12 && Math.random() < .8) { i.est[k] = 1; const b = this.#cuerpo(i, [k]), f = az(2.5, 5.5) * (.5 + .5 * fuerza), a = l > .05 ? 1 / l : 0; b.y += .08; b.vx = V.x * a * f * .55 + az(-.4, .4); b.vz = V.z * a * f * .55 + az(-.4, .4); b.vy = f; b.wx = az(-5, 5); b.wy = az(-2, 2); b.wz = az(-5, 5); continue; }
      // el resto se levanta por el borde de fuera, inclinado hacia el centro
      i.est[k] = 3; const g = k ? lim(.62 - Math.abs(w - .62), .08, .6) * az(.5, 1.05) * fuerza : 0; A.setFromAxisAngle(X.set(-V.z, 0, V.x).normalize(), k ? g : 0).premultiply(Q); const c = V.clone(); X.copy(V).applyQuaternion(A); i.pose[k] = { q: A.clone(), t: c.applyQuaternion(Q).sub(X).setY(c.y - X.y + (k ? g * .16 * r + .01 : .012)), e: 0, t0: k ? 0 : 0 };
    }
    i.sube = 0; this.pend = .1;
  }
  // ------------------------------------------------------------ polvo y partículas
  #polvo(mat, p, D, E, n) {
    const { fx } = this.j, f = Math.min(1, E / 7), c = COLOR[mat], k = fx.p.polvo / 44, m = n ?? V.copy(D).negate().clone(); for (let i = 0, t = Math.round((3 + 13 * f) * k); i < t; i++) { const a = az(.3, 1.2), l = 1 + 4.5 * f; fx.humo(V.set(p.x + m.x * .1 + az(-.25, .25), p.y + az(-.25, .3), p.z + m.z * .1 + az(-.25, .25)), W.set((m.x * .55 + az(-.8, .8)) * l * a, az(-.2, 1) * l * .5, (m.z * .55 + az(-.8, .8)) * l * a), az(.10, .20) + .22 * f * Math.random(), az(.5, 1.1), c, .9, 4.4); }
    if (mat === 'metal') for (let i = 0; i < 6; i++) fx.humo(p, W.set(m.x * 5 + az(-4, 4), az(0, 5), m.z * 5 + az(-4, 4)), .05, az(.15, .35), [1, .86, .45], 1, 2.5); else if (mat !== 'hoja') fx.escombros(p, m, Math.round(4 + 8 * f), 2 + 2 * f, this.j.escena.altura(p.x + m.x, p.z + m.z, p.y)); this.j.sonido.rotura(mat, .35 + .65 * f);
  }
  #choques(dt) {
    const { fx, sonido } = this.j; this.tPolvo -= dt; this.tSon -= dt; let n = 0; for (const [b, v, p, o] of [...this.fisica.choques]) {
      if (b.roto) continue; const R = b.inst.R, pp = V.set(p[0], p[1], p[2]).clone(); if (b.m > 120 && v > 4 && this.tPolvo <= 0 && n++ < 2) { this.tPolvo = .05; const t = Math.min(.5, .12 + b.r * .13); fx.humo(pp, W.set(az(-1, 1), az(.3, 1), az(-1, 1)), t, az(.5, 1), COLOR[R.mat], .85); if (b.m > 3000) fx.anilloPolvo(pp, b.r * .5, Math.round(5 * fx.p.polvo / 44) + 1, 2.4, t * .8); } if (b.m > 40 && v > 3.5 && this.tSon <= 0) { this.tSon = .07; const h = this.j.heroe.raiz.position; sonido.rotura(R.mat, Math.min(.8, b.m * v / 3e4 + .1) * Math.exp(-Math.hypot(p[0] - h.x, p[2] - h.z) / 30)); }
      const e = o?.dueno; if (e?.tipo && e !== b.inst.ent && b.gen < 1 && !(b.tg > this.reloj)) { const E = Math.min(3.2, b.m * v / 9500); if (E > .55) { b.tg = this.reloj + .5; const l = Math.hypot(b.vx, b.vy, b.vz) || 1; this.#recibir(e, pp, new THREE.Vector3(b.vx / l, b.vy / l, b.vz / l), E, .5 + E * .3, new THREE.Vector3(-b.vx / l, 0, -b.vz / l).normalize(), 1); } }
      if (b.piezas.length > 1 && v > MAT[R.mat].parte && this.fisica.activos + b.piezas.length < this.p.cuerpos * 1.25) { b.roto = true; this.#partir(b); }
    }
  }
  // ------------------------------------------------------------ restauración
  #dentro(i, p) { if (i.R.colFijo || i.ent.suelo) return false; for (const o of i.ent.cols) { if (p.y > o.y1 - .3 || p.y < o.y0 - 1.6) continue; const x = p.x - o.x, z = p.z - o.z; if (o.r !== undefined ? x * x + z * z < (o.r + .1) ** 2 : Math.abs(x * o.c - z * o.s) < o.hw + .06 && Math.abs(x * o.s + z * o.c) < o.hd + .06) return true; } return false; }
  #volver(s) {      // último segundo: cada trozo vuela a su sitio, primero los de abajo
    const i = s.i; s.fase = 1; s.t = 0; s.l = []; let y0 = 1e9, y1 = -1e9; const col = []; for (const b of this.fisica.l.filter(b => b.inst === i && b.piezas.some(k => s.piezas.has(k)))) { this.fisica.quitar(b); for (const k of b.piezas) { s.piezas.add(k); i.sec[k] = s; } }
    for (const k of s.piezas) { const e = i.est[k]; if (!e) continue; const j = (i.base + 8 + k * 2) * 4, d = this.rotos.d, y = i.R.c[k * 3 + 1]; y0 = Math.min(y0, y); y1 = Math.max(y1, y); const q = new THREE.Quaternion().fromArray(d, j + 4), c = this.#centro(i, k, V).clone(), a = c.clone().applyQuaternion(q); s.l.push({ k, y, c, a: [a.x + d[j] - c.x, a.y + d[j + 1] - c.y, a.z + d[j + 2] - c.z], e: Math.abs(d[j + 3]), q: q.toArray() }); i.est[k] = 2; if (i.cols && !i.cols[k] && i.R.choque[k]) { const [x, yy, z, a, b, c] = i.R.choque[k], o = { t: 0, x: i.x + (x * i.c + z * i.s) * i.esc, z: i.z + (-x * i.s + z * i.c) * i.esc, hw: a * i.esc, hd: c * i.esc, c: i.c, s: i.s, y0: i.y + (yy - b) * i.esc, y1: i.y + (yy + b) * i.esc, max: i.y + (yy + b) * i.esc, dueno: i.ent, pieza: k }; i.cols[k] = o; col.push(o); } }
    for (const o of s.l) { o.d = s.l.length > 1 && y1 > y0 ? (o.y - y0) / (y1 - y0) * .34 : 0; o.v = VUELTA - o.d - (s.l.length > 1 ? .02 : 0); } if (col.length) this.j.mundo.col.anadir(col); this.vuelven.add(s);
    if (s.l.length && !i.ent.suelo) { const e = i.ent, p = this.j.heroe.raiz.position; this.j.sonido.rehacer(Math.min(1, s.l.length / 20) * Math.exp(-Math.hypot((e.cx ?? e.x) - p.x, (e.cz ?? e.z) - p.z) / 30)); }
  }
  #regreso(s, dt) {
    const i = s.i; s.t += dt; for (const o of s.l) { const k = lim((s.t - o.d) / o.v, 0, 1), e = k < .5 ? 4 * k ** 3 : 1 - (2 - 2 * k) ** 3 / 2, r = 1 - e, a = o.q[3] < 0 ? -1 : 1, x = o.q[0] * r * a, y = o.q[1] * r * a, z = o.q[2] * r * a, w = o.q[3] * r * a + e, l = 1 / Math.hypot(x, y, z, w), alto = Math.sin(Math.PI * k) * Math.min(1.2, Math.hypot(...o.a) * .10); QA.set(x * l, y * l, z * l, w * l); const g = V.copy(o.c).applyQuaternion(QA); this.rotos.pieza(i.base, o.k, o.a[0] * r + o.c.x - g.x, o.a[1] * r + alto + o.c.y - g.y, o.a[2] * r + o.c.z - g.z, -(o.e * r + (i.ent.suelo && !o.k ? .001 : 1) * e), x * l, y * l, z * l, w * l); }
    for (const a of s.imp) this.rotos.radio(i.base, a, Math.max(0, this.rotos.d[(i.base + a * 2) * 4 + 3] * (1 - dt * 4))); if (s.t < VUELTA) return;
    for (const o of s.l) { i.est[o.k] = 0; this.rotos.pieza(i.base, o.k, 0, 0, 0, 1, 0, 0, 0, 1); } for (const k of s.piezas) { i.dano[k] = 0; i.sec[k] = null; } for (const a of s.imp) this.rotos.radio(i.base, a, 0); i.secs.delete(s); this.vuelven.delete(s); this.j.mundo.vRoto++; if (!i.secs.size) this.#cerrar(i);
  }
  // ------------------------------------------------------------ cada fotograma
  actualizar(dt, real) {
    const { heroe, objetos, mundo } = this.j, p = heroe.raiz.position, F = this.fisica; this.reloj += real;
    // al andar se apartan los escombros; con superfuerza salen despedidos
    for (const b of F.l) { const x = b.x - p.x, z = b.z - p.z, r = .42 + Math.min(b.rm * 1.1, 1.1); if (x * x + z * z > r * r || b.y - b.r > p.y + 1.7 || b.y + b.rm < p.y + .12 || b.espera > 0) continue; const l = Math.hypot(x, z) || .1, v = Math.max(1.2, heroe.mov.v * .9) * lim(900 / b.m, heroe.mov.fuerza ? .5 : .12, 1); if (heroe.mov.v < .3 && b.duerme) continue; b.despertar(); b.edad = Math.min(b.edad, 2); if ((b.vx * x + b.vz * z) / l < v) { b.vx = x / l * v; b.vz = z / l * v; b.vy += Math.min(2, v * .12); } }
    F.paso(dt); this.#choques(dt);
    for (const b of F.l) {
      if (b.duerme && !b.recien || b.espera > 0) continue; const [x, y, z, w] = b.q, [cx, cy, cz] = b.c0, tx = 2 * (y * cz - z * cy), ty = 2 * (z * cx - x * cz), tz = 2 * (x * cy - y * cx), i = b.inst, X = b.x - i.x - (cx + w * tx + y * tz - z * ty), Y = b.y - i.y - (cy + w * ty + z * tx - x * tz), Z = b.z - i.z - (cz + w * tz + x * ty - y * tx); for (const k of b.piezas) this.rotos.pieza(i.base, k, X, Y, Z, b.duerme ? 1 : -1, x, y, z, w); if (b.recien) { b.recien = false; this.pend = Math.max(this.pend, .3); }
      if (!b.duerme) for (const o of objetos.lista) { if (o.vida <= 0 || !o.duerme) continue; const dx = o.p.x - b.x, dy = o.p.y - b.y, dz = o.p.z - b.z, r = o.d.r + b.rm; if (dx * dx + dy * dy + dz * dz > r * r) continue; const v = Math.hypot(b.vx, b.vy, b.vz); if (v < 2) continue; const k = Math.min(1, b.m / 300); o.v.set(b.vx * k, Math.max(1.5, b.vy * k + 1.5), b.vz * k); o.w.set(b.vz * k, az(-2, 2), -b.vx * k); o.duerme = false; o.quieto = 0; }
    }
    for (const i of this.I) {
      if (i.sube !== undefined && i.sube < 1) { i.sube = Math.min(1, i.sube + dt * 9); const e = 1 - (1 - i.sube) ** 3; for (let k = 0; k < i.n; k++) { const o = i.pose[k]; if (!o || i.est[k] !== 3) continue; const w = 1 + (o.q.w - 1) * e, l = 1 / Math.hypot(o.q.x * e, o.q.y * e, o.q.z * e, w); this.rotos.pieza(i.base, k, o.t.x * e, o.t.y * e, o.t.z * e, k ? 1 : Math.max(.01, e), o.q.x * e * l, o.q.y * e * l, o.q.z * e * l, w * l); } }
      for (const s of i.secs) { if (s.fase || this.reloj < s.vence - VUELTA) continue; if ((i.cols || !i.R.colFijo && i.ent.cols.some(o => o.nada)) && this.#dentro(i, p)) { s.vence = this.reloj + VUELTA; continue; } s.vence = Math.max(s.vence, this.reloj + VUELTA); this.#volver(s); }      // si el jugador está dentro, espera a que salga
    }
    for (const s of [...this.vuelven]) this.#regreso(s, real);
    if (this.crecen.length) this.crecen = this.crecen.filter(c => { c.t += dt * 7; this.rotos.radio(c.i.base, c.a, c.r * Math.min(1, .25 + c.t)); return c.t < 1; });
    if (this.pend > 0 && (this.pend -= real) <= 0) mundo.vRoto++;      // las sombras fijas se rehacen cuando ha cambiado algo
    if ((this.tCarga -= real) < 0) this.#anticipar(p); this.rotos.actualizar(real);
  }
  /** Trae de antemano las fracturas de lo que rodea al jugador. */
  #anticipar(p) {
    this.tCarga = .35; if (this.rotos.pide.size > 1) return; const v = this.j.heroe.mov.v, D = new Map(), f = this.j.heroe.rumbo, x = p.x + Math.sin(f) * v * .7, z = p.z + Math.cos(f) * v * .7; for (const e of this.#cerca(x, z, 24)) { if (this.rotos.listo(e.tipo) || this.rotos.pide.has(e.tipo)) continue; const d = Math.hypot((e.cx ?? e.x) - x, (e.cz ?? e.z) - z) - e.radio; if (d < (D.get(e.tipo) ?? 1e9)) D.set(e.tipo, d); } for (const [t] of [...D].sort((a, b) => a[1] - b[1]).slice(0, 2)) this.rotos.cargar(t);
  }
}
const QA = new THREE.Quaternion(), ARRIBA = new THREE.Vector3(0, 1, 0), ABAJO = new THREE.Vector3(0, -1, 0);
function rayoCuerpo(b, o, d, largo) { const O = b.local(o.x - b.x, o.y - b.y, o.z - b.z, [0, 0, 0]), D = b.local(d.x, d.y, d.z, S); let t0 = 0, t1 = largo; for (let q = 0; q < 3; q++) { if (Math.abs(D[q]) < 1e-7) { if (O[q] < b.lo[q] || O[q] > b.hi[q]) return null; continue; } const u = (b.lo[q] - O[q]) / D[q], v = (b.hi[q] - O[q]) / D[q]; t0 = Math.max(t0, Math.min(u, v)); t1 = Math.min(t1, Math.max(u, v)); if (t0 > t1) return null; } return t0; }
