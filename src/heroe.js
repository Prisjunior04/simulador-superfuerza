// Héroe: modelo, expresiones, mezcla de animaciones, tela y pelo con muelles, y el golpe.
import * as THREE from 'three';
import { matHeroe, matContorno, matCara } from './materiales.js';
import { CAPA_SOMBRA } from './escena.js';
import { Movimiento } from './movimiento.js';
import { Pies } from './pies.js';

const V = new THREE.Vector3(), V2 = new THREE.Vector3(), V3 = new THREE.Vector3(), Q = new THREE.Quaternion(), Q2 = new THREE.Quaternion();
export const T_GOLPE = { carga: .10, salida: .37, impacto: .465, fin: 1.25 };      // segundos dentro del clip "golpe"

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
    this.a.golpe.setLoop(THREE.LoopOnce).clampWhenFinished = true; this.pGolpe = 0; this.mov = new Movimiento(this.a); this.pies = new Pies(this); this.tGolpe = -1; this.parp = 2; this.cara('sereno');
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
  get ocupado() { return this.tGolpe >= 0 && this.tGolpe < 1.0; }
  get puedeGolpear() { return !(this.tGolpe >= 0 && this.tGolpe < .92) && this.mov.enSuelo; }
  get rapidez() { return this.mov.rapidez; }
  get fase() { return this.mov.fase; }
  golpear() { if (!this.puedeGolpear) return false; this.tGolpe = 0; const g = this.a.golpe; g.reset(); g.play(); g.setEffectiveWeight(this.pGolpe); return true; }
  /** quiere = dirección deseada (mundo, módulo 0..1). dt ya viene escalado por la pausa de impacto. */
  actualizar(dt, quiere, escena, t, objetos, salta) {
    const p = this.raiz.position, m = Math.min(1, Math.hypot(quiere.x, quiere.z)), lerp = (a, b, k) => a + (b - a) * (1 - Math.exp(-k * dt));
    if (salta) this.mov.pedirSalto(); this.mov.mover(this, dt, quiere, m, escena, objetos);
    // golpe
    if (this.tGolpe >= 0) { this.tGolpe += dt; const g = this.tGolpe; this.cara(g < .33 ? 'tenso' : g < .82 ? 'grito' : 'decidido'); if (g > T_GOLPE.fin) { this.tGolpe = -1; this.cara('sereno'); } }
    const enG = this.mov.enSuelo && this.tGolpe >= 0 && this.tGolpe < (m > .08 ? 1.0 : 1.12); this.pGolpe = lerp(this.pGolpe, enG ? 1 : 0, enG ? 26 : 11); this.a.golpe.setEffectiveWeight(this.pGolpe);
    this.pies.soltar(); this.mov.animar(dt, 1 - this.pGolpe); this.mixer.update(dt);
    this.raiz.rotation.y = this.rumbo; this.modelo.rotation.z = this.mov.ladeo; this.raiz.updateMatrixWorld(true); this.pies.actualizar(dt, escena);
    if (dt > 1e-5) { const n = dt > .02 ? 2 : 1; for (let i = 0; i < n; i++) for (const c of this.muelles) this.#muelle(c, Math.min(dt, .04) / n, t); }
    this.#rostro(dt); this.enSol = lerp(this.enSol, escena.enSol(p.x, p.z, p.y), 10); this.mat.uniforms.uEnSol.value = this.enSol; this.matCara.uniforms.uEnSol.value = this.enSol; this.matCara.uniforms.uFrente.value.set(Math.sin(this.rumbo), .3, Math.cos(this.rumbo)).normalize();
  }
  puno(v) { return this.h.middle_01_r.getWorldPosition(v); }
}
