// Terreno de 4 × 4 km. Una sola malla de 32 × 32 cuadros se repite en un árbol de cuadrantes:
// cerca un vértice cada 4 m, lejos cada 128 m. La altura la lee el sombreador de una textura
// y la CPU usa los mismos datos y los mismos triángulos, así que los pies pisan justo lo que se ve.
import * as THREE from 'three';
import { U, NIEBLA, SOMBRA, comunes } from './materiales.js';
import { SOMBRA_MUNDO } from './mundo_mat.js';

const N = 1025, LADO = 4096, M = LADO / 2, PASO = 4, HOJA = 128, G = 32, NIVELES = 6;
/** Lee el PNG de alturas sin pasar por un lienzo: algunos navegadores alteran los píxeles del canvas y un bit serían 4 m. */
async function leerAlturas(url) {
  const b = new Uint8Array(await (await fetch(url)).arrayBuffer()), v = new DataView(b.buffer), idat = []; let w = 0, h = 0, can = 3;
  for (let p = 8; p < b.length;) { const n = v.getUint32(p), t = String.fromCharCode(...b.subarray(p + 4, p + 8)); if (t === 'IHDR') { w = v.getUint32(p + 8); h = v.getUint32(p + 12); can = b[p + 17] === 6 ? 4 : 3; } if (t === 'IDAT') idat.push(b.subarray(p + 8, p + 8 + n)); p += n + 12; }
  const H = new Float32Array(w * h);
  if (typeof DecompressionStream === 'undefined') { const c = document.createElement('canvas'); c.width = w; c.height = h; const g = c.getContext('2d', { willReadFrequently: true }); g.drawImage(await createImageBitmap(new Blob([b])), 0, 0); const d = g.getImageData(0, 0, w, h).data; for (let i = 0; i < H.length; i++) H[i] = (d[i * 4] * 256 + d[i * 4 + 1]) / 64 - 64; return H; }
  const d = new Uint8Array(await new Response(new Blob(idat).stream().pipeThrough(new DecompressionStream('deflate'))).arrayBuffer()), L = w * can; let ant = new Uint8Array(L), act = new Uint8Array(L);
  for (let y = 0, p = 0; y < h; y++) {
    const f = d[p++]; for (let i = 0; i < L; i++) { const a = i >= can ? act[i - can] : 0, u = ant[i], c = i >= can ? ant[i - can] : 0; let q = 0; if (f === 1) q = a; else if (f === 2) q = u; else if (f === 3) q = (a + u) >> 1; else if (f === 4) { const e = a + u - c, pa = Math.abs(e - a), pb = Math.abs(e - u), pc = Math.abs(e - c); q = pa <= pb && pa <= pc ? a : pb <= pc ? u : c; } act[i] = d[p++] + q; }
    for (let x = 0; x < w; x++) H[y * w + x] = (act[x * can] * 256 + act[x * can + 1]) / 64 - 64; [ant, act] = [act, ant];
  }
  return H;
}
// Color de la tierra: lo comparten el terreno y las matas de hierba para que no se note dónde empiezan.
const TIERRA = /* glsl */`
  uniform sampler2D uZonas, uVias, uDetalle;
  vec2 uvM(vec2 p) { return ((p + ${M}.) / ${PASO}. + .5) / ${N}.; }
  vec3 prado(float bosque, float mancha) { vec3 c = mix(vec3(.47, .655, .285), vec3(.60, .735, .345), smoothstep(.40, .62, mancha)); return mix(c, mix(vec3(.265, .455, .255), vec3(.36, .535, .285), smoothstep(.42, .60, mancha)), bosque); }`;
