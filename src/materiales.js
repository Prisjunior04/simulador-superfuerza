// Sombreado anime. Todo se calcula en espacio de pantalla (sRGB) a propósito: las texturas
// están pintadas a mano y así los colores finales son exactamente los de la paleta.
import * as THREE from 'three';

export const U = {                      // uniforms compartidos por todos los materiales
  uSol: { value: new THREE.Vector3(-.6, .7, .38).normalize() },
  uTiempo: { value: 0 },
  uSombraTex: { value: null }, uSombraMat: { value: new THREE.Matrix4() }, uSombraPx: { value: 1 / 1024 },
  uOnda: { value: new THREE.Vector4(0, 0, 0, 0) },       // centro y radio de la onda (mueve follaje)
  uResol: { value: new THREE.Vector2(1, 1) },
  uMunTex1: { value: null }, uMunTex2: { value: null }, uMunMat1: { value: new THREE.Matrix4() }, uMunMat2: { value: new THREE.Matrix4() },      // sombra fija del mundo: de cerca y de lejos
};
export const NIEBLA = /* glsl */`
  uniform vec3 uSol;
  vec3 niebla(vec3 c, vec3 mundo) {
    vec3 v = mundo - cameraPosition; float d = length(v); v /= d;
    float f = .34 * (1. - exp(-max(d - 14., 0.) * .0105)) + .54 * (1. - exp(-d * .00062)); f *= mix(1., .62, smoothstep(30., 420., mundo.y));      // de cerca nada; al fondo de la calle un velo; las montañas, silueta azul
    float s = pow(max(dot(v, uSol), 0.), 3.);
    vec3 aire = mix(vec3(.66, .84, .96), vec3(1., .93, .80), s * .70 + .14);
    return mix(c, aire, f);
  }`;
export const SOMBRA = /* glsl */`
  uniform sampler2D uSombraTex; uniform mat4 uSombraMat; uniform float uSombraPx;
  float sombraDin(vec3 mundo, float sesgo) {
    vec4 p = uSombraMat * vec4(mundo, 1.); vec3 q = p.xyz * .5 + .5;
    if (q.x < .01 || q.x > .99 || q.y < .01 || q.y > .99 || q.z > 1.) return 1.;
    // 4 muestras con filtrado bilineal manual: borde limpio y barato
    vec2 t = q.xy / uSombraPx - .5; vec2 b = (floor(t) + .5) * uSombraPx; vec2 f = fract(t); float z = q.z - sesgo;
    vec4 s = vec4(step(z, texture2D(uSombraTex, b).r), step(z, texture2D(uSombraTex, b + vec2(uSombraPx, 0.)).r), step(z, texture2D(uSombraTex, b + vec2(0., uSombraPx)).r), step(z, texture2D(uSombraTex, b + vec2(uSombraPx)).r));
    return mix(mix(s.x, s.y, f.x), mix(s.z, s.w, f.x), f.y);
  }`;
