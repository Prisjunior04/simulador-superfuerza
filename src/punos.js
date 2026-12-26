// Los "muchos puños" de la ráfaga: copias del antebrazo y el puño del propio héroe que salen en abanico y se desvanecen.
// Es una sola malla instanciada de tamaño fijo: no se crea nada mientras se juega.
import * as THREE from 'three';
import { aligerar } from './lod.js';
const N = 36, M = new THREE.Matrix4(), Q = new THREE.Quaternion(), P = new THREE.Vector3(), E = new THREE.Vector3(), Z = new THREE.Vector3(0, 0, 1), V = new THREE.Vector3(), az = (a, b) => a + Math.random() * (b - a);

/** Recorta de la malla del héroe, ya posada, el brazo derecho desde el codo y lo deja mirando a +Z con el puño en el origen. */
function recortar(malla, h) {
  const g = malla.geometry, s = malla.skeleton, dentro = new Set(); s.bones.forEach((b, i) => { for (let o = b; o; o = o.parent) if (o === h.h.lowerarm_r) { dentro.add(i); break; } });
  const J = g.attributes.skinIndex, W = g.attributes.skinWeight, n = g.attributes.position.count, si = new Uint8Array(n); for (let i = 0; i < n; i++) { let k = 0; for (let c = 0; c < 4; c++) if (dentro.has(J.getComponent(i, c))) k += W.getComponent(i, c); si[i] = k > .6 ? 1 : 0; }
  const codo = h.h.lowerarm_r.getWorldPosition(new THREE.Vector3()), puno = h.puno(new THREE.Vector3()), q = new THREE.Quaternion().setFromUnitVectors(V.copy(puno).sub(codo).normalize(), Z), nuevo = new Map(), pos = [], uv = [], ind = [], I = g.index, T = g.attributes.uv; malla.updateMatrixWorld(true);
  const pon = i => { let k = nuevo.get(i); if (k === undefined) { k = nuevo.size; nuevo.set(i, k); malla.getVertexPosition(i, V).applyMatrix4(malla.matrixWorld).sub(puno).applyQuaternion(q); pos.push(V.x, V.y, V.z); uv.push(T.getX(i), T.getY(i)); } return k; };
  for (let t = 0; t < I.count; t += 3) { const a = I.getX(t), b = I.getX(t + 1), c = I.getX(t + 2); if (si[a] && si[b] && si[c]) ind.push(pon(a), pon(b), pon(c)); }
  const r = new THREE.BufferGeometry(); r.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); r.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2)); r.setIndex(ind); r.computeVertexNormals(); return aligerar(r, .42);
}
export class Punos {
  constructor(scene, heroe) {
    // se posa un instante con el directo estirado y se devuelve a su sitio
    const h = heroe, a = h.a.golpe, act = Object.values(h.a), w = act.map(c => c.getEffectiveWeight()); act.forEach(c => c.setEffectiveWeight(0)); a.play(); a.paused = false; a.setEffectiveWeight(1); a.time = .44; h.mixer.update(0); h.raiz.updateMatrixWorld(true); h.cuerpo.skeleton.update();
    const g = new THREE.InstancedBufferGeometry(), g0 = h.cuerpo.geometry; h.cuerpo.geometry = h.geo.medio; const b = recortar(h.cuerpo, h); h.cuerpo.geometry = g0; a.stop(); act.forEach((c, i) => c.setEffectiveWeight(w[i])); h.mixer.update(0);
    for (const k in b.attributes) g.setAttribute(k, b.attributes[k]); g.setIndex(b.index); this.tri = b.index.count / 3; this.iA = new THREE.InstancedBufferAttribute(new Float32Array(N), 1).setUsage(THREE.DynamicDrawUsage); g.setAttribute('iA', this.iA);
    const mapa = h.mat.uniforms.uMapa.value; this.m = new THREE.InstancedMesh(g, new THREE.ShaderMaterial({ transparent: true, side: THREE.DoubleSide, uniforms: { uMapa: { value: mapa } },
      vertexShader: `attribute float iA; varying vec2 q; varying float a, z, l, b; void main() { q = uv; a = iA; z = position.z; vec3 n = normalize(mat3(viewMatrix) * mat3(instanceMatrix) * normal); l = n.y * .6 + .5; b = 1. - abs(n.z); vec3 p = position; p.xy *= 1. + .25 * smoothstep(-.12, .05, z); p.z += min(z + .13, 0.) * 1.9; gl_Position = projectionMatrix * viewMatrix * instanceMatrix * vec4(p, 1.); }`,      // el antebrazo se estira hacia atrás como un barrido
      fragmentShader: `uniform sampler2D uMapa; varying vec2 q; varying float a, z, l, b; void main() { vec3 c = texture2D(uMapa, q).rgb; float cola = smoothstep(-.42, -.13, z), al = a * cola; if (al < .02) discard; c *= mix(.62, 1.12, smoothstep(.46, .52, l)); c = mix(vec3(1., .60, .26), c * 1.35, .35 + .65 * cola); c = mix(c, vec3(1., .80, .46), smoothstep(.70, .86, b) * .6); gl_FragColor = vec4(c, al); }` }), N);
    this.m.frustumCulled = false; this.m.renderOrder = 19; this.m.visible = false; M.makeScale(0, 0, 0); for (let i = 0; i < N; i++) this.m.setMatrixAt(i, M); scene.add(this.m);
    this.d = Array.from({ length: N }, () => ({ t: 9, dur: 1, p: new THREE.Vector3(), d: new THREE.Vector3(), s: 1, e: 1, l: 1 })); this.i = 0; this.vivos = false;
  }
  /** n puños en abanico alrededor de c (altura del pecho), hacia dir. */
  lanzar(c, dir, n) {
    for (let k = 0; k < n; k++) { const o = this.d[this.i = (this.i + 1) % N], a = az(0, 6.283), r = az(.35, 1), x = Math.cos(a) * r * 1.15, y = Math.sin(a) * r * .72; o.t = -k * .012; o.dur = az(.17, .27); o.l = Math.random() < .5 ? -1 : 1; o.e = az(1.5, 2.5); o.s = az(.8, 1.5);
      o.p.set(c.x + dir.z * x, c.y + y, c.z - dir.x * x); o.d.set(dir.x + dir.z * x * .16, y * .14, dir.z - dir.x * x * .16).normalize(); } this.vivos = this.m.visible = true;
  }
  actualizar(dt) {
    if (!this.vivos) return; let v = false;
    let n = 0; for (const o of this.d) { o.t += dt; const k = o.t / o.dur; if (k < 0) v = true; if (k < 0 || k >= 1) continue; v = true; const e = 1 - (1 - k) ** 3; P.copy(o.p).addScaledVector(o.d, -.75 + e * 1.25 * o.s); M.compose(P, Q.setFromUnitVectors(Z, o.d), E.set(o.e * o.l, o.e, o.e)); this.iA.array[n] = Math.min(1, k * 8) * (1 - k ** 3) * .97; this.m.setMatrixAt(n++, M); } this.m.count = n;      // solo se dibujan los vivos
    this.m.instanceMatrix.needsUpdate = this.iA.needsUpdate = true; this.vivos = this.m.visible = v;
  }
}
