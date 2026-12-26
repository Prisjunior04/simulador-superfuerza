// Plaza: asigna materiales, cielo, sombra dinámica y consultas de colisión.
import * as THREE from 'three';
import { sectores } from './lod.js';
import { Instancias } from './instancias.js';
import { U, matEscenario, matFollaje, matCielo, matProfundidad } from './materiales.js';

import { LIMITE } from './mundo.js';

export const CAPA_SOMBRA = 1;
export class Escena {
  constructor(R) {
    this.scene = new THREE.Scene(); this.datos = R.datos; this.ref = R.datos.suelo; this.origen = 0; this.tope = this.sube = 0;
    for (const k of Object.keys(R.datos.instancias)) if (/^(fondo_|torre_|valla)/.test(k)) delete R.datos.instancias[k];      // los decorados del fondo ahora son ciudad de verdad
    this.#obstaculos(R.datos); this.sol = R.mapaSol; U.uSol.value.fromArray(R.datos.sol).normalize(); const T = R.tex;
    const tipo = { vidrio: 'vidrio', farol: 'farol', madera: 'madera' }, mapas = { adoquin: T.adoquin, acera: T.acera, asfalto: T.asfalto, ladrillo: T.ladrillo, revoque: T.revoque, mosaico: T.mosaico, letreros: T.letreros, teja: T.teja, madera: T.revoque };
    this.inst = new Instancias(R.plaza.scene, R.datos, T); this.scene.add(this.inst.grupo);
    R.plaza.scene.updateMatrixWorld(true); const mallas = []; R.plaza.scene.traverse(o => o.isMesh && mallas.push(o)); const cache = {}, enteros = [];
    for (const o of mallas) {
      const n = o.material.name; let raiz = o; while (raiz.parent && raiz.parent !== R.plaza.scene) raiz = raiz.parent; const grupo = raiz.name;
      const luz = grupo === 'suelo' ? T.luz_suelo : grupo === 'edificios' ? T.luz_edificios : null, k = n + '|' + (luz ? grupo : '');
      o.material = cache[k] ??= n === 'hojas' ? matFollaje(T.hojas) : matEscenario({ mapa: mapas[n] ?? null, luz, tipo: tipo[n] ?? 'liso' });
      if (n === 'hojas') { this.#barajar(o.geometry); this.hojas = sectores(o, 6); this.hojasPlaza = [...this.hojas]; } else if (grupo === 'edificios') { enteros.push(o); (this.edificios ??= []).push(o, ...sectores(o)); } else o.matrixAutoUpdate = false;
    }
    this.scene.add(R.plaza.scene); this.plaza = R.plaza.scene; this.fachadas = enteros.map(o => ({ geometry: o.geometry, matrixWorld: o.matrixWorld.clone(), material: matProfundidad })); for (const m of this.inst.follaje) this.#barajar(m.geometry); this.hojas.push(...this.inst.follaje); for (const m of this.hojas) m.userData.total = m.geometry.index.count;
    const cielo = new THREE.Mesh(new THREE.SphereGeometry(1, 32, 20), matCielo(T.cielo)); cielo.frustumCulled = false; cielo.renderOrder = 5; this.scene.add(cielo);
    // sombra dinámica propia: solo la proyectan el héroe y los objetos, sigue al jugador
    this.camS = new THREE.OrthographicCamera(-4.2, 4.2, 4.2, -4.2, .5, 34); this.camS.layers.set(CAPA_SOMBRA); this.centroS = new THREE.Vector3();
  }
  #barajar(g) {       // reordena las hojas para poder dibujar solo una fracción sin dejar huecos visibles
    const i = g.index.array, q = i.length / 6, a = Array.from({ length: q }, (_, k) => k); let s = 7; for (let k = q - 1; k > 0; k--) { s = (s * 16807) % 2147483647; const j = s % (k + 1);[a[k], a[j]] = [a[j], a[k]]; }
    const n = new i.constructor(i.length); a.forEach((v, k) => { for (let z = 0; z < 6; z++) n[k * 6 + z] = i[v * 6 + z]; }); g.index.array.set(n); g.index.needsUpdate = true;
  }
  calidad(p) {
    this.rt?.dispose(); const n = p.sombra, d = new THREE.DepthTexture(n, n, THREE.UnsignedIntType); d.minFilter = d.magFilter = THREE.NearestFilter;
    this.rt = new THREE.WebGLRenderTarget(n, n, { depthTexture: d, minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter, generateMipmaps: false }); U.uSombraTex.value = d; U.uSombraPx.value = 1 / n;
    for (const m of this.hojas) m.geometry.setDrawRange(0, Math.floor(m.userData.total * p.follaje / 6) * 6); this.lod = p.lod;
  }
  sombra(renderer, foco, escombros = null) {
    // se ancla a texeles enteros para que el borde de la sombra no tiemble al andar
    const c = this.camS, s = U.uSol.value; c.position.copy(foco).addScaledVector(s, 16); c.lookAt(foco); c.updateMatrixWorld(); const t = 8.4 / this.rt.width, m = c.matrixWorld.elements, x = c.position.dot(V.set(m[0], m[1], m[2])), y = c.position.dot(W.set(m[4], m[5], m[6]));
    c.position.addScaledVector(V, Math.round(x / t) * t - x).addScaledVector(W, Math.round(y / t) * t - y); c.updateMatrixWorld(); U.uSombraMat.value.multiplyMatrices(c.projectionMatrix, c.matrixWorldInverse);
    const sc = this.scene; sc.overrideMaterial = matProfundidad; renderer.setRenderTarget(this.rt); renderer.clear(); renderer.render(sc, c); sc.overrideMaterial = null;
    if (escombros) { const a = renderer.autoClear; renderer.autoClear = false; renderer.render(escombros, c); renderer.autoClear = a; } renderer.setRenderTarget(null);      // los trozos en el aire también dan sombra junto al héroe
  }
  enSol(x, z, y = this.ref) {       // 0 = a la sombra de un edificio, 1 = a pleno sol
    if (this.mundo && (Math.abs(x) > 26.5 || Math.abs(z) > 26.5 || y > 3)) return this.mundo.enSol(x, y, z);
    const { w, h, d } = this.sol, [ax, az] = this.datos.mapa_sol, u = (x / ax + .5) * w - .5, v = (z / az + .5) * h - .5, i = Math.floor(u), j = Math.floor(v), f = u - i, g = v - j, q = (a, b) => d[(Math.min(h - 1, Math.max(0, b)) * w + Math.min(w - 1, Math.max(0, a))) * 4] / 255;
    return (q(i, j) * (1 - f) + q(i + 1, j) * f) * (1 - g) + (q(i, j + 1) * (1 - f) + q(i + 1, j + 1) * f) * g;
  }
  /** Suelo bajo (x, z) para algo que está a la altura y: terreno, aceras, azoteas, rampas y puentes. */
  altura(x, z, y = this.ref) {
    let h = this.base(x, z);
    const s = this.mundo.col.apoyo(x, z, y); if (s > h) { h = s; this.origen = this.mundo.col.toca; } return h;
  }
  /** Suelo sin contar lo construido encima: terreno, o el pavimento de la plaza. */
  base(x, z) {
    let h = this.mundo.terreno.altura(x, z); this.origen = 0;
    if (x > -58 && x < 58 && z > -62 && z < 24.3) { h = this.datos.suelo; this.origen = 1; for (const [a, b, c, d] of this.datos.calzadas) if (x > a && x < c && z > b && z < d) { h = 0; this.origen = 2; break; } }
    return h;
  }
  /** Inclinación del suelo: normal en el punto. */
  normal(x, z, n, e = .35) { const y = this.ref, a = this.altura(x - e, z, y), b = this.altura(x + e, z, y), c = this.altura(x, z - e, y), d = this.altura(x, z + e, y); return n.set(Math.abs(a - b) > 1 ? 0 : a - b, 2 * e, Math.abs(c - d) > 1 ? 0 : c - d).normalize(); }
  /** Obstáculos en listas planas: [x0, z0, x1, z1, alto] y [x, z, radio, alto]. El alto deja saltar por encima de lo bajo. */
  #obstaculos(d) {
    const altoCaja = ([a, b, c, e]) => { const l = Math.max(c - a, e - b), g = Math.min(c - a, e - b); return g < 1 ? 1 : l < 4 ? 3.2 : 99; }, altoCirculo = r => r === .14 ? .95 : r === .30 ? 1.35 : r === .36 ? 1.1 : r === .5 ? 2.4 : r === 1.65 ? 1 : r === .28 ? 4.6 : 3.4;      // bolardo, papelera, buzón, mesa, jardinera, farola, árbol
    this.cj = new Float32Array(d.cajas.filter(c => altoCaja(c) < 99).flatMap(c => [...c, d.suelo + altoCaja(c)])); this.ci = new Float32Array([...d.circulos.filter(c => c[2] === 1.65).flatMap(([x, z]) => [x, z, .3, 3.8]), ...d.circulos.flatMap(([x, z, r]) => [x, z, r, d.suelo + (r === .3 && (Math.abs(x) > 24 || Math.abs(z) === 23) ? 3.4 : altoCirculo(r))])]);
  }
  /** Empuja un círculo fuera de los obstáculos fijos. Devuelve true si chocó. y = pies de quien choca: lo que queda por debajo no estorba y lo que cuelga por encima tampoco. En this.tope queda la altura del último obstáculo tocado. */
  chocar(p, r, soloMuros = false, y = p.y, postes = false) {
    const L = LIMITES, C = this.cj, K = this.ci; let t = false, v; this.tope = 0;
    v = Math.min(L[2] - r, Math.max(L[0] + r, p.x)); if (v !== p.x) { p.x = v; t = true; } v = Math.min(L[3] - r, Math.max(L[1] + r, p.z)); if (v !== p.z) { p.z = v; t = true; }
    const w = this.mundo.col.chocar(p, r, y, soloMuros ? CAMARA : postes ? POSTES : undefined); this.sube = this.mundo.col.sube; if (w > -1e3) { t = true; this.tope = w; }
    if (Math.abs(p.x) > 60 || Math.abs(p.z) > 64) return t;
    for (let i = 0; i < C.length; i += 5) {
      const a = C[i], b = C[i + 1], d = C[i + 2], e = C[i + 3]; if (y > C[i + 4] || p.x < a - r || p.x > d + r || p.z < b - r || p.z > e + r) continue; const qx = Math.min(d, Math.max(a, p.x)), qz = Math.min(e, Math.max(b, p.z)), dx = p.x - qx, dz = p.z - qz, l = Math.hypot(dx, dz);
      if (l > 1e-5) { if (l < r) { p.x = qx + dx / l * r; p.z = qz + dz / l * r; t = true; this.tope = C[i + 4]; } } else { const m0 = p.x - a, m1 = d - p.x, m2 = p.z - b, m3 = e - p.z, m = Math.min(m0, m1, m2, m3); if (m === m0) p.x = a - r; else if (m === m1) p.x = d + r; else if (m === m2) p.z = b - r; else p.z = e + r; t = true; this.tope = C[i + 4]; }
    }
    if (!soloMuros) for (let i = 0; i < K.length; i += 4) { if (y > K[i + 3]) continue; const dx = p.x - K[i], dz = p.z - K[i + 1], R = K[i + 2] + r, l2 = dx * dx + dz * dz; if (l2 < R * R) { const l = Math.sqrt(l2); if (l > 1e-5) { p.x = K[i] + dx / l * R; p.z = K[i + 1] + dz / l * R; } else p.x += R; t = true; this.tope = Math.max(this.tope, K[i + 3]); } }
    return t;
  }
}
const V = new THREE.Vector3(), W = new THREE.Vector3(), LIMITES = [-LIMITE, -LIMITE, LIMITE, LIMITE], CAMARA = { muros: true, paso: 0, alto: .3 }, POSTES = { postes: true };