// Piezas de un modelo roto: una textura guarda dónde está cada una (desplazamiento + escala, giro) y, delante, los
// últimos cuatro impactos del objeto (punto + radio, normal). Así todo un edificio en ruinas es una sola llamada de dibujo.
export const uRoto = { uPiezas: { value: null }, uGrieta: { value: null } };
export const ANCHO_PIEZAS = 128, CABEZA = 8;
export const PIEZAS_V = /* glsl */`
  #ifdef PIEZAS
    attribute float _pieza; attribute vec4 iC; uniform highp sampler2D uPiezas; varying vec3 vR; flat varying float vBase;
    vec4 filaP(int i) { return texelFetch(uPiezas, ivec2(i % ${ANCHO_PIEZAS}, i / ${ANCHO_PIEZAS}), 0); }
    vec3 rota(vec4 q, vec3 v) { return v + 2. * cross(q.xyz, cross(q.xyz, v) + q.w * v); }
    float mueve(inout vec3 l, inout vec3 n) { int b = int(iC.x + .5) + ${CABEZA} + int(_pieza + .5) * 2; vec4 t = filaP(b), q = filaP(b + 1); vR = l; vBase = iC.x; l = rota(q, l * abs(t.w)) + t.xyz; n = rota(q, n); return t.w; }
  #endif
`;
export const PIEZAS_F = /* glsl */`
  #ifdef PIEZAS
    uniform highp sampler2D uPiezas; uniform sampler2D uGrieta; varying vec3 vR; flat varying float vBase;
    vec4 filaP(int i) { return texelFetch(uPiezas, ivec2(i % ${ANCHO_PIEZAS}, i / ${ANCHO_PIEZAS}), 0); }
    /** Grietas que nacen en cada impacto y un desconchón en el centro. rgb = color, a = cuánto tapa. */
    vec4 grietas(float dist) {
      vec4 s = vec4(0.); int b = int(vBase + .5);
      for (int i = 0; i < 4; i++) {
        vec4 g = filaP(b + i * 2); if (g.w <= 0.) continue; vec3 d = vR - g.xyz; float l = length(d); if (l > g.w) continue;
        vec3 n = filaP(b + i * 2 + 1).xyz, a = normalize(abs(n.y) < .9 ? vec3(n.z, 0., -n.x) : vec3(1., 0., 0.)), c = cross(n, a); vec2 u = vec2(dot(d, a), dot(d, c)) / g.w * .5 + .5;
        vec4 t = textureLod(uGrieta, u, clamp(log2(dist * .35 / g.w), 0., 7.)); float k = t.a * (1. - smoothstep(.80, 1., l / g.w)), m = l + (t.r - .5) * .06, r = min(.34, g.w * .13);
        vec3 co = mix(vec3(.17, .14, .18), vec3(.80, .76, .71), t.r); float h = 1. - smoothstep(r * .8, r, m); co = mix(co, mix(vec3(.38, .35, .34), vec3(.66, .62, .58), smoothstep(r * .15, r, m)), h); k = max(k * .92, h); if (k > s.a) s = vec4(co, k);
      } return s; }
  #endif
`;
export const comunes = (...n) => Object.fromEntries(n.map(k => [k, U[k]]));

const GIRA_PIEZA = /* glsl */`
  #ifdef PIEZAS
    attribute vec4 iA, iB, iD; varying float vSol; vec3 gira(vec3 v) { float s = sin(iA.w), c = cos(iA.w); return vec3(c * v.x + s * v.z, v.y, -s * v.x + c * v.z); } ${PIEZAS_V}
  #endif`;
// Datos por instancia: aLuz = sol abajo, sol arriba, altura de la pieza; aTinte = color propio.
const INST_V = /* glsl */`attribute vec3 aLuz, aTinte; varying float vSol;
  float solInst(mat4 inst, vec3 mundo) { return mix(aLuz.x, aLuz.y, smoothstep(0., 1., (mundo.y - inst[3].y) / aLuz.z)); }`;
