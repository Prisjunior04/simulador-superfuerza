// Tercera persona: sigue con suavidad, evita muros y recibe los impactos.
import * as THREE from 'three';
const O = new THREE.Vector3(), D = new THREE.Vector3(), R = new THREE.Vector3();
export class Camara {
  constructor() { this.c = new THREE.PerspectiveCamera(46, 1, .16, 7500); this.az = 0; this.el = .12; this.foco = new THREE.Vector3(0, 1.4, 0); this.dist = 4.9; this.temblor = 0; this.empuje = 0; this.zoom = 0; this.dir = new THREE.Vector3(); this.t = 0; this.quieto = 9; this.rapida = 0; this.turbo = 0; this.alta = 0; this.lado = 0; }
  medida(w, h) { this.c.aspect = w / h; this.vert = h > w; this.base = this.vert ? 58 : 44; this.c.updateProjectionMatrix(); }
  impacto(dir, f = 1) { this.temblor = Math.max(this.temblor, .85 * f); this.empuje = 1; this.dir.copy(dir); }
  /** Temblor corto y pequeño, para golpes seguidos. */
  roce(dir, f) { this.temblor = Math.max(this.temblor, f); this.empuje = Math.max(this.empuje, f * .35); this.dir.copy(dir); }
  /** Aterrizaje: baja un instante y tiembla poco; f = 0..1. */
  golpeSuelo(f) { this.temblor = Math.max(this.temblor, .35 + .5 * f); this.empuje = Math.max(this.empuje, .5 * f); this.dir.set(0, -1, 0); }
  actualizar(dt, heroe, giro, escena, carga) {
    const p = heroe.raiz.position; this.az -= giro.x; this.el = THREE.MathUtils.clamp(this.el + giro.y * .7, -.10, .95); this.quieto = giro.x || giro.y ? 0 : this.quieto + dt;
    if (heroe.rapidez > 1 && this.quieto > .7 && !heroe.ocupado) { let d = heroe.rumbo + Math.PI - this.az; d = Math.atan2(Math.sin(d), Math.cos(d)); if (Math.abs(d) < 2.5) this.az += d * (1 - Math.exp(-.85 * dt)) * Math.min(1, heroe.rapidez / 5); }
    const mv = heroe.mov, su = (a, b, r) => a + (b - a) * (1 - Math.exp(-r * dt)), vr = THREE.MathUtils.smoothstep(mv.modo === 'aire' && mv.gigante ? Math.max(mv.v, Math.abs(mv.vy) * .8) : heroe.rapidez, 6.2, 17); this.rapida = su(this.rapida, vr, vr > this.rapida ? 3.2 : 4.5); this.alta = su(this.alta, mv.gigante && (mv.modo === 'aire' || mv.modo === 'prepara') ? 1 : 0, mv.modo === 'aire' ? 7 : 3);
    this.turbo = su(this.turbo, THREE.MathUtils.smoothstep(mv.v, 18, 65), 4);      // por encima de 18 m/s la imagen se sigue abriendo
    const k = 1 - Math.exp(-Math.max(11 + 5 * this.rapida, mv.v / 1.2) * dt); this.foco.x += (p.x - this.foco.x) * k; this.foco.z += (p.z - this.foco.z) * k; this.foco.y += (p.y + 1.36 - this.foco.y) * (1 - Math.exp(-(7 + 9 * this.alta + .5 * this.alta * Math.abs(mv.vy)) * dt));
    this.zoom += (carga - this.zoom) * (1 - Math.exp(-9 * dt)); this.empuje *= Math.exp(-6.5 * dt); this.temblor *= Math.exp(-7.5 * dt); this.t += dt;
    const ce = Math.cos(this.el), quiereD = this.dist * (this.vert ? 1.04 : 1) - this.zoom * .75 + this.empuje * .9 + this.rapida * .7 + this.alta * 1.9 + this.turbo * .9; D.set(Math.sin(this.az) * ce, Math.sin(this.el), Math.cos(this.az) * ce); R.set(Math.cos(this.az), 0, -Math.sin(this.az)); this.lado = su(this.lado, heroe.enRafaga ? 1 : 0, 3.5); O.copy(this.foco).addScaledVector(R, (this.vert ? .22 : .50) + this.lado * (this.vert ? .25 : .75)); escena.chocar(O, .30, true, O.y);      // el hombro tampoco entra en la pared
    let d = quiereD; for (let i = 1; i <= 12; i++) { const e = quiereD * i / 12; V.copy(O).addScaledVector(D, e); if (tapa(escena, V)) { let a = quiereD * (i - 1) / 12, b = e; for (let q = 0; q < 4; q++) { const c = (a + b) / 2; V.copy(O).addScaledVector(D, c); if (tapa(escena, V)) b = c; else a = c; } d = a; break; } } this.dReal = (this.dReal ?? d) + (d - (this.dReal ?? d)) * (d < (this.dReal ?? d) ? 1 - Math.exp(-55 * dt) : 1 - Math.exp(-5 * dt));
    const c = this.c; const cerca = Math.min(this.dReal, d + .25); c.position.copy(O).addScaledVector(D, Math.max(.35, cerca)); c.position.y = Math.max(c.position.y, escena.altura(c.position.x, c.position.z, c.position.y) + .28) + Math.max(0, 1.9 - cerca) * .75; escena.chocar(c.position, .2, true, c.position.y);      // arrinconada, sube y mira desde arriba
    const s = this.temblor * this.temblor + this.turbo * .07, t = this.t; c.position.x += Math.sin(t * 71) * .11 * s; c.position.y += Math.sin(t * 83 + 1) * .13 * s; c.lookAt(V.copy(O).addScaledVector(this.dir, this.empuje * .22)); c.rotation.z += Math.sin(t * 62 + 2) * .020 * s;
    const f = this.base - this.zoom * 3.5 + this.empuje * 7.5 + this.rapida * 13 + this.turbo * 17; if (Math.abs(f - c.fov) > .01) { c.fov = f; c.updateProjectionMatrix(); } c.updateMatrixWorld();
  }
}
const V = new THREE.Vector3();
/** Pared o ladera entre el héroe y la cámara. */
const tapa = (e, v) => e.mundo.terreno.altura(v.x, v.z) > v.y + .9 || e.chocar(v, .28, true, v.y);
