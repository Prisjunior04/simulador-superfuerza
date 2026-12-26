// Ajuste fino de los pies después de la animación: cada suela sigue la altura real del suelo (bordillos) y,
// mientras apoya, se queda clavada donde pisó. Si se aleja demasiado, se suelta y vuelve con un pasito, sin arrastrarse.
import * as THREE from 'three';

const A = new THREE.Vector3(), B = new THREE.Vector3(), C = new THREE.Vector3(), T = new THREE.Vector3(), E = new THREE.Vector3(), F = new THREE.Vector3(), L = new THREE.Vector3(), Q = new THREE.Quaternion(), QP = new THREE.Quaternion(), QF = new THREE.Quaternion();
const SUELTA = .13, CONTACTO = .034;                  // metros que aguanta clavado; altura de la bola del pie que cuenta como apoyo
/** Gira un hueso en el mundo sin mover su origen. */
function girar(o, q) { o.parent.getWorldQuaternion(QP); o.quaternion.premultiply(QP).premultiply(q).premultiply(QP.invert()); o.updateMatrixWorld(true); }
export class Pies {
  constructor(h) { this.h = h; this.l = ['l', 'r'].map(s => ({ muslo: h.h['thigh_' + s], pant: h.h['calf_' + s], pie: h.h['foot_' + s], bola: h.h['ball_' + s], fijo: new THREE.Vector3(), clavado: false, dx: 0, dz: 0, dy: 0, t: 0, ax: 0, az: 0, toco: false, q: [0, 1, 2].map(() => new THREE.Quaternion()) })); }
  /** Antes de animar: deshace el ajuste anterior (el mezclador no reescribe los huesos que no cambian). */
  soltar() { for (const l of this.l) if (l.toco) { l.muslo.quaternion.copy(l.q[0]); l.pant.quaternion.copy(l.q[1]); l.pie.quaternion.copy(l.q[2]); l.toco = false; } }
  actualizar(dt, escena) {
    const h = this.h, p = h.raiz.position, aire = h.mov.modo === 'aire', libre = h.pGolpe < .25 && !aire && (h.mov.modo !== 'derrapa' || h.mov.v < .3) && h.mov.v < 8;      // a gran velocidad y derrapando el pie no se clava
    const pisa = !aire && h.mov.v < 6.5 && h.mov.modo !== 'aterriza' && h.mov.modo !== 'derrapa';
    for (const l of this.l) {
      B.setFromMatrixPosition(l.bola.matrixWorld); L.copy(B); h.modelo.worldToLocal(L);      // L.y = altura que pide la animación, sin el ladeo del cuerpo
      const alto = Math.max(L.y, .008), apoya = libre && alto < CONTACTO, k = Math.exp(-16 * Math.min(1, l.t / .07) * dt); l.t = l.clavado ? 0 : l.t + dt;      // al soltarse primero se levanta y luego vuelve
      if (apoya && !l.clavado && Math.hypot(l.dx, l.dz) < .04) { l.clavado = true; l.fijo.set(B.x + l.dx, 0, B.z + l.dz); }
      if (l.clavado) { const x = l.fijo.x - B.x, z = l.fijo.z - B.z; if (!apoya || Math.hypot(x, z) > SUELTA) l.clavado = false; else { l.dx = x; l.dz = z; } }
      if (!l.clavado) { l.dx *= k; l.dz *= k; }
      const vuelve = l.clavado || !libre ? 0 : Math.min(.05, Math.hypot(l.dx, l.dz) * .5) * (alto < .06 ? 1 : 0);
      // si una mezcla de posturas mueve un pie apoyado (de un golpe a otro, o del golpe a andar), da un pasito en vez de arrastrarlo
      const vel = dt > 1e-4 ? Math.hypot(B.x - l.ax, B.z - l.az) / dt : 0; l.ax = B.x; l.az = B.z; const paso = pisa && !l.clavado && alto < .06 && vel > .5 && vel < 14 ? Math.min(.075, vel * .035) : 0;
      const y = aire || h.mov.hundido > 0 ? 0 : Math.max(-.42, Math.min(.42, escena.altura(B.x + l.dx, B.z + l.dz) - p.y)) + (p.y + alto - B.y) + Math.max(vuelve, paso); l.dy += (y - l.dy) * (1 - Math.exp(-(aire ? 14 : 30) * dt));
      if (Math.abs(l.dx) + Math.abs(l.dz) + Math.abs(l.dy) > .002) { l.q[0].copy(l.muslo.quaternion); l.q[1].copy(l.pant.quaternion); l.q[2].copy(l.pie.quaternion); l.toco = true; this.#pierna(l); }
    }
  }
  /** IK de dos huesos: lleva el tobillo a su sitio y conserva la orientación del pie y el plano de la rodilla. */
  #pierna(l) {
    A.setFromMatrixPosition(l.muslo.matrixWorld); B.setFromMatrixPosition(l.pant.matrixWorld); C.setFromMatrixPosition(l.pie.matrixWorld); T.copy(C); T.x += l.dx; T.y += l.dy; T.z += l.dz; l.pie.getWorldQuaternion(QF);
    const a = A.distanceTo(B), b = B.distanceTo(C), d = Math.min(Math.max(A.distanceTo(T), Math.abs(a - b) + .02), (a + b) * .998);
    E.copy(A).sub(B).normalize(); F.copy(C).sub(B).normalize(); const antes = Math.acos(Math.min(1, Math.max(-1, E.dot(F)))), des = Math.acos(Math.min(1, Math.max(-1, (a * a + b * b - d * d) / (2 * a * b)))); L.crossVectors(E, F); if (L.lengthSq() < 1e-8) L.set(1, 0, 0).applyQuaternion(this.h.raiz.quaternion);
    girar(l.pant, Q.setFromAxisAngle(L.normalize(), des - antes)); C.setFromMatrixPosition(l.pie.matrixWorld); girar(l.muslo, Q.setFromUnitVectors(C.sub(A).normalize(), T.sub(A).normalize()));
    l.pie.parent.getWorldQuaternion(QP); l.pie.quaternion.copy(QP.invert().multiply(QF)); l.pie.updateMatrixWorld(true);
  }
}
