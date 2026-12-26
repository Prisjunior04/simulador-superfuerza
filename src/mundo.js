// Mundo abierto: carga y descarga sectores de 256 m según dónde está el jugador y hacia dónde va,
// elige el nivel de detalle de cada pieza y responde a las consultas de suelo, choque y sol.
import * as THREE from 'three';
import { Colision, colocar, losa, ESCALON } from './colision.js';
import { Terreno } from './terreno.js';
import { Modulos } from './modulos.js';
import { SombraMundo } from './sombra_mundo.js';
import { matMundo, matMarca, matPie } from './mundo_mat.js';
import { U } from './materiales.js';

const CELDA = 64, ARBOL = /^(pino|pino_alto|abeto_nieve|roble|arbol|otono|abedul|cerezo|jacaranda|palmera)$/, FR = new THREE.Frustum(), PV = new THREE.Matrix4(), PR = new THREE.Matrix4();
const CODIGO = { 0: 0, 1: 1, 7: 12, 8: 13, 9: 14 }, ESCALA = { 0: 1, 1: .3, 12: .33, 13: 1 / 2.6, 14: .2 };
export const LIMITE = 1985;
export class Mundo {
  constructor(R, terreno, gltf, url, plaza) {
    const d = this.d = R.mundo; this.url = url; this.terreno = terreno; this.col = new Colision(); this.mod = new Modulos(d.tipos, gltf, url); this.grupo = new THREE.Group(); this.grupo.add(terreno.grupo, this.mod.grupo); this.S = new Map(); this.cola = []; this.version = 0; this.vRoto = 0; this.dibujadas = 0; this.zona = ''; this.f = { radio: 640, lod: 1, vista: 1, plaza: 240 }; this.ultima = { v: -1 };
    this.existe = new Set(d.sectores); this.mSuelo = matMundo({ suelto: true }); this.mMarca = matMarca(); this.mPie = matPie(); this.idPieza = 0;
    // plaza original: sus fachadas ya tienen azotea que se puede pisar
    this.col.anadir(this.plazaCol = d.plaza.map(([x, z, hw, hd, y0, y1, g, t, a, b]) => ({ t, x, z, hw, hd, c: Math.cos(g), s: Math.sin(g), y0, y1, a, b, max: y1 + (t === 1 ? a : t === 2 ? b : 0), dueno: 'plaza' })));
    this.lejos = Object.entries(d.lejos).map(([k, i]) => { const [a, b] = k.split('_').map(Number); return { k, ...this.#piezas(i, a, b, true) }; }); this.sombras = new SombraMundo(this, plaza); this.#siluetaPlaza(d.plaza);
  }
  calidad(p) { this.f = { radio: p.carga, lod: p.lodMundo, vista: p.vista, plaza: p.plaza }; this.ultima.v = -1; this.terreno.calidad(p); this.sombras.calidad(p); }
  /** Convierte los números del sector en búferes listos para copiar, agrupados por celdas de 64 m. */
  #piezas(i, a, b, lejos = false) {
    const ox = a * 256 - 2048, oz = b * 256 - 2048, C = new Map(), lista = []; let cx0 = 1e9, cx1 = -1e9, cy0 = 1e9, cy1 = -1e9, cz0 = 1e9, cz1 = -1e9;
    for (const [t, v] of Object.entries(i)) {
      const P = this.mod.P[t]; if (!P) { console.error('Módulo desconocido ' + t); continue; }
      for (let q = 0; q < v.length; q += 6) {
        const x = ox + v[q] / 100, y = v[q + 1] / 100, z = oz + v[q + 2] / 100, rot = v[q + 3] / 10 * Math.PI / 180, esc = v[q + 4] / 100, col = v[q + 5], e = Math.abs(esc), k = lejos ? 0 : (Math.floor(x / CELDA) + 64) * 256 + Math.floor(z / CELDA) + 64; let c = C.get(k); if (!c) C.set(k, c = { G: new Map(), x0: 1e9, x1: -1e9, y0: 1e9, y1: -1e9, z0: 1e9, z1: -1e9 });
        const r = P.r * e; c.x0 = Math.min(c.x0, x - r); c.x1 = Math.max(c.x1, x + r); c.z0 = Math.min(c.z0, z - r); c.z1 = Math.max(c.z1, z + r); c.y0 = Math.min(c.y0, y + P.cy * e - r); c.y1 = Math.max(c.y1, y + P.cy * e + r); let g = c.G.get(P); if (!g) c.G.set(P, g = []); if (!lejos) lista.push([P, x, y, z, rot, e, g, g.length]); g.push(x, y, z, rot, (col >> 16) / 255, (col >> 8 & 255) / 255, (col & 255) / 255, esc);
      }
    }
    const celdas = [...C.values()].map(c => { cx0 = Math.min(cx0, c.x0); cx1 = Math.max(cx1, c.x1); cy0 = Math.min(cy0, c.y0); cy1 = Math.max(cy1, c.y1); cz0 = Math.min(cz0, c.z0); cz1 = Math.max(cz1, c.z1); return { x: (c.x0 + c.x1) / 2, y: (c.y0 + c.y1) / 2, z: (c.z0 + c.z1) / 2, r: Math.hypot(c.x1 - c.x0, c.y1 - c.y0, c.z1 - c.z0) / 2, G: [...c.G].map(([P, l]) => ({ P, A: l.A = new Float32Array(l) })) }; });
    return { celdas, lista, x: (cx0 + cx1) / 2, y: (cy0 + cy1) / 2, z: (cz0 + cz1) / 2, r: Math.hypot(cx1 - cx0, cy1 - cy0, cz1 - cz0) / 2 };
  }
  // ------------------------------------------------------------ carga por sectores
  async #traer(k) { const s = { k, estado: 'pide', mallas: [], cols: [] }; this.S.set(k, s); try { const r = await fetch(this.url(`mundo/sectores/s_${k}.json`)); if (!r.ok) throw new Error(r.status); s.d = await r.json(); s.estado = 'llego'; this.cola.push(s); } catch (e) { s.estado = 'fallo'; s.otra = performance.now() + 3000; } }
  #montar(s) {      // tres pasos en fotogramas distintos: piezas, choques y suelos
    const [a, b] = s.k.split('_').map(Number);
    if (s.estado === 'llego') {
      Object.assign(s, this.#piezas(s.d.i, a, b)); s.estado = 'piezas'; return false;
    }
    if (s.estado === 'piezas') {
      s.entidades = []; s.matas = [];      // matas = plantas sin choque: también se pueden arrancar
      for (const [P, x, y, z, rot, e, g, k] of s.lista) { const ent = { id: this.idPieza++, tipo: P.k, x, y, z, rot, esc: e, sector: s.k, radio: P.r * e, alto: y + P.alto * e, A: g.A, k, cols: [] }; if (!P.m.b.length && !P.m.c.length) { if (P.k !== 'alcorque') s.matas.push(ent); continue; } s.entidades.push(ent); const n = s.cols.length; colocar(P.m, x, y, z, rot, e, s.cols, ent); ent.cols = s.cols.slice(n); }
      const L = s.d.s; for (let i = 0; i < L.length; i += 9) s.cols.push(Object.assign(losa(L[i] / 100, L[i + 1] / 100, L[i + 2] / 100, L[i + 3] / 100, (L[i + 4] - Math.max(60, L[i + 5])) / 100, L[i + 4] / 100), { losa: L[i + 6], tono: L[i + 7] })); this.col.anadir(s.cols); s.estado = 'medio'; return false;
    }
    this.#suelos(s); s.d = s.lista = null; s.estado = 'listo'; this.version++; return true;
  }
  #suelos(s) {
    const P = [], N = [], C = [], T = [], I = [], cara = (p, n, col, cod, uv) => { const b = P.length / 3; for (let i = 0; i < 4; i++) { P.push(...p[i]); N.push(...n); C.push(col[0], col[1], col[2], (cod + .5) / 16 * 255); T.push(...uv[i]); } I.push(b, b + 1, b + 2, b, b + 2, b + 3); };
    const L = s.d.s; for (let i = 0; i < L.length; i += 9) {
      const [x0, z0, x1, z1, y, prof] = [0, 1, 2, 3, 4, 5].map(q => L[i + q] / 100), cod = CODIGO[L[i + 6]] ?? 0, k = ESCALA[cod], h = L[i + 7], col = [h >> 16, h >> 8 & 255, h & 255], w = L[i + 8] ? .28 : 0, m = [226, 220, 212], plano = (a, b, c, d, co, cd, kk) => cara([[a, y, b], [a, y, d], [c, y, d], [c, y, b]], [0, 1, 0], co, cd, [[a * kk, b * kk], [a * kk, d * kk], [c * kk, d * kk], [c * kk, b * kk]]);
      plano(x0 + w, z0 + w, x1 - w, z1 - w, col, cod, k); if (w) { plano(x0, z0, x1, z0 + w, m, 1, .4); plano(x0, z1 - w, x1, z1, m, 1, .4); plano(x0, z0 + w, x0 + w, z1 - w, m, 1, .4); plano(x1 - w, z0 + w, x1, z1 - w, m, 1, .4); }
      const yb = y - prof, lado = (a, b, c, d, n) => { const l = Math.hypot(c - a, d - b); cara([[a, y, b], [a, yb, b], [c, yb, d], [c, y, d]], n, w ? [205, 198, 192] : col, 1, [[0, y * .4], [0, yb * .4], [l * .4, yb * .4], [l * .4, y * .4]]); }; lado(x0, z1, x1, z1, [0, 0, 1]); lado(x1, z0, x0, z0, [0, 0, -1]); lado(x1, z1, x1, z0, [1, 0, 0]); lado(x0, z0, x0, z1, [-1, 0, 0]);
    }
    const geo = (p, i, extra = {}) => { const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(p, 3)); for (const [k, v] of Object.entries(extra)) g.setAttribute(k, v); g.setIndex(i); g.computeBoundingSphere(); return g; }, malla = (g, m, o) => { const q = new THREE.Mesh(g, m); q.matrixAutoUpdate = false; q.renderOrder = o; this.grupo.add(q); s.mallas.push(q); };
    if (I.length) malla(geo(P, I, { normal: new THREE.Float32BufferAttribute(N, 3), color: new THREE.BufferAttribute(new Uint8Array(C), 4, true), uv: new THREE.Float32BufferAttribute(T, 2) }), this.mSuelo, 2);
    const Q = [], J = [], K = s.d.m; for (let i = 0; i < K.length; i += 6) { if (K[i + 5]) continue; const [x0, z0, x1, z1, y] = [0, 1, 2, 3, 4].map(q => K[i + q] / 100), b = Q.length / 3; Q.push(x0, y, z0, x0, y, z1, x1, y, z1, x1, y, z0); J.push(b, b + 1, b + 2, b, b + 2, b + 3); } if (J.length) malla(geo(Q, J), this.mMarca, 4);
    // franja oscura al pie de lo que se apoya en un suelo llano
    const F = [], V = [], W = []; for (const [Pz, x, y, z, rot, e] of s.lista) {
      if (/natura|puentes|arena/.test(Pz.m.p) || Pz.k === 'muelle') continue; const ed = /ciudad|centro|casas|industria/.test(Pz.m.p), an = ed && Pz.alto > 3.5 ? 1.15 : .34, c = Math.cos(rot), q = Math.sin(rot);
      for (const [cx, cz, hw, hd, y0, y1, g] of Pz.m.b) { if (y0 > .4 || y1 < .4 || g) continue; const pt = (sx, sz, k) => { const lx = (cx + sx * (hw + (k ? 0 : an))) * e, lz = (cz + sz * (hd + (k ? 0 : an))) * e; F.push(x + lx * c + lz * q, y + .012, z - lx * q + lz * c); V.push(k, 0); }, b = F.length / 3; for (const [sx, sz] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) { pt(sx * (1 - .06 / hw), sz * (1 - .06 / hd), 1); pt(sx, sz, 0); } for (let i = 0; i < 4; i++) { const m = b + i * 2, n = b + (i + 1) % 4 * 2; W.push(m, m + 1, n + 1, m, n + 1, n); } if (!ed) { W.push(b, b + 2, b + 4, b, b + 4, b + 6); } }
    } if (W.length) malla(geo(F, W, { uv: new THREE.Float32BufferAttribute(V, 2) }), this.mPie, 5);
  }
  #soltar(s) { this.S.delete(s.k); this.col.quitar(s.cols); for (const m of s.mallas) { this.grupo.remove(m); m.geometry.dispose(); } const i = this.cola.indexOf(s); if (i >= 0) this.cola.splice(i, 1); this.version++; this.alSoltar?.(s); }
  #dist(k, x, z) { const [a, b] = k.split('_').map(Number), ox = a * 256 - 2048, oz = b * 256 - 2048; return Math.hypot(Math.max(ox - x, 0, x - ox - 256), Math.max(oz - z, 0, z - oz - 256)); }
  dist(k, x, z) { return this.#dist(k, x, z); }
  /** p = jugador, v = velocidad: pide antes lo que queda por delante. */
  actualizar(p, v) {
    const R = this.f.radio, ax = p.x + v.x * 5, az = p.z + v.z * 5, quiere = []; const i0 = Math.floor((Math.min(p.x, ax) - R + 2048) / 256), i1 = Math.floor((Math.max(p.x, ax) + R + 2048) / 256), j0 = Math.floor((Math.min(p.z, az) - R + 2048) / 256), j1 = Math.floor((Math.max(p.z, az) + R + 2048) / 256);
    for (let i = i0; i <= i1; i++) for (let j = j0; j <= j1; j++) { const k = i + '_' + j; if (!this.existe.has(k)) continue; const d = Math.min(this.#dist(k, p.x, p.z), this.#dist(k, ax, az)); if (d > R) continue; const s = this.S.get(k); if (!s) quiere.push([d, k]); else if (s.estado === 'fallo' && performance.now() > s.otra) { this.S.delete(k); quiere.push([d, k]); } }
    const pedidos = [...this.S.values()].filter(s => s.estado === 'pide').length; quiere.sort((a, b) => a[0] - b[0]).slice(0, Math.max(0, 6 - pedidos)).forEach(([, k]) => this.#traer(k));
    for (const s of [...this.S.values()]) if (s.estado !== 'pide' && this.#dist(s.k, p.x, p.z) > R + 170 && this.#dist(s.k, ax, az) > R + 60) this.#soltar(s);
    if (this.cola.length) { this.cola.sort((a, b) => this.#dist(a.k, p.x, p.z) - this.#dist(b.k, p.x, p.z)); if (this.#montar(this.cola[0])) this.cola.shift(); }
  }
  /** Espera a tener montado lo que rodea al punto (inicio y viajes). */
  async preparar(p, radio = 200, aviso = () => {}) { const V0 = { x: 0, z: 0 }; for (let i = 0; i < 1500; i++) { this.actualizar(p, V0); const t = [...this.existe].filter(k => this.#dist(k, p.x, p.z) <= radio), n = t.filter(k => this.S.get(k)?.estado === 'listo').length; aviso(n / Math.max(1, t.length)); if (n === t.length) return; await new Promise(r => setTimeout(r, this.cola.length ? 0 : 15)); } }
  // ------------------------------------------------------------ qué se dibuja
  #recorrer(cel, c, planos, fLod, fVista, dibuja) {
    for (const q of cel) {
      let dentro = !planos; if (planos) { dentro = true; let fuera = false; for (const n of planos) { const d = n.normal.x * q.x + n.normal.y * q.y + n.normal.z * q.z + n.constant; if (d < -q.r) { fuera = true; break; } if (d < q.r) dentro = false; } if (fuera) continue; }
      const dc = Math.max(0, Math.hypot(q.x - c.x, q.y - c.y, q.z - c.z) - q.r);
      for (const { P, A } of q.G) {
        if (!P.L || dc > P.lejos * fVista) continue; const l0 = P.lod.length > 0 ? (P.lod[0] * fLod) ** 2 : 1e18, l1 = P.lod.length > 1 ? (P.lod[1] * fLod) ** 2 : 1e18, lm = (P.lejos * fVista) ** 2;
        for (let k = 0; k < A.length; k += 8) {
          if (!A[k + 7]) continue;      // está roto: lo dibuja destruccion.js
          const x = A[k], z = A[k + 2], e = Math.abs(A[k + 7]), y = A[k + 1] + P.cy * e, r = P.r * e; if (!dentro) { let f = false; for (const n of planos) if (n.normal.x * x + n.normal.y * y + n.normal.z * z + n.constant < -r) { f = true; break; } if (f) continue; }
          const dx = x - c.x, dz = z - c.z, h = c.y - A[k + 1], dy = h < 0 ? h : h > P.alto * e ? h - P.alto * e : 0, d = dx * dx + dy * dy + dz * dz; if (d > lm) continue; dibuja(P, A, k, d < l0 ? 0 : d < l1 ? 1 : 2);
        }
      }
    }
  }
  dibujar(cam) {
    // con la cámara casi quieta la selección anterior sigue valiendo: se eligió con un poco de margen alrededor
    const c = cam.position, e = cam.matrixWorld.elements, u = this.ultima, lejosPlaza = Math.hypot(c.x, c.z) > this.f.plaza; this.terreno.actualizar(cam); this.silueta.visible = lejosPlaza;
    const ver = this.version + this.vRoto; if (u.v === ver && Math.abs(u.fov - cam.fov) < 1 && u.a === cam.aspect && (c.x - u.x) ** 2 + (c.y - u.y) ** 2 + (c.z - u.z) ** 2 < .25 && e[8] * u.dx + e[9] * u.dy + e[10] * u.dz > .9998) return lejosPlaza;
    Object.assign(u, { v: ver, fov: cam.fov, a: cam.aspect, x: c.x, y: c.y, z: c.z, dx: e[8], dy: e[9], dz: e[10] }); PR.copy(cam.projectionMatrix); PR.elements[0] *= .92; PR.elements[5] *= .92; const F = FR.setFromProjectionMatrix(PV.multiplyMatrices(PR, cam.matrixWorldInverse)).planes.slice(0, 5); for (const k in this.mod.P) { const L = this.mod.P[k].L; if (L) for (const l of L) l.n = 0; } let n = 0;
    const poner = (P, A, k, l) => { P.L[Math.min(l, P.n - 1)].poner(A, k); n++; }, ultimo = (P, A, k) => { P.L[P.n - 1].poner(A, k); n++; };
    for (const s of this.S.values()) if (s.celdas && s.estado === 'listo') this.#recorrer(s.celdas, c, F, this.f.lod, this.f.vista, poner);
    for (const s of this.lejos) if (this.S.get(s.k)?.estado !== 'listo') this.#recorrer(s.celdas, c, F, 1, 1.6, ultimo);
    for (const k in this.mod.P) { const L = this.mod.P[k].L; if (L) for (const l of L) l.listo(); } this.dibujadas = n; return lejosPlaza;
  }
  /** Piezas que proyectan sombra dentro del radio pedido. */
  lotesSombra(c, radio, lejana) {
    const usados = new Set(), Q = { x: 0, y: 0, z: 0 }; for (const k in this.mod.P) { const P = this.mod.P[k]; if (P.S) { P.S.n = 0; P.S2.n = 0; } }
    const poner = (P, A, k) => { if (P.alto < (lejana ? 4 : .75) || P.k === 'valla') return; const e = Math.abs(A[k + 7]), r = P.alto * e * 1.1 + P.r * e, dx = A[k] - c.x, dz = A[k + 2] - c.z; if (dx * dx + dz * dz > (radio + r) ** 2) return; const l = lejana ? P.S2 : P.S; l.poner(A, k); usados.add(l); }; Object.assign(Q, c);
    for (const s of this.S.values()) if (s.estado === 'listo') this.#recorrer(s.celdas, Q, null, 1, 1e3, poner); if (lejana) for (const s of this.lejos) if (this.S.get(s.k)?.estado !== 'listo') this.#recorrer(s.celdas, Q, null, 1, 1e3, poner); return [...usados, ...this.rotos?.lotes() ?? []];
  }
  #siluetaPlaza(cajas) {
    const P = [], N = [], C = [], T = [], I = [], tono = [[250, 236, 212], [238, 206, 178], [214, 226, 236], [246, 224, 190]]; cajas.forEach(([x, z, w, d, y0, y1, g, t, a, b], n) => {
      const c = tono[n % 4], q = (p, nn, cod, uv) => { const i = P.length / 3; p.forEach((v, j) => { P.push(...v); N.push(...nn); C.push(...(cod ? c : t === 2 ? [205, 112, 84] : [206, 196, 188]), (cod + .5) / 16 * 255); T.push(...uv[j]); }); I.push(i, i + 1, i + 2, i, i + 2, i + 3); }, X = [x - w, x + w], Z = [z - d, z + d], u = Math.round(w / 1.2), v = Math.round(d / 1.2), h = Math.round(y1 / 3.2), uv = k => [[0, h], [0, 0], [k, 0], [k, h]];
      q([[X[0], y1, Z[1]], [X[0], y0, Z[1]], [X[1], y0, Z[1]], [X[1], y1, Z[1]]], [0, 0, 1], 11, uv(u)); q([[X[1], y1, Z[0]], [X[1], y0, Z[0]], [X[0], y0, Z[0]], [X[0], y1, Z[0]]], [0, 0, -1], 11, uv(u)); q([[X[1], y1, Z[1]], [X[1], y0, Z[1]], [X[1], y0, Z[0]], [X[1], y1, Z[0]]], [1, 0, 0], 11, uv(v)); q([[X[0], y1, Z[0]], [X[0], y0, Z[0]], [X[0], y0, Z[1]], [X[0], y1, Z[1]]], [-1, 0, 0], 11, uv(v));
      if (t === 2) { const r = Math.min(a, w - .01, d - .01), y = y1 + b, A = [[X[0], y1, Z[1]], [X[1], y1, Z[1]], [X[1], y1, Z[0]], [X[0], y1, Z[0]]], B = [[X[0] + r, y, Z[1] - r], [X[1] - r, y, Z[1] - r], [X[1] - r, y, Z[0] + r], [X[0] + r, y, Z[0] + r]], nn = [[0, .7, .7], [.7, .7, 0], [0, .7, -.7], [-.7, .7, 0]], o = [[0, 0], [0, 0], [0, 0], [0, 0]]; for (let i = 0; i < 4; i++) q([A[i], A[(i + 1) % 4], B[(i + 1) % 4], B[i]], nn[i], 0, o); q(B, [0, 1, 0], 0, o); } else q([[X[0], y1, Z[1]], [X[1], y1, Z[1]], [X[1], y1, Z[0]], [X[0], y1, Z[0]]], [0, 1, 0], 0, [[0, 0], [0, 0], [0, 0], [0, 0]]);
    });
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); g.setAttribute('normal', new THREE.Float32BufferAttribute(N, 3)); g.setAttribute('color', new THREE.BufferAttribute(new Uint8Array(C), 4, true)); g.setAttribute('uv', new THREE.Float32BufferAttribute(T, 2)); g.setIndex(I); this.silueta = new THREE.Mesh(g, this.mSuelo); this.silueta.matrixAutoUpdate = false; this.silueta.visible = false; this.grupo.add(this.silueta);
  }
  // ------------------------------------------------------------ consultas
  nombreZona(x, z) { return this.d.zonas.find(([, a, b, c, d]) => x >= a && x < c && z >= b && z < d)?.[0] ?? ''; }
  /** Piezas (edificios, árboles, coches…) alrededor de un punto. Las usa destruccion.js. */
  entidades(x, z, r) { const l = []; for (const s of this.S.values()) if (s.entidades && this.#dist(s.k, x, z) <= r) for (const e of s.entidades) if ((e.x - x) ** 2 + (e.z - z) ** 2 <= r * r) l.push(e); return l; }
  enSol(x, y, z) { const s = U.uSol.value; for (let i = 1, t = 1.2; i < 34; i++, t += .8 + i * .16) if (this.col.ocupado(x + s.x * t, y + 1 + s.y * t, z + s.z * t)) return 0; return 1; }
}
export { ESCALON };
