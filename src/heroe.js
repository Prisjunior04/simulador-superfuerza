// Héroe: modelo, expresiones, mezcla de animaciones, tela y pelo con muelles, y el golpe.
import * as THREE from 'three';
import { matHeroe, matContorno, matCara } from './materiales.js';
import { CAPA_SOMBRA } from './escena.js';
import { Movimiento } from './movimiento.js';
import { Pies } from './pies.js';

const V = new THREE.Vector3(), V2 = new THREE.Vector3(), V3 = new THREE.Vector3(), Q = new THREE.Quaternion(), Q2 = new THREE.Quaternion();
// Los tres puñetazos se encadenan pulsando otra vez. Segundos dentro de cada clip, los mismos de blender/poses.py:
// salida e impacto; sigue = ya admite el siguiente golpe; libre = ya se puede andar o saltar; avance = metros si no hay objetivo.
export const GOLPES = [
  { clip: 'golpe', mano: 'r', salida: .34, impacto: .44, sigue: .64, libre: .92, fin: 1.2, avance: 1.0, alza: 0 },
  { clip: 'golpe_izq', mano: 'l', salida: .12, impacto: .21, sigue: .42, libre: .72, fin: 1.0, avance: .7, alza: 0 },
  { clip: 'golpe_alto', mano: 'r', salida: .21, impacto: .30, sigue: .78, libre: .96, fin: 1.25, avance: .6, alza: .75 },
  // se eligen en el menú (mantener el puño): ráfaga en bucle y golpe serio
  { clip: 'rafaga', mano: 'r', salida: 0, impacto: 1e9, sigue: 1e9, libre: 1e9, fin: 1e9, avance: 0, alza: 0 },
  { clip: 'golpe_serio', mano: 'r', salida: .34, impacto: .44, sigue: 1.0, libre: 1.12, fin: 1.7, avance: 1.5, alza: 0 }];
export const SERIE = 3, GANCHO = 2, RAFAGA = 3, SERIO = 4;
export const RITMO = { paso: .20, n: 8, v0: 1.3, v1: 2.3 };      // segundos de clip entre puños y puños por vuelta (blender/poses.py); velocidad al empezar y a los 1,5 s: de 6 a 11 puños por segundo
const lerpRitmo = t => RITMO.v0 + (RITMO.v1 - RITMO.v0) * Math.min(1, t / 1.5);
const VENTANA = .34;      // pasado este tiempo desde `sigue` la serie vuelve a empezar