// ------------------------------------------------------------------ escenario
export function matEscenario({ mapa = null, luz = null, tipo = 'liso', dinamico = false, instancia = false, piezas = false } = {}) {
  const d = {}; if (piezas) d.PIEZAS = 1; if (mapa) d.CON_MAPA = 1; if (luz) d.CON_LUZ = 1; d['TIPO_' + tipo.toUpperCase()] = 1; if (dinamico) d.DINAMICO = 1; if (instancia) d.CON_INST = 1;
  return new THREE.ShaderMaterial({
    defines: d, side: piezas ? THREE.DoubleSide : THREE.FrontSide, uniforms: { ...comunes('uSol', 'uTiempo', 'uSombraTex', 'uSombraMat', 'uSombraPx'), ...uRoto, uMapa: { value: mapa }, uLuz: { value: luz } },
    vertexShader: /* glsl */`
      attribute vec3 color; attribute vec2 uv1; varying vec2 vUv, vUv1; varying vec3 vCol, vN, vM;
      #ifdef CON_INST
        ${INST_V}
      #endif
      ${GIRA_PIEZA}
      void main() {
        vUv = uv; vUv1 = uv1; vCol = color;
        #ifdef USE_INSTANCING
          mat4 m = modelMatrix * instanceMatrix;
        #else
          mat4 m = modelMatrix;
        #endif
        vN = normalize(mat3(m) * normal); vec4 w = m * vec4(position, 1.); vM = w.xyz; gl_Position = projectionMatrix * viewMatrix * w;
        #ifdef CON_INST
          vSol = solInst(instanceMatrix, w.xyz); vCol *= aTinte;
        #endif
        #ifdef PIEZAS
          vN = normalize(gira(mat3(modelMatrix) * normal)); vec3 l = gira((modelMatrix * vec4(position, 1.)).xyz * iB.w); vSol = mix(iD.x, iD.y, smoothstep(0., 1., l.y / iD.z)); vCol *= iB.rgb; vUv = uv * iC.w + iC.yz; mueve(l, vN); vM = l + iA.xyz; gl_Position = projectionMatrix * viewMatrix * vec4(vM, 1.);
        #endif
      }`,
    fragmentShader: /* glsl */`
      #if defined(CON_INST) || defined(PIEZAS)
        varying float vSol;
      #endif
      ${PIEZAS_F}
      uniform sampler2D uMapa, uLuz; uniform float uTiempo; varying vec2 vUv, vUv1; varying vec3 vCol, vN, vM;
      ${NIEBLA} ${SOMBRA}
      void main() {
        vec3 base = vCol; vec3 N = normalize(vN); vec3 V = normalize(cameraPosition - vM);
        #ifdef PIEZAS
          if (dot(N, V) < 0.) N = -N;
        #endif
        #ifdef CON_MAPA
          #ifdef TIPO_MADERA
            base *= mix(.80, 1.08, texture2D(uMapa, vUv * vec2(3.2, .35)).g);
          #else
            base *= texture2D(uMapa, vUv).rgb;
          #endif
        #endif
        #ifdef PIEZAS
          vec4 gr = grietas(length(cameraPosition - vM)); base = mix(base, gr.rgb, gr.a);
        #endif
        #ifdef CON_LUZ
          vec3 L = texture2D(uLuz, vUv1).rgb; float sol = smoothstep(.10, .24, L.r); float nl = L.r; float ao = L.g; float reb = L.b;
        #else
          float nl = max(dot(N, uSol), 0.); float sol = smoothstep(.02, .10, nl); float ao = .80 + .20 * N.y; float reb = .22;
        #endif
        #if defined(CON_INST) || defined(PIEZAS)
          sol *= vSol;
        #endif
        sol *= sombraDin(vM, .0022);
        // sombra fría y luminosa, sol cálido; el rebote templa las zonas cerradas
        vec3 amb = mix(vec3(.36, .37, .56), vec3(.60, .65, .86), smoothstep(.05, .95, ao));
        vec3 c = base * (amb + vec3(.60, .46, .19) * sol * (.86 + .22 * smoothstep(.35, .95, nl)) + vec3(.42, .30, .20) * reb * (1. - .5 * sol));
        #ifdef CON_LUZ
          c *= mix(vec3(.70, .66, .80), vec3(1.), smoothstep(.10, .55, ao));         // sombra de contacto: también se nota a pleno sol
        #endif
        c = mix(c, c * c * 1.12, .16 * (1. - sol));                 // sombras un punto más saturadas
        #ifdef TIPO_VIDRIO
          vec3 r = reflect(-V, N); vec3 ci = mix(vec3(.84, .92, .94), vec3(.33, .58, .82), smoothstep(-.05, .55, r.y));
          float raya = smoothstep(.47, .5, abs(fract(vUv.x * .9 + vUv.y * .55 + dot(V, vec3(.5, .2, .4))) - .5)); raya += .6 * smoothstep(.465, .48, abs(fract(vUv.x * .9 + vUv.y * .55 + .16 + dot(V, vec3(.5, .2, .4))) - .5));
          vec3 dentro = mix(vec3(.13, .19, .27), vec3(.24, .33, .41), vUv.y); float fr = .42 + .5 * pow(1. - max(dot(N, V), 0.), 2.);
          c = mix(dentro, ci * vCol * 1.35, fr) * mix(.68, 1.06, sol) + raya * .13 * mix(.4, 1., sol);
        #endif
        #ifdef TIPO_FAROL
          c = vCol * (.90 + .16 * sol);
        #endif
        #if defined(PIEZAS) && defined(TIPO_VIDRIO)
          c = mix(c, vec3(.86, .93, .95), gr.a * .75);
        #endif
        #ifdef TIPO_LEJOS
          vec2 q = vUv / vec2(2.1, 3.1); vec2 f = fract(q); float h = fract(sin(dot(floor(q), vec2(12.9, 78.2))) * 43758.5); float v = step(.25, f.x) * step(f.x, .75) * step(.28, f.y) * step(f.y, .78) * step(abs(N.y), .5);
          c = vCol * mix(vec3(.58, .64, .88), vec3(1.10, 1.02, .90), smoothstep(-.05, .12, dot(N, uSol))); c = mix(c, c * vec3(.62, .74, .88), v * (.5 + .3 * h));
        #endif
        gl_FragColor = vec4(niebla(c, vM), 1.);
      }`,
  });
}
export function matFollaje(mapa, instancia = false, piezas = false) {
  return new THREE.ShaderMaterial({
    side: THREE.DoubleSide, defines: piezas ? { PIEZAS: 1 } : instancia ? { CON_INST: 1 } : {}, uniforms: { ...comunes('uSol', 'uTiempo', 'uOnda', 'uSombraTex', 'uSombraMat', 'uSombraPx'), ...uRoto, uMapa: { value: mapa } },
    vertexShader: /* glsl */`
      attribute vec4 color; uniform float uTiempo; uniform vec4 uOnda; varying vec2 vUv; varying vec4 vCol; varying vec3 vN, vM;
      #ifdef CON_INST
        ${INST_V}
      #endif
      ${GIRA_PIEZA}
      void main() {
        #ifdef USE_INSTANCING
          mat4 m = modelMatrix * instanceMatrix;
        #else
          mat4 m = modelMatrix;
        #endif
        vUv = uv; vCol = color; vN = normalize(mat3(m) * normal); vec4 w = m * vec4(position, 1.);
        #ifdef CON_INST
          vSol = solInst(instanceMatrix, w.xyz); vCol.rgb *= aTinte;
        #endif
        #ifdef PIEZAS
          vN = normalize(gira(mat3(modelMatrix) * normal)); vec3 q = gira((modelMatrix * vec4(position, 1.)).xyz * iB.w); vSol = mix(iD.x, iD.y, smoothstep(0., 1., q.y / iD.z)); vCol.rgb *= iB.rgb; vUv = uv * iC.w + iC.yz; mueve(q, vN); w.xyz = q + iA.xyz;
        #endif
        float a = smoothstep(.2, 5., w.y); float f = uTiempo * 1.3 + w.x * .55 + w.z * .4; w.xyz += vec3(sin(f) * .05 + sin(f * 2.7 + w.y * 2.) * .022, sin(f * 1.9 + w.x) * .018, cos(f * .9) * .04) * (.25 + a);
        vec2 d = w.xz - uOnda.xy; float l = length(d); w.xz += d / max(l, .1) * uOnda.w * exp(-pow((l - uOnda.z) / 1.6, 2.)) * (.3 + a) * .55;     // la onda expansiva sacude las copas
        vM = w.xyz; gl_Position = projectionMatrix * viewMatrix * w;
      }`,
    fragmentShader: /* glsl */`
      uniform sampler2D uMapa; varying vec2 vUv; varying vec4 vCol; varying vec3 vN, vM; ${NIEBLA} ${SOMBRA}
      #if defined(CON_INST) || defined(PIEZAS)
        varying float vSol;
      #endif
      void main() {
        vec4 t = texture2D(uMapa, vUv); if (t.a < .48) discard; vec3 N = normalize(vN); vec3 V = normalize(cameraPosition - vM);
        float s = dot(N, uSol) * .55 + .45 + (t.r - .8) * .55; s *= mix(.55, 1., vCol.a);
        #if defined(CON_INST) || defined(PIEZAS)
          s *= mix(.55, 1., vSol);
        #endif
        vec3 b = vCol.rgb; vec3 c = b * vec3(.40, .45, .68); c = mix(c, b * vec3(.70, .74, .84), smoothstep(.30, .34, s)); c = mix(c, b * vec3(1.10, 1.06, .92), smoothstep(.50, .55, s)); c = mix(c, b * vec3(1.26, 1.20, .96) + .045, smoothstep(.76, .80, s));
        c += vec3(.20, .17, .05) * smoothstep(.72, .95, 1. - abs(dot(N, V))) * smoothstep(.1, .6, dot(-V, uSol) * .5 + .5) * .6;       // borde translúcido
        gl_FragColor = vec4(niebla(c, vM), 1.);
      }`,
  });
}
export function matCielo(mapa) {
  return new THREE.ShaderMaterial({ side: THREE.BackSide, depthWrite: false, uniforms: { ...comunes('uSol', 'uTiempo'), uMapa: { value: mapa } },
    vertexShader: `varying vec3 vD; void main() { vD = position; vec4 p = projectionMatrix * mat4(mat3(viewMatrix)) * vec4(position, 1.); gl_Position = p.xyww; }`,
    fragmentShader: /* glsl */`uniform sampler2D uMapa; uniform vec3 uSol; uniform float uTiempo; varying vec3 vD;
      void main() { vec3 d = normalize(vD); float el = asin(clamp(d.y, -1., 1.)) / 1.22; vec2 uv = vec2(atan(d.x, -d.z) / 6.28318 + .5175 + uTiempo * .00035, clamp(el, .004, .996));
        vec3 c = texture2DLodEXT(uMapa, uv, 0.).rgb; float s = max(dot(d, uSol), 0.); c += vec3(1., .86, .58) * (pow(s, 6.) * .20 + pow(s, 60.) * .35) + vec3(1.) * smoothstep(.9975, .9985, s); c = mix(c, vec3(.80, .90, .94), smoothstep(.02, -.06, d.y));
        gl_FragColor = vec4(c, 1.); }`.replace('texture2DLodEXT', 'textureLod') });
}
// ------------------------------------------------------------------ personaje
const PIEL_VERT = /* glsl */`
  #include <skinning_pars_vertex>
  #include <morphtarget_pars_vertex>
  vec3 vPos, vNor;
  void posar() { vec3 objectNormal = normal; vec3 transformed = position;
    #include <morphtarget_vertex>
    #ifdef USE_SKINNING
      #include <skinbase_vertex>
      #include <skinnormal_vertex>
      #include <skinning_vertex>
    #endif
    vPos = transformed; vNor = objectNormal; }`;
