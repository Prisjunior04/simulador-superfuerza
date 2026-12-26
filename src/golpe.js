// Coreografía del puñetazo: anticipación -> salida -> impacto (pausa) -> seguimiento.
import * as THREE from 'three';
import { U } from './materiales.js';
const P = new THREE.Vector3(), D = new THREE.Vector3(), DA = new THREE.Vector3();
export class Golpe {
  constructor(j) { this.j = j; this.pausa = 0; this.previo = -1; this.pol = 0; this.pide = false; this.dir = new THREE.Vector3(); }
  iniciar(dir) {
    const { heroe: h, objetos: o, sonido: s } = this.j; if (!h.puedeGolpear) { if (h.tGolpe > .07) { this.pide = true; this.dir.copy(dir); } return; } this.pide = false; if      // pulsado antes de tiempo: sale en cuanto pueda
      (Math.hypot(dir.x, dir.z) > .2) h.rumbo = Math.atan2(dir.x, dir.z); const obj = o.buscar(h.raiz.position, h.rumbo); if (!h.golpear()) return; this.obj = obj; if (obj) h.rumbo0 = Math.atan2(obj.p.x - h.raiz.position.x, obj.p.z - h.raiz.position.z); else h.rumbo0 = h.rumbo; this.previo = 0; s.carga();
  }
  /** Devuelve la escala de tiempo de este fotograma. */
  ritmo(real) { if (this.pausa > 0) { this.pausa -= real; return .03; } return 1; }
  carga() { const t = this.j.heroe.tGolpe, G = this.j.heroe.gol; return t >= 0 && t < G.salida ? THREE.MathUtils.smoothstep(t, .02, G.salida - .06) * Math.min(1, G.salida * 2.9) : 0; }
  /** Brillo del héroe: crece al cargar, llega entero al impacto y se apaga con el seguimiento. */
  brillo() { const t = this.j.heroe.tGolpe, G = this.j.heroe.gol; return t < 0 ? 0 : t < G.salida ? this.carga() : Math.exp(-9 * Math.max(0, t - G.impacto)); }
  actualizar(dt) {
    const { heroe: h, fx, camara, sonido, objetos, escena } = this.j; if (this.pide && h.puedeGolpear) this.iniciar(this.dir); const t = h.tGolpe, a = this.previo, G = h.gol; h.mat.uniforms.uCarga.value = this.brillo() * .8; if (t < 0) { this.previo = -1; this.pide = false; return; } const p = h.raiz.position;
    if (t < G.impacto) { let d = h.rumbo0 - h.rumbo; d = Math.atan2(Math.sin(d), Math.cos(d)); h.rumbo += d * (1 - Math.exp(-16 * dt)); } D.set(Math.sin(h.rumbo), 0, Math.cos(h.rumbo));
    if (t > .06 && t < G.salida - .04) { this.pol -= dt; if (this.pol <= 0) { this.pol = .045; fx.carga(p); } }
    const cruza = k => a < k && t >= k;
    if (cruza(G.salida)) { fx.nuevaEstela(); fx.salida(p, D); sonido.silbido(); const l = this.obj ? Math.hypot(this.obj.p.x - p.x, this.obj.p.z - p.z) - 1.28 : G.avance; this.avance = THREE.MathUtils.clamp(l, -.35, 2.3); this.hecho = 0; }
    if (t >= G.salida && a < G.impacto) { const k = Math.min(1, (t - G.salida) / (G.impacto - G.salida)), e = 1 - (1 - k) ** 2; p.addScaledVector(D, (e - this.hecho) * this.avance); escena.chocar(p, .38); this.hecho = e; }
    if (t > G.salida && t < G.impacto + .13) fx.estela(h.puno(P, G.mano), camara.c);
    if (cruza(G.impacto)) {
      h.puno(P, G.mano); DA.copy(D).setY(G.alza).normalize(); P.addScaledVector(D, .12); objetos.impacto(P, D, this.obj); const y = escena.altura(p.x, p.z), r = this.j.destruccion.golpe(P, D, DA), lleno = !!this.obj || !!r; if (r) P.copy(r.p); fx.impacto(P, DA, y, lleno, camara.c, !h.mov.fuerza || !r); camara.impacto(D, r ? Math.min(1.25, .9 + r.E * .045) : lleno ? 1.1 : .85); sonido.impacto(lleno); this.pausa = lleno ? .10 : .065; try { navigator.vibrate?.(lleno ? [18, 30, 45] : 30); } catch { /* no disponible */ }
    }
    this.previo = t;
  }
}
