// Piezas repetidas (árboles, farolas, bancos, edificios de fondo, torres): un modelo y muchas posiciones.
// En cada fotograma solo se envían a la GPU las que ve la cámara, y las lejanas usan la malla ligera "_l".
import * as THREE from 'three';
import { matEscenario, matFollaje } from './materiales.js';

const F = new THREE.Frustum(), PV = new THREE.Matrix4(), S = new THREE.Sphere(), M = new THREE.Matrix4(), Q = new THREE.Quaternion(), EJE = new THREE.Vector3(0, 1, 0);
export class Instancias {
  constructor(plaza, datos, tex) {
    this.grupo = new THREE.Group(); this.tipos = []; this.total = this.visibles = 0; const src = {}, mats = {};
    for (const h of [...plaza.children]) if (h.name.startsWith('p_')) { h.updateMatrixWorld(true); const k = h.name.slice(2).replace(/_h$/, ''); h.traverse(o => o.isMesh && (src[k] ??= []).push(o)); plaza.remove(h); }
    const mat = n => mats[n] ??= n === 'hojas' ? matFollaje(tex.hojas, true) : matEscenario({ tipo: ['vidrio', 'farol', 'lejos'].includes(n) ? n : 'liso', instancia: true });
    for (const [k, d] of Object.entries(datos.instancias)) {
      const n = d.l.length, juego = l => l?.map(o => this.#malla(o, mat(o.material.name), n)) ?? null, t = { k, lod: d.lod, n, cerca: juego(src[k]), lejos: juego(src[k + '_l']), M: [], E: [], oculto: new Set(), luz: new Float32Array(n * 3), tinte: new Float32Array(n * 3), marca: '' };
      if (!t.cerca) { console.error('Falta el modelo ' + k + ' en plaza.glb'); continue; }
      d.l.forEach(([x, y, z, g, e, a, b, r, v, z2], i) => { t.M.push(new THREE.Matrix4().compose(new THREE.Vector3(x, y, z), Q.setFromAxisAngle(EJE, g), new THREE.Vector3(e, e, e))); t.E.push([x, y + d.h * e * .5, z, Math.hypot(d.r, d.h * .5) * e + .3]); t.luz.set([a, b, d.h * e], i * 3); t.tinte.set([r, v, z2], i * 3); });
      this.tipos.push(t); this.total += n;
    }
  }
  #malla(o, material, n) {
    const g = new THREE.BufferGeometry(); for (const [k, a] of Object.entries(o.geometry.attributes)) g.setAttribute(k, a); g.setIndex(o.geometry.index);
    for (const k of ['aLuz', 'aTinte']) g.setAttribute(k, new THREE.InstancedBufferAttribute(new Float32Array(n * 3), 3).setUsage(THREE.DynamicDrawUsage));
    const m = new THREE.InstancedMesh(g, material, n); m.instanceMatrix.setUsage(THREE.DynamicDrawUsage); m.frustumCulled = false; m.matrixAutoUpdate = false; m.count = 0; m.visible = false; m.userData.base = o.matrixWorld.clone(); this.grupo.add(m); return m;      // base: deshace la cuantización del GLB
  }
  /** Mallas de hojas, para ajustar su densidad según la calidad. */
  get follaje() { return this.tipos.flatMap(t => [...t.cerca, ...(t.lejos ?? [])]).filter(m => m.material.uniforms.uOnda); }
  actualizar(camara, factor = 1) {
    F.setFromProjectionMatrix(PV.multiplyMatrices(camara.projectionMatrix, camara.matrixWorldInverse)); const c = camara.position; this.visibles = 0;
    for (const t of this.tipos) {
      const a = [], b = []; for (let i = 0; i < t.n; i++) { if (t.oculto.has(i)) continue; const [x, y, z, r] = t.E[i]; S.center.set(x, y, z); S.radius = r; if (!F.intersectsSphere(S)) continue; (t.lejos && Math.hypot(x - c.x, z - c.z) > t.lod * factor ? b : a).push(i); }
      this.visibles += a.length + b.length; const marca = a.join() + '|' + b.join(); if (marca === t.marca) continue; t.marca = marca; this.#llenar(t, t.cerca, a); if (t.lejos) this.#llenar(t, t.lejos, b);
    }
  }
  #llenar(t, mallas, idx) {
    for (const m of mallas) {
      m.count = idx.length; m.visible = idx.length > 0; if (!idx.length) continue; const L = m.geometry.attributes.aLuz, C = m.geometry.attributes.aTinte;
      idx.forEach((i, j) => { m.setMatrixAt(j, M.multiplyMatrices(t.M[i], m.userData.base)); for (let q = 0; q < 3; q++) { L.array[j * 3 + q] = t.luz[i * 3 + q]; C.array[j * 3 + q] = t.tinte[i * 3 + q]; } });
      m.instanceMatrix.needsUpdate = L.needsUpdate = C.needsUpdate = true;
    }
  }
}