export function matHeroe(mapa) {
  return new THREE.ShaderMaterial({ side: THREE.DoubleSide, defines: { AUTOSOMBRA: 1 },
    uniforms: { ...comunes('uSol', 'uSombraTex', 'uSombraMat', 'uSombraPx'), uMapa: { value: mapa }, uEnSol: { value: 1 }, uCarga: { value: 0 } },
    vertexShader: /* glsl */`attribute vec4 color; varying vec2 vUv; varying vec4 vCol; varying vec3 vN, vM; ${PIEL_VERT}
      void main() { posar(); vUv = uv; vCol = color; vN = normalize(mat3(modelMatrix) * vNor); vec4 w = modelMatrix * vec4(vPos, 1.); vM = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }`,
    fragmentShader: /* glsl */`
      uniform sampler2D uMapa; uniform float uEnSol, uCarga; varying vec2 vUv; varying vec4 vCol; varying vec3 vN, vM; ${NIEBLA} ${SOMBRA}
      void main() {
        vec3 b = texture2D(uMapa, vUv).rgb; b = mix(b, b * 1.35 + vec3(.015, .03, .035), step(.7, vCol.g) * step(vCol.g, .9)); vec3 N = normalize(vN); if (!gl_FrontFacing) N = -N; vec3 V = normalize(cameraPosition - vM); float ao = vCol.r, bri = vCol.g;
        float nl = dot(N, uSol); float s = nl * .5 + .5; s = s * mix(.62, 1.06, smoothstep(.25, .85, ao));
        float dir = 1.;
        #ifdef AUTOSOMBRA
          vec3 q = vM + N * .022, t1 = normalize(cross(uSol, vec3(0., 1., 0.))) * .021, t2 = cross(uSol, t1);       // tres muestras: funde las puntas del pelo en una mancha limpia
          dir = mix(1., (sombraDin(q + t2, .0035) + sombraDin(q + t1 - t2 * .5, .0035) + sombraDin(q - t1 - t2 * .5, .0035)) / 3., smoothstep(-.02, .18, nl));
        #endif
        float luz = smoothstep(.485, .515, s) * smoothstep(.35, .65, dir) * uEnSol;
        // tono de sombra propio de cada material: la piel se enrojece, la tela se enfría
        float piel = smoothstep(.12, .30, b.r - b.b) * smoothstep(.62, .50, b.r - b.b) * step(b.g, b.r * .80) * step(.5, b.r);
        vec3 so = b * mix(vec3(.60, .60, .82), vec3(.80, .60, .64), piel); vec3 lu = b * vec3(1.09, 1.035, .955);
        vec3 c = mix(so, lu, luz); float ter = smoothstep(.485, .515, s) * (1. - smoothstep(.515, .60, s)) * uEnSol * smoothstep(.35, .65, dir); c = mix(c, b * vec3(1.04, .86, .76), ter * .42);          // penumbra cálida en el límite
        c = mix(c, c * vec3(.60, .56, .74), (1. - smoothstep(.20, .46, ao)) * .85);                                       // segunda sombra en pliegues profundos
        if (!gl_FrontFacing) c = so * .62;
        vec3 H = normalize(uSol + V); float nh = max(dot(N, H), 0.);
        float pelo = step(.7, bri) * step(bri, .9); float metal = step(.92, bri);
        float banda = smoothstep(.0, .035, .085 - abs(dot(N, normalize(V + vec3(0., 1.05, 0.))) - .93 + (b.g - .25) * .22)); c += vec3(.20, .36, .40) * banda * pelo * mix(.30, 1., luz) * .72;
        c = mix(c, mix(c * .62, vec3(1., .86, .62), smoothstep(.90, .93, nh)), metal * .55 * smoothstep(.0, .3, nh)); c += vec3(1., .92, .8) * smoothstep(.955, .975, nh) * bri * (1. - pelo) * .34 * luz;
        float fr = 1. - max(dot(N, V), 0.); float ra = smoothstep(.64, .74, fr); c += (vec3(.62, .50, .32) * smoothstep(-.10, .35, nl) * uEnSol + vec3(.14, .20, .28) * smoothstep(.2, .9, N.y * .5 + .5)) * ra * mix(.35, .75, ao) * (.35 + b);
        c += vec3(1., .55, .22) * uCarga * smoothstep(.45, 1., fr) * .55;
        gl_FragColor = vec4(niebla(c, vM), 1.);
      }` });
}
export function matContorno(mapa, grosor = 1) {
  return new THREE.ShaderMaterial({ side: THREE.BackSide, uniforms: { ...comunes('uSol', 'uResol'), uMapa: { value: mapa }, uGrosor: { value: grosor } }, defines: mapa ? { CON_MAPA: 1 } : {},
    vertexShader: /* glsl */`attribute vec4 color; uniform vec2 uResol; uniform float uGrosor; varying vec2 vUv; varying vec3 vM, vCol; ${PIEL_VERT}
      #ifndef CON_MAPA
        attribute vec3 suave;
      #endif
      void main() { posar(); vUv = uv; vCol = color.rgb; vec4 w = modelMatrix * vec4(vPos, 1.); vM = w.xyz; vec4 p = projectionMatrix * viewMatrix * w;
        #ifdef CON_MAPA
          vec3 n = vNor; float g = color.b;
        #else
          vec3 n = suave; float g = 1.;
        #endif
        vec3 nv = normalize(mat3(viewMatrix) * mat3(modelMatrix) * n); vec2 d = normalize(nv.xy + 1e-5) * min(1., length(nv.xy) * 1.5);
        float px = uGrosor * g * clamp(5.2 / p.w, .34, 1.7) * uResol.y / 1080. * 2.05; p.xy += d * px / uResol * 2. * p.w; p.z += .0006 * p.w; gl_Position = p; }`,
    fragmentShader: /* glsl */`uniform sampler2D uMapa; varying vec2 vUv; varying vec3 vM, vCol; ${NIEBLA}
      void main() {
        #ifdef CON_MAPA
          vec3 b = texture2D(uMapa, vUv).rgb;
        #else
          vec3 b = vCol;
        #endif
        gl_FragColor = vec4(niebla(b * b * vec3(.30, .20, .26) + vec3(.045, .03, .055), vM), 1.); }` });
}
// Rostro: la luz se aplana en vertical para que la sombra dibuje un perfil limpio, como en el anime.
// color.g separa piel (0), ojo (.5) y tinta (.6), que no reciben sombra de forma.
export function matCara(mapa) {
  return new THREE.ShaderMaterial({ side: THREE.DoubleSide, uniforms: { ...comunes('uSol'), uMapa: { value: mapa }, uEnSol: { value: 1 }, uFrente: { value: new THREE.Vector3(0, 0, 1) } },
    vertexShader: /* glsl */`attribute vec4 color; varying vec2 vUv; varying vec4 vCol; varying vec3 vN, vM; ${PIEL_VERT}
      void main() { posar(); vUv = uv; vCol = color; vN = normalize(mat3(modelMatrix) * vNor); vec4 w = modelMatrix * vec4(vPos, 1.); vM = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }`,
    fragmentShader: /* glsl */`uniform sampler2D uMapa; uniform float uEnSol; uniform vec3 uFrente; varying vec2 vUv; varying vec4 vCol; varying vec3 vN, vM; ${NIEBLA}
      void main() {
        vec3 b = texture2D(uMapa, vUv).rgb, N = normalize(vN), V = normalize(cameraPosition - vM), L = normalize(uSol * vec3(1., .22, 1.)); float piel = step(vCol.g, .2);
        float s = dot(N, L) * .5 + .5, ancho = max(fwidth(s), .006); float luz = smoothstep(.50 - ancho, .50 + ancho, s) * uEnSol;
        vec3 c = mix(b * vec3(.83, .63, .67), b * vec3(1.09, 1.035, .955), luz); float ter = luz * (1. - smoothstep(.50, .56, s)); c = mix(c, b * vec3(1.05, .84, .74), ter * .5);
        c = mix(c, c * vec3(.80, .66, .74), (1. - smoothstep(.22, .50, vCol.r)) * .8);
        float fr = 1. - max(dot(N, V), 0.); c += vec3(.62, .50, .32) * smoothstep(.66, .74, fr) * smoothstep(-.10, .35, dot(N, uSol)) * uEnSol * .5 * (.35 + b);
        float l = smoothstep(-.25, .15, dot(uFrente, uSol)) * uEnSol; c = mix(b * mix(vec3(.80, .74, .88), vec3(1.03, 1., .97), l), c, piel);
        gl_FragColor = vec4(niebla(c, vM), 1.); }` });
}
export const matProfundidad = new THREE.ShaderMaterial({ side: THREE.DoubleSide, vertexShader: `${PIEL_VERT} void main() { posar();
  #ifdef USE_INSTANCING
    vPos = (instanceMatrix * vec4(vPos, 1.)).xyz;
  #endif
  gl_Position = projectionMatrix * modelViewMatrix * vec4(vPos, 1.); }`, fragmentShader: `void main() { gl_FragColor = vec4(1.); }`, colorWrite: false });
/** Mancha suave bajo los objetos móviles: los asienta en el suelo aunque estén a la sombra. */
export const matContacto = () => new THREE.ShaderMaterial({ transparent: true, depthWrite: false, blending: THREE.MultiplyBlending, premultipliedAlpha: true, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2,
  vertexShader: /* glsl */`attribute float aFuerza; varying vec2 vP; varying float vF; void main() { vP = position.xz * 2.; vF = aFuerza; gl_Position = projectionMatrix * viewMatrix * instanceMatrix * vec4(position, 1.); }`,
  fragmentShader: /* glsl */`varying vec2 vP; varying float vF; void main() { float k = 1. - smoothstep(.15, 1., length(vP)); gl_FragColor = vec4(mix(vec3(1.), vec3(.42, .38, .56), k * vF), 1.); }` });