const FRAG = /* glsl */`
  uniform highp sampler2D uSombreado; uniform sampler2D uAsfalto; uniform float uAgua; varying vec3 vM; ${TIERRA} ${NIEBLA} ${SOMBRA} ${SOMBRA_MUNDO}
  void main() {
    vec2 uv = uvM(vM.xz); vec4 z = texture2D(uZonas, uv), via = texture2D(uVias, uv); vec3 so = texture2D(uSombreado, uv).rgb; vec2 nx = so.rg * 2. - 1.;
    vec3 N = normalize(vec3(nx.x, sqrt(max(.02, 1. - dot(nx, nx))), nx.y)); float d = length(vM - cameraPosition), cerca = 1. - smoothstep(60., 260., d);
    // tres escalas de la misma textura pintada: de lejos manchas, de cerca pinceladas
    vec4 g1 = texture2D(uDetalle, vM.xz * .0131), g2 = texture2D(uDetalle, vM.xz * .0031 + .37), g3 = texture2D(uDetalle, vM.xz * .19);
    float bosque = smoothstep(.54, .86, z.b), seco = smoothstep(.46, .16, z.b), mancha = g1.r * .55 + g2.r * .45; vec3 b = prado(bosque, mancha); b *= mix(1., mix(.84, 1.13, g3.r), cerca);
    b = mix(b, mix(vec3(.80, .585, .39), vec3(.90, .70, .49), smoothstep(.42, .60, mancha)) * mix(1., mix(.90, 1.08, g3.b), cerca), seco);
    // roca con estratos donde la ladera es fuerte
    float pend = 1. - N.y, alto = smoothstep(120., 330., vM.y); vec2 h = normalize(nx + vec2(1e-4)); vec4 r1 = vec4(.5), r2 = vec4(.5); vec3 q = vec3(vM.x, vM.y * 1.35, vM.z), qx = dFdx(q), qy = dFdy(q);
    if (pend > .06) {      // en las paredes la textura se proyecta de lado, no desde arriba
      float w = smoothstep(.30, .70, h.y * h.y); if (w < 1.) { r1 = textureGrad(uDetalle, q.zy * .021, qx.zy * .021, qy.zy * .021); r2 = textureGrad(uDetalle, q.zy * .10, qx.zy * .10, qy.zy * .10); }
      if (w > 0.) { r1 = mix(r1, textureGrad(uDetalle, q.xy * .021 + .3, qx.xy * .021, qy.xy * .021), w); r2 = mix(r2, textureGrad(uDetalle, q.xy * .10 + .3, qx.xy * .10, qy.xy * .10), w); }
    }
    float est = vM.y * .072 + r1.g * 1.9; vec3 roca = mix(vec3(.545, .505, .525), vec3(.69, .645, .63), smoothstep(.46, .54, mix(abs(fract(est) - .5) * 1.1, .5 + (g1.g - .5) * .5, smoothstep(180., 700., d)) + (r1.g - .5) * .5)); roca = mix(roca, vec3(.80, .52, .385) * (.86 + .24 * step(.5, fract(est * .8))), seco); roca *= mix(1., mix(.80, 1.12, smoothstep(.36, .62, r2.g)), 1. - smoothstep(120., 420., d));
    float kr = smoothstep(.20, .27, pend + (r1.g - .5) * .16 + alto * .07); b = mix(b, roca, kr);
    // nieve en las cumbres, solo donde puede posarse
    float nv = smoothstep(226., 250., vM.y + (g1.g - .5) * 46. - pend * 80.) * smoothstep(.40, .30, pend + (r1.g - .5) * .14); b = mix(b, vec3(.745, .795, .875) * mix(1., mix(.95, 1.04, g3.g), cerca), nv);
    // arena: seca arriba, mojada en la orilla, y fondo del agua
    float ar = max(smoothstep(.35, .62, z.g + (g1.b - .5) * .22), smoothstep(uAgua + 1.3, uAgua + .4, vM.y) * (1. - kr)); vec3 arena = mix(vec3(.80, .705, .53), vec3(.87, .785, .61), smoothstep(.42, .58, g1.b)) * mix(1., mix(.93, 1.05, g3.b), cerca); arena = mix(arena, arena * vec3(.76, .72, .70), smoothstep(uAgua + .75, uAgua + .35, vM.y)); b = mix(b, arena, ar);
    // sendas y carreteras
    float se = via.b * 32. + (g3.r - .5) * .9 * cerca; b = mix(b, vec3(.735, .585, .42) * mix(1., mix(.90, 1.08, g3.b), cerca), smoothstep(2.3, 1.9, se) * (1. - kr * .4));
    float dv = via.r * 32., aa = max(fwidth(dv), .03), firma = (via.g - .5) * 64.; float urb = smoothstep(.45, .55, z.r), carr = 1. - smoothstep(5. - aa, 5. + aa, dv);
    float arc = 1. - smoothstep(6.1, 7.2, dv + (g3.r - .5) * 1.4); b = mix(b, vec3(.70, .63, .50), arc * (1. - urb) * .75);
    vec3 as = texture2D(uAsfalto, vM.xz * .2).rgb; as = mix(as, as * .94, step(.55, g1.r) * cerca); b = mix(b, as, max(urb, carr));
    float ln = smoothstep(.085 + aa, .085, abs(abs(firma) - .16)) * step(dv, 3.) + smoothstep(.09 + aa, .09, abs(dv - 4.55)); b = mix(b, mix(vec3(.93, .74, .34), vec3(.93, .92, .88), step(3., dv)), min(1., ln) * carr * (1. - urb) * (1. - smoothstep(90., 420., d)));
    // luz de tres pasos con el mismo reparto que la plaza
    vec3 Nd = normalize(N + (vec3(g3.r, .5, g3.b) - .5) * .22 * cerca * (1. - max(urb, carr))); float nl = max(dot(Nd, uSol), 0.), s0 = sombraMundo(vM, N) * sombraDin(vM, .0022), sol = smoothstep(.16, .26, nl) * s0, cav = smoothstep(.22, .60, so.b);
    vec3 amb = mix(vec3(.40, .42, .60), vec3(.60, .65, .86), cav * (.55 + .45 * N.y)); vec3 c = b * (amb + vec3(.60, .46, .19) * sol * (.78 + .30 * smoothstep(.42, .80, nl)) + vec3(.05, .04, .03)); c = mix(c, c * c * 1.12, .16 * (1. - sol)); c += vec3(.05, .045, .02) * nv * sol;
    gl_FragColor = vec4(niebla(c, vM), 1.);
  }`;
