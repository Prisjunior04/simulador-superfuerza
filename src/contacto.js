// Sombras de contacto de lo que se mueve. Lo fijo ya las lleva horneadas en la luz de la plaza.
import * as THREE from 'three';
import { matContacto } from './materiales.js';

const M = new THREE.Matrix4(), Q = new THREE.Quaternion(), N = new THREE.Vector3(), P = new THREE.Vector3(), S = new THREE.Vector3(), EJE = new THREE.Vector3(0, 1, 0);
export class Contacto {
  constructor(scene, objetos) {
    this.objetos = objetos; const n = objetos.lista.length + 2, g = new THREE.PlaneGeometry(1, 1).rotateX(-Math.PI / 2); this.f = new THREE.InstancedBufferAttribute(new Float32Array(n), 1).setUsage(THREE.DynamicDrawUsage); g.setAttribute('aFuerza', this.f);
    this.malla = new THREE.InstancedMesh(g, matContacto(), n); this.malla.instanceMatrix.setUsage(THREE.DynamicDrawUsage); this.malla.frustumCulled = false; this.malla.renderOrder = 1; scene.add(this.malla);
  }
  actualizar(escena, heroe) {
    let j = 0; const p = heroe.raiz.position, poner = (x, z, r, alto, k) => { const y = escena.altura(x, z), f = k * Math.max(0, 1 - Math.max(0, alto - y) / 1.1); if (f < .02) return; Q.setFromUnitVectors(EJE, escena.normal(x, z, N)); M.compose(P.set(x, y, z).addScaledVector(N, .014), Q, S.set(r * 2, 1, r * 2)); this.malla.setMatrixAt(j, M); this.f.array[j++] = f; };
    poner(p.x, p.z, .52, p.y, .62); if (heroe.mov.gigante && heroe.mov.modo === 'aire' && p.y > 1.4) poner(p.x, p.z, .75, 0, .5);      // en el salto gigante marca dónde caerá
    for (const o of this.objetos.lista) if (o.vida > 0 && o.g.visible) poner(o.p.x, o.p.z, o.d.r * 1.62, o.p.y - o.d.h, .85);
    this.malla.count = j; this.malla.instanceMatrix.needsUpdate = this.f.needsUpdate = true;
  }
}
