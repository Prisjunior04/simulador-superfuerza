// Coreografía del puñetazo: anticipación -> salida -> impacto (pausa) -> seguimiento.
import * as THREE from 'three';
import { RAFAGA, SERIO, GANCHO, RITMO } from './heroe.js';
const P = new THREE.Vector3(), D = new THREE.Vector3(), DA = new THREE.Vector3(), C = new THREE.Vector3(), DURA_RAFAGA = 2.4;      // segundos que dura la lluvia de puños
export class Golpe {
  constructor(j) { this.j = j; this.pausa = 0; this.previo = -1; this.pol = 0; this.pide = false; this.dir = new THREE.Vector3(); this.elegido = null; this.caduca = 0; this.dir2 = new THREE.Vector3(); this.poder = 0; this.puesto = 0; }
  /** Golpe elegido en el menú ('serio', 'rafaga' o 'gancho'): sale en cuanto termine de pegar el puño en curso. dir = palanca. */
  elegir(n, dir) { this.dir2 = dir; if (n) { this.elegido = n; this.caduca = 1.5; } }
  #sale(n) {
    const { heroe: h, objetos: o, sonido, fx } = this.j, q = this.dir2; this.elegido = null; this.pide = false; if (Math.hypot(q.x, q.z) > .2) h.rumbo = Math.atan2(q.x, q.z);
    if (n === 'rafaga') { h.entra(RAFAGA); h.a.rafaga.time = RITMO.paso * .55; this.puesto = 0; this.cuenta = 0; this.poder = 0; fx.nuevaEstela(); return; }
    const p = h.raiz.position; this.obj = o.buscar(p, h.rumbo); h.entra(n === 'serio' ? SERIO : GANCHO); h.rumbo0 = this.obj ? Math.atan2(this.obj.p.x - p.x, this.obj.p.z - p.z) : h.rumbo; this.previo = 0; this.poder = 1; sonido.carga();
  }
  iniciar(dir) {
    const { heroe: h, objetos: o, sonido: s } = this.j; if (!h.puedeGolpear) { if (h.tGolpe > .07) { this.pide = true; this.dir.copy(dir); } return; } this.pide = false; if      // pulsado antes de tiempo: sale en cuanto pueda
      (Math.hypot(dir.x, dir.z) > .2) h.rumbo = Math.atan2(dir.x, dir.z); const obj = o.buscar(h.raiz.position, h.rumbo); if (!h.golpear()) return; this.obj = obj; if (obj) h.rumbo0 = Math.atan2(obj.p.x - h.raiz.position.x, obj.p.z - h.raiz.position.z); else h.rumbo0 = h.rumbo; this.previo = 0; s.carga();
  }
  /** Devuelve la escala de tiempo de este fotograma. */
  ritmo(real) { if (this.pausa > 0) { this.pausa -= real; return .03; } return 1; }
  carga() { const t = this.j.heroe.tGolpe, G = this.j.heroe.gol; return t >= 0 && t < G.salida ? THREE.MathUtils.smoothstep(t, .02, G.salida - .06) * Math.min(1, G.salida * 2.9) : 0; }
  /** Brillo del héroe: crece al cargar, llega entero al impacto y se apaga con el seguimiento. */
  brillo() { const t = this.j.heroe.tGolpe, G = this.j.heroe.gol; if (this.j.heroe.enRafaga) return .25 + .55 * this.poder; return t < 0 ? 0 : t < G.salida ? this.carga() : Math.exp(-9 * Math.max(0, t - G.impacto)); }
  actualizar(dt) {
    const { heroe: h, fx, camara, sonido, objetos, escena } = this.j; if (this.pide && h.puedeGolpear) this.iniciar(this.dir);
    if (this.elegido) { if ((this.caduca -= dt) <= 0) this.elegido = null; else if (h.mov.enSuelo && !h.enRafaga && (h.tGolpe < 0 || h.tGolpe > h.gol.impacto + .08)) this.#sale(this.elegido); }
    if (h.enRafaga) return this.#rafaga(dt); const t = h.tGolpe, a = this.previo, G = h.gol; h.mat.uniforms.uCarga.value = this.brillo() * .8; if (t < 0) { this.previo = -1; this.pide = false; return; } const p = h.raiz.position;
    if (t < G.impacto) { let d = h.rumbo0 - h.rumbo; d = Math.atan2(Math.sin(d), Math.cos(d)); h.rumbo += d * (1 - Math.exp(-16 * dt)); } D.set(Math.sin(h.rumbo), 0, Math.cos(h.rumbo));
    if (t > .06 && t < G.salida - .04) { this.pol -= dt; if (this.pol <= 0) { this.pol = h.nGolpe === SERIO ? .018 : .045; fx.carga(p); } }
    const cruza = k => a < k && t >= k;
    if (cruza(G.salida)) { fx.nuevaEstela(); fx.salida(p, D); sonido.silbido(); const l = this.obj ? Math.hypot(this.obj.p.x - p.x, this.obj.p.z - p.z) - 1.28 : G.avance; this.avance = THREE.MathUtils.clamp(l, -.35, 2.3); this.hecho = 0; }
    if (t >= G.salida && a < G.impacto) { const k = Math.min(1, (t - G.salida) / (G.impacto - G.salida)), e = 1 - (1 - k) ** 2; p.addScaledVector(D, (e - this.hecho) * this.avance); escena.chocar(p, .38); this.hecho = e; }
    if (t > G.salida && t < G.impacto + .13) fx.estela(h.puno(P, G.mano), camara.c);
    if (cruza(G.impacto)) {
      h.puno(P, G.mano); DA.copy(D).setY(G.alza).normalize(); P.addScaledVector(D, .12); const serio = h.nGolpe === SERIO, y = escena.altura(p.x, p.z); objetos.impacto(P, D, this.obj); const r = this.j.destruccion.golpe(P, D, DA), lleno = !!this.obj || !!r; if (r) P.copy(r.p); fx.impacto(P, DA, y, lleno, camara.c, !h.mov.fuerza || !r); camara.impacto(D, r ? Math.min(1.25, .9 + r.E * .045) : lleno ? 1.1 : .85); sonido.impacto(lleno); this.pausa = lleno ? .10 : .065; if (serio) { const f = .55 + .45 * this.poder; fx.serio(P, D, y, f); camara.impacto(D, 1.1 + .5 * f); sonido.explosion(f); this.pausa = .15; } try { navigator.vibrate?.(serio ? [40, 40, 90] : lleno ? [18, 30, 45] : 30); } catch { /* no disponible */ }
    }
    this.previo = t;
  }
  /** Lluvia de puños: cada puño del clip da su golpe pequeño; dura DURA_RAFAGA y se puede ir girando. */
  #rafaga(dt) {
    const { heroe: h, fx, camara, sonido, objetos, escena } = this.j, p = h.raiz.position; this.poder = Math.min(1, h.tGolpe / 2.4); h.mat.uniforms.uCarga.value = this.brillo() * .8; this.previo = 0;
    const q = this.dir2; if (Math.hypot(q.x, q.z) > .2) { let d = Math.atan2(q.x, q.z) - h.rumbo; d = Math.atan2(Math.sin(d), Math.cos(d)); h.rumbo += THREE.MathUtils.clamp(d * 5, -1.9, 1.9) * dt; } D.set(Math.sin(h.rumbo), 0, Math.cos(h.rumbo));
    const k = Math.floor(h.a.rafaga.time / RITMO.paso + .5); if (k !== this.puesto) {
      this.puesto = k; const m = k % 2 ? 'r' : 'l', n = this.cuenta++; h.puno(P, m); C.set(p.x + D.x * 1.15, p.y + 1.14, p.z + D.z * 1.15); fx.punos.lanzar(C, D, Math.round(1 + fx.p.polvo * .06) + (n > 5 ? 1 : 0)); P.addScaledVector(D, .16); fx.golpecito(P, D, camara.c, escena.altura(p.x, p.z), n); camara.roce(D, .30 + .16 * this.poder); sonido.golpecito(n); this.j.destruccion.golpe(P, D, D);
      if (n % 3 === 0) { P.addScaledVector(D, .3); if (objetos.impacto(P, D, objetos.buscar(p, h.rumbo))) { this.pausa = .025; sonido.impacto(false); } } if (n % 2 === 0) try { navigator.vibrate?.(12); } catch { /* no disponible */ }
    }
    if (h.tGolpe >= DURA_RAFAGA) { h.tGolpe = -1; h.cara('sereno'); this.pide = false; }
  }
}
