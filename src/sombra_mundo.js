// Sombras fijas del mundo. No se redibujan en cada fotograma: solo cuando el jugador se aleja del centro del
// mapa o se carga algo, y repartidas en varios fotogramas sobre un mapa de reserva que luego se intercambia.
import * as THREE from 'three';
import { U } from './materiales.js';

const SESGO = new THREE.Matrix4().set(.5, 0, 0, .5, 0, .5, 0, .5, 0, 0, .5, .5, 0, 0, 0, 1), X = new THREE.Vector3(), Y = new THREE.Vector3();
class Mapa {
  constructor(tam, radio, fondo) {
    this.tam = tam; this.radio = radio; this.fondo = fondo; this.cam = new THREE.OrthographicCamera(-radio, radio, radio, -radio, 1, fondo * 2); this.cam.matrixAutoUpdate = true;
    this.rt = [0, 1].map(() => { const d = new THREE.DepthTexture(tam, tam, THREE.UnsignedIntType); d.minFilter = d.magFilter = THREE.LinearFilter; d.compareFunction = THREE.LessEqualCompare; return new THREE.WebGLRenderTarget(tam, tam, { depthTexture: d, minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter, generateMipmaps: false }); }); this.i = 0; this.centro = new THREE.Vector3(1e6, 0, 0); this.reloj = 9; this.version = -1;
  }
  apuntar(foco) { const c = this.cam; c.position.copy(foco).addScaledVector(U.uSol.value, this.fondo); c.lookAt(foco); c.updateMatrixWorld(); const t = this.radio * 2 / this.tam, m = c.matrixWorld.elements, x = c.position.dot(X.set(m[0], m[1], m[2])), y = c.position.dot(Y.set(m[4], m[5], m[6])); c.position.addScaledVector(X, Math.round(x / t) * t - x).addScaledVector(Y, Math.round(y / t) * t - y); c.updateMatrixWorld(); this.centro.copy(foco); this.reloj = 0; }
  liberar() { for (const r of this.rt) { r.depthTexture.dispose(); r.dispose(); } }
}
export class SombraMundo {
  constructor(mundo, extra) { this.mundo = mundo; this.trabajo = null; this.extra = extra.map(o => { const m = new THREE.Mesh(o.geometry, o.material); m.matrixAutoUpdate = m.matrixWorldAutoUpdate = false; m.matrixWorld.copy(o.matrixWorld); m.frustumCulled = false; mundo.mod.sombra.add(m); return m; }); this.tope = 90000; }
  calidad(p) { this.mapas?.forEach(m => m.liberar()); this.mapas = [new Mapa(p.sombraMundo, p.radioSombra, 420), new Mapa(Math.min(2048, p.sombraMundo), 900, 1400)]; this.tope = p.trozoSombra; this.trabajo = null; }
  /** Dibuja un trozo pendiente. todo = termina de una vez (al empezar o al teletransportarse). */
  actualizar(renderer, foco, vel, dt, todo = false) {
    const M = this.mapas; for (const m of M) m.reloj += dt; let vueltas = 0;
    do {
      if (!this.trabajo) {
        const v = this.mundo.version, v0 = v + this.mundo.vRoto;      // lo roto solo rehace el mapa cercano
        F.set(foco.x + vel.x * 1.6, foco.y, foco.z + vel.z * 1.6); let k = -1; if (M[0].centro.distanceTo(F) > M[0].radio * .24 && M[0].reloj > .25 || M[0].version !== v0 && M[0].reloj > .5 || todo && !vueltas) k = 0; else if (M[1].centro.distanceTo(F) > 170 || M[1].version !== v && M[1].reloj > 1.5 || todo && vueltas === 1) k = 1; if (k < 0) return; vueltas++;
        const m = M[k]; m.apuntar(F); m.version = k ? v : v0; const l = this.mundo.lotesSombra(m.centro, m.radio * 1.12, k === 1); this.trabajo = { m, k, l, i: 0 };
      }
      const { m, k, l } = this.trabajo, esc = this.mundo.mod.sombra, r = m.rt[1 - m.i]; for (const o of esc.children) o.visible = false; let n = 0; if (!this.trabajo.i) for (const o of this.extra) o.visible = Math.hypot(m.centro.x, m.centro.z) < m.radio + 90;
      while (this.trabajo.i < l.length && (n < this.tope || todo)) { const b = l[this.trabajo.i++]; b.listo(); n += b.tri * b.n; }
      const ac = renderer.autoClear; renderer.autoClear = false; renderer.setRenderTarget(r); if (!this.trabajo.limpio) { renderer.clear(); this.trabajo.limpio = true; } renderer.render(esc, m.cam); renderer.setRenderTarget(null); renderer.autoClear = ac;
      if (this.trabajo.i >= l.length) { m.i = 1 - m.i; (k ? U.uMunTex2 : U.uMunTex1).value = r.depthTexture; (k ? U.uMunMat2 : U.uMunMat1).value.multiplyMatrices(m.cam.projectionMatrix, m.cam.matrixWorldInverse).premultiply(SESGO); this.trabajo = null; }
    } while (todo && (this.trabajo || vueltas < 2));
  }
}
const F = new THREE.Vector3();