export class Heroe {
  constructor(gltf, lod) {
    this.raiz = new THREE.Group(); const m = this.modelo = gltf.scene; this.raiz.add(m); this.rumbo = Math.PI; this.raiz.rotation.y = this.rumbo; this.enSol = 1;
    const mallas = []; m.traverse(o => o.isMesh && mallas.push(o));
    const t = mallas[0].material.map; t.colorSpace = THREE.NoColorSpace; t.anisotropy = 8; t.needsUpdate = true;      // cuerpo y cara comparten atlas
    for (const o of mallas) {
      o.frustumCulled = false; const gemela = (g, m) => { const c = new THREE.SkinnedMesh(g, m); c.bind(o.skeleton, o.bindMatrix); c.frustumCulled = false; c.position.copy(o.position); c.quaternion.copy(o.quaternion); c.scale.copy(o.scale); o.parent.add(c); return c; };
      if (o.material.name === 'cara') { o.material = this.matCara = matCara(t); const c = gemela(o.geometry, matContorno(t)); this.formas = c.morphTargetInfluences = o.morphTargetInfluences; this.iForma = o.morphTargetDictionary; }
      else {
        o.material = this.mat = matHeroe(t); this.cuerpo = o; this.geo = { alta: o.geometry, medio: lod.medio };
        this.contorno = gemela(o.geometry, matContorno(t)); gemela(lod.sombra, o.material).layers.set(CAPA_SOMBRA);      // sombra con malla reducida
      }
    }
    this.h = {}; m.traverse(o => { if (o.isBone) this.h[o.name] = o; });
    this.mixer = new THREE.AnimationMixer(m); this.a = {};
    for (const c of gltf.animations) { c.tracks = c.tracks.filter(t => !/^(faja|coleta)/.test(t.name) && !(t.name.endsWith('.scale')) && !(t.name.endsWith('.position') && !t.name.startsWith('pelvis'))); this.a[c.name] = this.mixer.clipAction(c); }
    // el directo va por duplicado: así puede fundirse consigo mismo al repetirlo
    const dir2 = this.mixer.clipAction(this.a.golpe.getClip().clone()); this.gA = [[this.a.golpe, dir2], [this.a.golpe_izq], [this.a.golpe_alto], [this.a.rafaga], [this.a.golpe_serio]].map((l, i) => l.map(a => { if (i !== RAFAGA) a.setLoop(THREE.LoopOnce).clampWhenFinished = true; return { a, i, p: 0 }; })); this.gT = this.gA.flat(); this.gAct = null; this.nGolpe = 0; this.pGolpe = 0; this.mov = new Movimiento(this.a); this.pies = new Pies(this); this.tGolpe = -1; this.parp = 2; this.cara('sereno');
    this.muelles = [this.#cadena(['coleta_1', 'coleta_2'], 150, 9, .55), this.#cadena(['faja_a1', 'faja_a2', 'faja_a3'], 95, 6.5, 1), this.#cadena(['faja_b1', 'faja_b2', 'faja_b3'], 105, 6.5, 1)];
  }
  calidad(p) { const g = this.geo[p.mallaHeroe]; this.cuerpo.geometry = this.contorno.geometry = g; const d = this.mat.defines; if (p.autosombra) d.AUTOSOMBRA = 1; else delete d.AUTOSOMBRA; this.mat.needsUpdate = true; }
  // ---- expresiones: mezcla suave de las formas modeladas (parpadeo, enojo, dientes, grito)
  cara(e) { this.expr = e; this.meta = { sereno: [0, 0, 0], decidido: [.75, 0, 0], tenso: [1, 1, 0], grito: [1, 0, 1] }[e]; }
  #rostro(dt) {
    this.parp -= dt; if (this.parp < -.16) this.parp = 1.6 + Math.random() * 3.4; const quieta = this.expr === 'sereno' || this.expr === 'decidido', f = this.formas, i = this.iForma, k = 1 - Math.exp(-26 * dt);
    f[i.parpadeo] = quieta && this.parp < 0 ? Math.min(1, 1.5 * Math.sin(Math.PI * Math.min(1, -this.parp / .16))) : 0;
    ['enojo', 'dientes', 'grito'].forEach((n, j) => { f[i[n]] += (this.meta[j] - f[i[n]]) * k; });
  }
  // ---- muelles: cada hueso persigue su pose con inercia, gravedad y viento
  #cadena(n, rig, amort, peso) {
    const b = n.map(k => this.h[k]); b.forEach(o => { o.userData.rep = o.quaternion.clone(); });
    return { rig, amort, peso, n: b.map((o, i) => { const sig = b[i + 1], loc = sig ? sig.position.clone() : b[i].position.clone().multiplyScalar(1).setLength(b[i - 1] ? b[i].position.length() : .15); return { o, loc, L: 0, p: new THREE.Vector3(), v: new THREE.Vector3(), ini: false }; }) };
  }
  #muelle(c, dt, t) {
    for (const e of c.n) {
      const o = e.o, pa = o.parent; o.quaternion.copy(o.userData.rep); o.updateWorldMatrix(false, false); const cab = V.setFromMatrixPosition(o.matrixWorld), pun = V2.copy(e.loc).applyMatrix4(o.matrixWorld); if (!e.ini || e.p.distanceTo(pun) > 1.6) { e.p.copy(pun); e.v.set(0, 0, 0); e.ini = true; e.L = cab.distanceTo(pun); }
      const F = V3.copy(pun).sub(e.p).multiplyScalar(c.rig); F.y -= 2.2 * c.peso; F.x += Math.sin(t * 1.7 + e.L * 30) * 1.1 * c.peso; F.z += Math.sin(t * 2.3 + 1) * .7 * c.peso; e.v.addScaledVector(F, dt).multiplyScalar(Math.exp(-c.amort * dt)); e.p.addScaledVector(e.v, dt);
      // las colas no atraviesan las piernas: se quedan detrás de la cadera
      const d = V3.copy(e.p).sub(cab); if (c.peso === 1) { const fx = Math.sin(this.rumbo), fz = Math.cos(this.rumbo), k = d.x * fx + d.z * fz; if (k > -.02) { d.x -= fx * (k + .02); d.z -= fz * (k + .02); } d.y = Math.min(d.y, .25 * e.L); } d.setLength(e.L); e.p.copy(cab).add(d);
      const r = V2.sub(cab).normalize(); Q.setFromUnitVectors(r, d.normalize()); pa.getWorldQuaternion(Q2); o.quaternion.premultiply(Q2).premultiply(Q).premultiply(Q2.invert()); o.updateWorldMatrix(false, false);
    }
  }
  get gol() { return GOLPES[this.nGolpe]; }
  get ocupado() { return this.tGolpe >= 0 && this.tGolpe < this.gol.libre; }
  get puedeGolpear() { return !(this.tGolpe >= 0 && this.tGolpe < this.gol.sigue) && this.mov.enSuelo; }
  get rapidez() { return this.mov.rapidez; }
  get fase() { return this.mov.fase; }
  golpear() { if (!this.puedeGolpear) return false; return this.entra(this.tGolpe >= 0 && this.nGolpe < SERIE && this.tGolpe < this.gol.sigue + VENTANA ? (this.nGolpe + 1) % SERIE : 0); }
  get enRafaga() { return this.tGolpe >= 0 && this.nGolpe === RAFAGA; }
  /** Pasa al golpe n fundiéndolo con el que hubiera. */
  entra(n) { this.nGolpe = n; this.tGolpe = 0;
    const l = this.gA[this.nGolpe], e = l.find(q => q !== this.gAct) ?? l[0]; this.gAct = e; if (this.pGolpe < .02) for (const q of this.gT) q.p = q === e ? 1 : 0; e.a.reset().play(); this.#pesosGolpe(0); return true;
  }
  /** Funde el puñetazo nuevo con el anterior; entre todos suman pGolpe. */
  #pesosGolpe(dt) { const k = 1 - Math.exp(-30 * dt); let s = 0; for (const q of this.gT) { q.p += ((q === this.gAct ? 1 : 0) - q.p) * k; if (q.p < .003) q.p = 0; s += q.p; } for (const q of this.gT) q.a.setEffectiveWeight(s ? q.p / s * this.pGolpe : 0); }
  /** quiere = dirección deseada (mundo, módulo 0..1). dt ya viene escalado por la pausa de impacto. */
  actualizar(dt, quiere, escena, t, objetos, salta) {
    const p = this.raiz.position, m = Math.min(1, Math.hypot(quiere.x, quiere.z)), lerp = (a, b, k) => a + (b - a) * (1 - Math.exp(-k * dt));
    if (salta) this.mov.pedirSalto(); this.mov.mover(this, dt, quiere, m, escena, objetos);
    // golpe
    if (this.enRafaga && !this.mov.enSuelo) this.tGolpe = -1;
    if (this.tGolpe >= 0) { this.tGolpe += dt; if (this.enRafaga) this.a.rafaga.timeScale = lerpRitmo(this.tGolpe); const g = this.tGolpe, G = this.gol; this.cara(g < G.salida ? 'tenso' : g < G.impacto + .34 ? 'grito' : 'decidido'); if (g > G.fin) { this.tGolpe = -1; this.cara('sereno'); } }
    const enG = this.mov.enSuelo && this.tGolpe >= 0 && this.tGolpe < (m > .08 ? this.gol.libre : this.gol.fin - .1); this.pGolpe = lerp(this.pGolpe, enG ? 1 : 0, enG ? 26 : this.mov.enSuelo ? 11 : 26); this.#pesosGolpe(dt);
    this.pies.soltar(); this.mov.animar(dt, 1 - this.pGolpe); this.mixer.update(dt);
    this.raiz.rotation.y = this.rumbo; this.modelo.rotation.z = this.mov.ladeo; this.raiz.updateMatrixWorld(true); this.pies.actualizar(dt, escena);
    if (dt > 1e-5) { const n = dt > .02 ? 2 : 1; for (let i = 0; i < n; i++) for (const c of this.muelles) this.#muelle(c, Math.min(dt, .04) / n, t); }
    this.#rostro(dt); this.enSol = lerp(this.enSol, escena.enSol(p.x, p.z, p.y), 10); this.mat.uniforms.uEnSol.value = this.enSol; this.matCara.uniforms.uEnSol.value = this.enSol; this.matCara.uniforms.uFrente.value.set(Math.sin(this.rumbo), .3, Math.cos(this.rumbo)).normalize();
  }
  puno(v, mano = 'r') { return this.h['middle_01_' + mano].getWorldPosition(v); }
}