const ALTURA = /* glsl */`uniform highp sampler2D uAltura; float hT(ivec2 p) { return texelFetch(uAltura, clamp(p, ivec2(0), ivec2(${N - 1})), 0).r; }
  float hTri(vec2 p) { vec2 q = (p + ${M}.) / ${PASO}.; ivec2 i = ivec2(floor(q)); vec2 f = fract(q); float b = hT(i + ivec2(1, 0)), c = hT(i + ivec2(0, 1)); if (f.x + f.y <= 1.) { float a = hT(i); return a + (b - a) * f.x + (c - a) * f.y; } float d = hT(i + ivec2(1)); return d + (c - d) * (1. - f.x) + (b - d) * (1. - f.y); }`;

export class Terreno {
  static async cargar(renderer, R, url) {
    const tl = new THREE.TextureLoader(), an = Math.min(8, renderer.capabilities.getMaxAnisotropy()), t = async (n, rep, mip) => { const q = await tl.loadAsync(url('mundo/' + n)); q.colorSpace = THREE.NoColorSpace; q.flipY = false; q.wrapS = q.wrapT = rep ? THREE.RepeatWrapping : THREE.ClampToEdgeWrapping; if (!mip) { q.generateMipmaps = false; q.minFilter = THREE.LinearFilter; } else q.anisotropy = an; return q; };
    const [H, sombreado, vias, zonas, detalle] = await Promise.all([leerAlturas(url('mundo/altura.png')), t('sombreado.webp'), t('vias.png'), t('zonas.png'), t('detalle.webp', 1, 1)]); return new Terreno(R, H, { sombreado, vias, zonas, detalle });
  }
  constructor(R, H, T) {
    this.H = H; this.agua = R.mundo.agua; this.lagos = R.mundo.lagos; this.grupo = new THREE.Group(); this.f = 1; this.nodos = 0;
    const alt = new THREE.DataTexture(H, N, N, THREE.RedFormat, THREE.FloatType); alt.minFilter = alt.magFilter = THREE.NearestFilter; alt.needsUpdate = true;
    const hf = new Uint16Array(H.length); for (let i = 0; i < H.length; i++) hf[i] = THREE.DataUtils.toHalfFloat(H[i]); const alt16 = new THREE.DataTexture(hf, N, N, THREE.RedFormat, THREE.HalfFloatType); alt16.minFilter = alt16.magFilter = THREE.LinearFilter; alt16.needsUpdate = true;
    this.u = { ...comunes('uSol', 'uTiempo', 'uOnda', 'uSombraTex', 'uSombraMat', 'uSombraPx', 'uMunTex1', 'uMunTex2', 'uMunMat1', 'uMunMat2'), uAltura: { value: alt }, uAlt16: { value: alt16 }, uZonas: { value: T.zonas }, uVias: { value: T.vias }, uSombreado: { value: T.sombreado }, uDetalle: { value: T.detalle }, uAsfalto: { value: R.tex.asfalto }, uAgua: { value: this.agua }, uCam: { value: new THREE.Vector3() }, uRango: { value: 320 } };
    this.#cuadrantes(); this.#malla(); this.#borde(); this.#mar(); this.#hierba();
  }
  /** Altura exacta del triángulo que se dibuja. */
  altura(x, z) {
    const H = this.H, u = Math.min(N - 1.001, Math.max(0, (x + M) / PASO)), v = Math.min(N - 1.001, Math.max(0, (z + M) / PASO)), i = u | 0, j = v | 0, f = u - i, g = v - j, k = j * N + i, b = H[k + 1], c = H[k + N];
    if (f + g <= 1) { const a = H[k]; return a + (b - a) * f + (c - a) * g; } const d = H[k + N + 1]; return d + (c - d) * (1 - f) + (b - d) * (1 - g);
  }
  /** Superficie del agua en el punto. */
  nivelAgua(x, z) { for (const [a, b, r, y] of this.lagos) if ((x - a) ** 2 + (z - b) ** 2 < r * r) return y; return this.agua; }
  #cuadrantes() {      // mínimos y máximos por nodo, para descartar lo que no ve la cámara
    this.mm = []; for (let l = 0; l < NIVELES; l++) {
      const n = LADO / HOJA >> l, a = new Float32Array(n * n * 2); for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) {
        let lo = 1e9, hi = -1e9; if (!l) for (let y = 0; y <= G; y++) for (let x = 0; x <= G; x++) { const h = this.H[(j * G + y) * N + i * G + x]; if (h < lo) lo = h; if (h > hi) hi = h; }
        else { const p = this.mm[l - 1], m = n * 2; for (const [q, w] of [[0, 0], [1, 0], [0, 1], [1, 1]]) { const k = ((j * 2 + w) * m + i * 2 + q) * 2; lo = Math.min(lo, p[k]); hi = Math.max(hi, p[k + 1]); } } a[(j * n + i) * 2] = lo; a[(j * n + i) * 2 + 1] = hi;
      } this.mm.push(a);
    }
  }
  #malla() {
    const g = new THREE.InstancedBufferGeometry(), P = [], I = [], w = G + 1; for (let j = 0; j <= G; j++) for (let i = 0; i <= G; i++) P.push(i, 0, j); for (let j = 0; j < G; j++) for (let i = 0; i < G; i++) { const a = j * w + i, b = a + 1, c = a + w, d = c + 1; I.push(a, c, b, b, c, d); }
    g.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); g.setIndex(I); this.at = new THREE.InstancedBufferAttribute(new Float32Array(256 * 4), 4).setUsage(THREE.DynamicDrawUsage); g.setAttribute('iN', this.at); this.g = g;
    // cada vértice impar baja hasta la arista del nivel siguiente antes de cambiar: no hay saltos ni grietas
    const m = new THREE.ShaderMaterial({ uniforms: this.u, polygonOffset: true, polygonOffsetFactor: 1, polygonOffsetUnits: 6, vertexShader: /* glsl */`attribute vec4 iN; uniform vec3 uCam; uniform float uRango; varying vec3 vM; ${ALTURA}
      void main() { ivec2 q = ivec2(position.xz), e = ivec2(iN.z); ivec2 p = ivec2(iN.xy) + q * e; vec2 w = vec2(p) * ${PASO}. - ${M}.; float r = uRango * iN.w, k = smoothstep(r * .72, r * .96, distance(w, uCam.xz)); float h = hT(p); ivec2 o = q & 1;
        if (k > 0. && o.x + o.y > 0) { ivec2 s = o.x == 1 ? (o.y == 1 ? ivec2(e.x, -e.x) : ivec2(e.x, 0)) : ivec2(0, e.x); h = mix(h, (hT(p + s) + hT(p - s)) * .5, k); }
        vM = vec3(w.x, h, w.y); gl_Position = projectionMatrix * viewMatrix * vec4(vM, 1.); }`, fragmentShader: FRAG });
    this.malla = new THREE.Mesh(g, m); this.malla.frustumCulled = false; this.malla.matrixAutoUpdate = false; this.malla.renderOrder = 3; this.grupo.add(this.malla); this.fr = new THREE.Frustum(); this.pv = new THREE.Matrix4(); this.caja = new THREE.Box3();
  }
  #borde() {      // más allá de los 4 km el relieve sigue: el mundo no se acaba en un corte
    const P = [], I = [], pasos = [0, 160, 420, 900, 1700, 3000], n = 64; const lado = (fx, fz, nx, nz) => {
      const b = P.length / 3; for (let j = 0; j < pasos.length; j++) for (let i = 0; i <= n; i++) { const t = -M + i / n * LADO, e = 1 + pasos[j] / M, x = fx ? fx * M * e : t * e, z = fz ? fz * M * e : t * e, h0 = this.altura(fx ? fx * M : t, fz ? fz * M : t), r = pasos[j], k = Math.min(1, r / 1500); let h = h0 + (h0 > -2 ? Math.sin(x * .0041 + z * .0023) * Math.sin(z * .0037 - x * .0017) * 120 * k + 30 * k : -20 * k); if (j === pasos.length - 1) h = Math.min(h, -40); P.push(x, j ? h : h0 - .4, z); }
      for (let j = 0; j < pasos.length - 1; j++) for (let i = 0; i < n; i++) { const a = b + j * (n + 1) + i, c = a + n + 1; (fx || fz) && ((fz ? fz > 0 : fx < 0) ? I.push(a, c, a + 1, a + 1, c, c + 1) : I.push(a, a + 1, c, a + 1, c + 1, c)); }
    }; lado(0, -1); lado(0, 1); lado(-1, 0); lado(1, 0);
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); g.setIndex(I); const m = new THREE.ShaderMaterial({ uniforms: this.u, side: THREE.DoubleSide, vertexShader: `varying vec3 vM; void main() { vM = position; gl_Position = projectionMatrix * viewMatrix * vec4(position, 1.); }`,
      fragmentShader: FRAG.replace('vec3 N = normalize(vec3(nx.x, sqrt(max(.02, 1. - dot(nx, nx))), nx.y));', 'vec3 N = normalize(cross(dFdy(vM), dFdx(vM))); if (N.y < 0.) N = -N; nx = N.xz;').replace('float urb = smoothstep(.45, .55, z.r)', 'via.r = 1.; via.b = 1.; se = 32.; dv = 32.; float urb = 0.') }); const o = new THREE.Mesh(g, m); o.matrixAutoUpdate = false; o.renderOrder = 4; this.grupo.add(o);
  }
  #mar() {
    const m = new THREE.ShaderMaterial({ uniforms: { ...this.u, uCielo: { value: null } }, transparent: true, depthWrite: false, vertexShader: `varying vec3 vM; void main() { vec4 w = modelMatrix * vec4(position, 1.); vM = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }`,
      fragmentShader: /* glsl */`uniform highp sampler2D uAlt16; uniform sampler2D uDetalle; uniform float uTiempo; varying vec3 vM; ${NIEBLA} ${SOMBRA} ${SOMBRA_MUNDO} vec2 uvM(vec2 p) { return ((p + ${M}.) / ${PASO}. + .5) / ${N}.; }
      void main() {
        vec2 p = vM.xz; float dentro = step(max(abs(p.x), abs(p.y)), ${M}.); float prof = mix(24., vM.y - texture2D(uAlt16, uvM(p)).r, dentro); if (prof < -.6) discard; float d = length(vM - cameraPosition), t = uTiempo;
        vec2 o1 = p * .021 + vec2(t * .012, t * .007), o2 = p * .034 - vec2(t * .010, -t * .009); float a = texture2D(uDetalle, o1).b, b = texture2D(uDetalle, o2 + a * .05).b, ola = a * .5 + b * .5; float lejos = smoothstep(120., 900., d);
        vec3 V = normalize(cameraPosition - vM); vec3 c = mix(vec3(.36, .80, .80), vec3(.135, .52, .70), smoothstep(.2, 7., prof)); c = mix(c, vec3(.10, .41, .625), smoothstep(6., 26., prof)); c *= mix(mix(.93, 1.07, smoothstep(.46, .54, ola)), 1., lejos * .6);
        float fr = pow(1. - max(V.y, 0.), 4.); c = mix(c, vec3(.62, .83, .94), fr * .55);
        float bri = smoothstep(.605, .635, ola + (a - b) * .25); c = mix(c, vec3(.88, .97, .99), bri * .62 * (1. - lejos)); float s = pow(max(dot(normalize(vec3((a - .5) * .5, 1., (b - .5) * .5)), normalize(uSol + V)), 0.), 90.); c += vec3(1., .93, .74) * smoothstep(.35, .5, s) * .8;
        // espuma: borde fijo y dos líneas que van y vienen
        float on = sin(t * .7 + p.x * .021 + a * 3.) * .5 + .5, esp = 1. - smoothstep(.10, .22, prof + (a - .5) * .5); float l1 = 1. - smoothstep(.05, .12, abs(prof - .45 - on * .7 + (b - .5) * .7)); float l2 = 1. - smoothstep(.04, .10, abs(prof - 1.5 - on * .5 + (a - .5) * 1.1)); esp = max(esp, max(l1 * .85, l2 * .5)) * (1. - smoothstep(250., 900., d)); c = mix(c, vec3(.97, .99, 1.), esp);
        float so = sombraMundo(vM, vec3(0., 1., 0.)) * sombraDin(vM, .002); c *= mix(vec3(.66, .72, .88), vec3(1.), so);
        float al = mix(smoothstep(-.05, 2.6, prof) * .55 + .38, 1., max(esp, max(fr, smoothstep(2., 7., prof)))); gl_FragColor = vec4(niebla(c, vM), al * smoothstep(-.12, .04, prof)); }` });
    const mar = new THREE.Mesh(new THREE.PlaneGeometry(15000, 15000, 1, 1).rotateX(-Math.PI / 2), m); mar.position.y = this.agua; mar.renderOrder = 8; mar.frustumCulled = false; this.grupo.add(mar); for (const [x, z, r, y] of this.lagos) { const o = new THREE.Mesh(new THREE.CircleGeometry(r, 40).rotateX(-Math.PI / 2), m); o.position.set(x, y, z); o.renderOrder = 8; this.grupo.add(o); this.lago = o; }
  }
  #hierba() {      // matas de hierba alrededor de la cámara: siempre las mismas instancias, recolocadas por la GPU
    const n = 11000, P = [], K = []; for (let i = 0; i < 6; i++) { const a = i * 1.05 + .3, r = .10 + (i % 3) * .10, x = Math.cos(a * 2.1) * r, z = Math.sin(a * 2.1) * r, c = Math.cos(a) * .034, s = Math.sin(a) * .034, h = .30 + (i * 7 % 5) * .055, dx = Math.cos(a * 3.3) * .13, dz = Math.sin(a * 3.3) * .13; P.push(x - c, 0, z - s, x + c, 0, z + s, x + dx, h, z + dz); K.push(0, 0, 1); }
    const g = new THREE.InstancedBufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); g.setAttribute('k', new THREE.Float32BufferAttribute(K, 1)); const S = new Float32Array(n * 4); let q = 11; const az = () => (q = (q * 16807) % 2147483647) / 2147483647; for (let i = 0; i < n * 4; i++) S[i] = az(); g.setAttribute('iS', new THREE.InstancedBufferAttribute(S, 4));
    const m = new THREE.ShaderMaterial({ side: THREE.DoubleSide, uniforms: { ...this.u, uRad: { value: 40 } }, vertexShader: /* glsl */`attribute float k; attribute vec4 iS; uniform vec3 uCam; uniform float uRad, uTiempo; uniform vec4 uOnda; uniform highp sampler2D uSombreado; varying vec3 vM, vC; varying float vK; ${ALTURA} ${TIERRA}
      void main() { float L = uRad * 2.; vec2 c = mod(iS.xy * L - uCam.xz, L) - uRad + uCam.xz; float d = distance(c, uCam.xz); vec2 uv = uvM(c); vec4 z = textureLod(uZonas, uv, 0.), v = textureLod(uVias, uv, 0.); float man = textureLod(uDetalle, c * .0131, 0.).r * .55 + textureLod(uDetalle, c * .0031 + .37, 0.).r * .45; vec2 nx = textureLod(uSombreado, uv, 0.).rg * 2. - 1.;
        float seco = smoothstep(.46, .16, z.b), h = hTri(c); float ok = step(z.r, .2) * step(z.g, .25) * step(7.4, v.r * 32.) * step(2.6, v.b * 32.) * step(dot(nx, nx), .22) * step(iS.z, mix(.30 + smoothstep(.40, .60, man) * .75, .10, seco)) * step(h, 215.) * step(${-4.4}, h);
        float e = ok * (.75 + iS.w * .8) * (1. - smoothstep(uRad * .70, uRad * .98, d)) * smoothstep(.5, 1.6, distance(c, uCam.xz)); if (e < .05) { gl_Position = vec4(2., 2., 2., 1.); return; }
        float a = iS.z * 40.; vec3 p = position; p.xz = mat2(cos(a), sin(a), -sin(a), cos(a)) * p.xz; p *= e; float f = uTiempo * 1.7 + c.x * .35 + c.y * .22; p.xz += vec2(sin(f), cos(f * .8)) * .07 * k; vec2 w = c + p.xz - uOnda.xy; float l = length(w); p.xz += w / max(l, .1) * uOnda.w * exp(-pow((l - uOnda.z) / 1.6, 2.)) * k * .35;
        vK = k; vC = mix(prado(smoothstep(.54, .86, z.b), man), vec3(.80, .66, .38), seco) * (.95 + .18 * iS.w); vM = vec3(c.x + p.x, h + p.y - .02, c.y + p.z); gl_Position = projectionMatrix * viewMatrix * vec4(vM, 1.); }`,
      fragmentShader: /* glsl */`varying vec3 vM, vC; varying float vK; ${NIEBLA} ${SOMBRA} ${SOMBRA_MUNDO} void main() { float s = sombraMundo(vM, vec3(0., 1., 0.)) * sombraDin(vM, .003); vec3 c = vC * mix(vec3(.60, .65, .82), vec3(1.16, 1.09, .98), s) * mix(.84, 1.10, vK); gl_FragColor = vec4(niebla(c, vM), 1.); }` });
    this.hierba = new THREE.Mesh(g, m); this.hierba.frustumCulled = false; this.hierba.renderOrder = 2; g.instanceCount = n; this.nHierba = n; this.grupo.add(this.hierba);
  }
  calidad(p) { this.f = p.terreno; this.u.uRango.value = 320 * p.terreno; const n = Math.min(this.nHierba, p.hierba); this.hierba.visible = n > 0; this.hierba.geometry.instanceCount = n; this.hierba.material.uniforms.uRad.value = p.radioHierba; }
  actualizar(cam) {
    const c = this.u.uCam.value.copy(cam.position), R0 = this.u.uRango.value, F = this.fr.setFromProjectionMatrix(this.pv.multiplyMatrices(cam.projectionMatrix, cam.matrixWorldInverse)), A = this.at.array, B = this.caja; let n = 0;
    const baja = (l, i, j) => {
      const t = HOJA << l, x = i * t - M, z = j * t - M, k = (j * (LADO / t) + i) * 2, mm = this.mm[l]; B.min.set(x, mm[k], z); B.max.set(x + t, mm[k + 1], z + t); if (!F.intersectsBox(B)) return;
      const dx = Math.max(x - c.x, 0, c.x - x - t), dz = Math.max(z - c.z, 0, c.z - z - t); if (l && Math.hypot(dx, dz) < R0 * 2 ** (l - 1)) { for (const [a, b] of c.z - z > t / 2 ? ABAJO : ARRIBA) baja(l - 1, i * 2 + a, j * 2 + b); return; } if (n < 256) { A[n * 4] = i * t / PASO; A[n * 4 + 1] = j * t / PASO; A[n * 4 + 2] = 1 << l; A[n * 4 + 3] = l === NIVELES - 1 ? 1e6 : 1 << l; n++; }
    }; baja(NIVELES - 1, 0, 0); this.nodos = n; this.g.instanceCount = n; this.at.clearUpdateRanges(); this.at.addUpdateRange(0, n * 4); this.at.needsUpdate = true;
  }
}
const ARRIBA = [[0, 0], [1, 0], [0, 1], [1, 1]], ABAJO = [[0, 1], [1, 1], [0, 0], [1, 0]];
