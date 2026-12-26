// Materiales del mundo abierto. Un único material para todos los módulos: qué textura toca y cómo se pinta
// (cristal, ventanas lejanas, muro cortina…) lo dice el alfa del color de vértice, así no hay cambios de estado.
import * as THREE from 'three';
import { U, NIEBLA, SOMBRA, comunes, PIEZAS_V, PIEZAS_F, uRoto } from './materiales.js';

/** Sombra fija del mundo: mapa fino alrededor del jugador y otro amplio para lo lejano. */
export const SOMBRA_MUNDO = /* glsl */`
  uniform highp sampler2DShadow uMunTex1, uMunTex2; uniform mat4 uMunMat1, uMunMat2;
  float sombraMundo(vec3 m, vec3 N) {
    vec3 q = (uMunMat1 * vec4(m + N * .14, 1.)).xyz; vec2 e = abs(q.xy - .5); float s;
    if (max(e.x, e.y) < .492) s = textureLod(uMunTex1, vec3(q.xy, min(q.z - .0005, .9999)), 0.);
    else { q = (uMunMat2 * vec4(m + N * .9, 1.)).xyz; e = abs(q.xy - .5); s = max(e.x, e.y) < .495 ? textureLod(uMunTex2, vec3(q.xy, min(q.z - .0012, .9999)), 0.) : 1.; }
    return smoothstep(.28, .72, s);
  }`;
const TODAS = ['uSol', 'uTiempo', 'uOnda', 'uSombraTex', 'uSombraMat', 'uSombraPx', 'uMunTex1', 'uMunTex2', 'uMunMat1', 'uMunMat2'];
export const uMundo = { uCapas: { value: null }, uHojas: { value: null } };
// instancia: iA = x, y, z, giro; iB = tinte, escala (negativa = el tinte es la pintura de la pieza)
const COLOCA = /* glsl */`attribute vec4 iA, iB; vec3 gira(vec3 v) { float s = sin(iA.w), c = cos(iA.w); return vec3(c * v.x + s * v.z, v.y, -s * v.x + c * v.z); } ${PIEZAS_V}`;

export function matMundo({ suelto = false, piezas = false } = {}) {
  return new THREE.ShaderMaterial({
    side: THREE.DoubleSide, defines: suelto ? { SUELTO: 1 } : piezas ? { PIEZAS: 1 } : {}, uniforms: { ...comunes(...TODAS), ...uMundo, ...uRoto },
    vertexShader: /* glsl */`attribute vec4 color; varying vec2 vUv; varying vec3 vCol, vN, vM; flat varying float vT; ${suelto ? '' : COLOCA}
      void main() { vUv = uv; vT = floor(color.a * 16.); vCol = color.rgb;
        #ifdef SUELTO
          vM = position; vN = normal;
        #else
          vN = normalize(gira(mat3(modelMatrix) * normal)); vec3 l = gira((modelMatrix * vec4(position, 1.)).xyz * abs(iB.w));
          #ifdef PIEZAS
            vUv = uv * iC.w + iC.yz; mueve(l, vN);
          #endif
          vM = l + iA.xyz;
          if (iB.w < 0. ? (vT < .5 || vT == 9.) : (vT == 1. || vT == 2. || vT == 11.)) vCol *= iB.rgb;
          #ifdef PIEZAS
            if (vT >= 12.) vCol *= iB.rgb;
          #endif
        #endif
        gl_Position = projectionMatrix * viewMatrix * vec4(vM, 1.); }`,
    fragmentShader: /* glsl */`precision highp sampler2DArray; uniform sampler2DArray uCapas; varying vec2 vUv; varying vec3 vCol, vN, vM; flat varying float vT; ${NIEBLA} ${SOMBRA} ${SOMBRA_MUNDO}
      ${PIEZAS_F} float az(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }
      void main() {
        vec3 base = vCol, N = normalize(vN), aCam = cameraPosition - vM; float d = length(aCam); vec3 V = aCam / d; if (dot(N, V) < 0. && abs(N.y) < .98) N = -N; int t = int(vT + .5);
        float capa = t == 1 || t == 4 ? 1. : t == 2 ? 2. : t == 3 ? 3. : t == 5 ? 4. : t == 6 ? 5. : t == 9 ? 6. : t == 12 ? 7. : t == 13 ? 8. : t == 14 ? 9. : 0.;
        vec3 tx = texture(uCapas, vec3(t == 4 ? vUv * vec2(3.2, .35) : vUv, capa)).rgb; if (t == 4) base *= mix(.80, 1.08, tx.g); else if (capa > 0.) base *= tx; else if (t == 11) base *= vec3(.90, .87, .85);
        #ifdef PIEZAS
          vec4 gr = grietas(d); if (t != 7 && t != 10) base = mix(base, gr.rgb, gr.a);
        #endif
        float nl = max(dot(N, uSol), 0.), sol = smoothstep(.02, .10, nl); if (sol > 0.) sol *= sombraMundo(vM, N) * sombraDin(vM, .0022); float ao = .80 + .20 * N.y;
        vec3 amb = mix(vec3(.36, .37, .56), vec3(.60, .65, .86), smoothstep(.05, .95, ao)); vec3 c = base * (amb + vec3(.60, .46, .19) * sol * (.86 + .22 * smoothstep(.35, .95, nl)) + vec3(.42, .30, .20) * .22 * (1. - .5 * sol)); c = mix(c, c * c * 1.12, .16 * (1. - sol));
        if (t == 7 || t == 10) {
          vec3 r = reflect(-V, N); vec3 ci = mix(vec3(.84, .92, .94), vec3(.33, .58, .82), smoothstep(-.05, .55, r.y)); float fr = .42 + .5 * pow(1. - max(dot(N, V), 0.), 2.);
          if (t == 7) { float k = vUv.x * .9 + vUv.y * .55 + dot(V, vec3(.5, .2, .4)); float raya = smoothstep(.47, .5, abs(fract(k) - .5)) + .6 * smoothstep(.465, .48, abs(fract(k + .16) - .5)); vec3 dentro = mix(vec3(.13, .19, .27), vec3(.24, .33, .41), vUv.y); c = mix(dentro, ci * vCol * 1.35, fr) * mix(.68, 1.06, sol) + raya * .13 * mix(.4, 1., sol); }
          else {      // muro cortina: paneles, montantes, antepechos y reflejo de nubes
            vec2 f = fract(vUv), w = max(fwidth(vUv), vec2(.002)), q = floor(vUv); float h = az(q), lej = smoothstep(.25, .9, max(w.x, w.y)); vec3 dentro = mix(vec3(.13, .20, .29), vec3(.25, .36, .45), f.y) * (.85 + .4 * h) + vec3(.30, .22, .08) * step(.90, h) * step(.3, f.y);
            float nube = smoothstep(.44, .60, az(floor(vec2(vM.y * .02 + r.x * 2., r.y * 3.))) * .3 + .35 + .25 * sin(vM.y * .055 + r.x * 5. + r.z * 3.) * sin(r.y * 6. + (vM.x + vM.z) * .03)); ci = mix(ci, vec3(.95, .97, .98), nube * .55); vec3 v = mix(dentro, ci * vCol * 1.35, fr + .10 + .10 * (h - .5)) * mix(.70, 1.08, sol);
            float mx = 1. - smoothstep(.045, .045 + w.x, min(f.x, 1. - f.x)), my = 1. - smoothstep(.13, .13 + w.y, f.y); vec3 marco = mix(vCol * vec3(.52, .57, .70), vCol * vec3(.98, .94, .88), sol); c = mix(v, marco, mix(max(mx * .75, my), .26, lej));
          }
        } else if (t == 8) c = vCol * (.90 + .16 * sol);
        else if (t == 11) {      // edificio lejano: las ventanas se pintan, no se modelan
          vec2 f = fract(vUv), w = max(fwidth(vUv), vec2(.002)); float h = az(floor(vUv)); vec2 k = smoothstep(vec2(.22, .25) - w, vec2(.22, .25) + w, f) * (1. - smoothstep(vec2(.78, .80) - w, vec2(.78, .80) + w, f)); float v = mix(k.x * k.y, .31, smoothstep(.35, .9, max(w.x, w.y))) * step(abs(N.y), .5);
          c = mix(c, mix(vec3(.20, .28, .38), vec3(.50, .68, .80), .25 + .5 * h) * mix(.8, 1.12, sol), v * .82);
        }
        #ifdef PIEZAS
          if (t == 7 || t == 10) c = mix(c, vec3(.86, .93, .95), gr.a * .75);      // el cristal se astilla en blanco
        #endif
        #ifdef SUELTO
          if (t == 13 || t == 12) c *= .97 + .05 * step(.5, az(floor(vM.xz * .25)));
        #endif
        gl_FragColor = vec4(niebla(c, vM), 1.);
      }`,
  });
}
export function matHojas({ piezas = false } = {}) {
  return new THREE.ShaderMaterial({
    side: THREE.DoubleSide, defines: piezas ? { PIEZAS: 1 } : {}, uniforms: { ...comunes(...TODAS), ...uMundo, ...uRoto },
    vertexShader: /* glsl */`attribute vec4 color; uniform float uTiempo; uniform vec4 uOnda; varying vec2 vUv; varying vec4 vCol; varying vec3 vN, vM; ${COLOCA}
      void main() { vUv = uv; vCol = color; vCol.rgb *= iB.rgb; vN = normalize(gira(mat3(modelMatrix) * normal)); vec3 l = (modelMatrix * vec4(position, 1.)).xyz * abs(iB.w); vec3 w = gira(l);
        #ifdef PIEZAS
          vUv = uv * iC.w + iC.yz; mueve(w, vN); l.y = max(0., w.y);
        #endif
        w += iA.xyz;
        float a = smoothstep(.2, 5., l.y), f = uTiempo * 1.3 + w.x * .55 + w.z * .4; w += vec3(sin(f) * .05 + sin(f * 2.7 + w.y * 2.) * .022, sin(f * 1.9 + w.x) * .018, cos(f * .9) * .04) * (.25 + a); vec2 d = w.xz - uOnda.xy; float q = length(d); w.xz += d / max(q, .1) * uOnda.w * exp(-pow((q - uOnda.z) / 1.6, 2.)) * (.3 + a) * .55;
        vM = w; gl_Position = projectionMatrix * viewMatrix * vec4(w, 1.); }`,
    fragmentShader: /* glsl */`uniform sampler2D uHojas; varying vec2 vUv; varying vec4 vCol; varying vec3 vN, vM; ${NIEBLA} ${SOMBRA} ${SOMBRA_MUNDO}
      void main() { vec4 t = texture2D(uHojas, vUv); float d = length(cameraPosition - vM); if (t.a < mix(.48, .30, smoothstep(30., 160., d)) || d < 4.2 && fract(52.98 * fract(dot(floor(gl_FragCoord.xy), vec2(.0671, .00584)))) > smoothstep(1.4, 4.2, d)) discard; vec3 N = normalize(vN), V = (cameraPosition - vM) / d; float s = dot(N, uSol) * .55 + .45 + (t.r - .8) * .55; s *= mix(.55, 1., vCol.a) * mix(.62, 1., sombraMundo(vM + uSol * 1.3, N));
        vec3 b = vCol.rgb, c = b * vec3(.40, .45, .68); c = mix(c, b * vec3(.70, .74, .84), smoothstep(.30, .34, s)); c = mix(c, b * vec3(1.10, 1.06, .92), smoothstep(.50, .55, s)); c = mix(c, b * vec3(1.26, 1.20, .96) + .045, smoothstep(.76, .80, s));
        c += vec3(.20, .17, .05) * smoothstep(.72, .95, 1. - abs(dot(N, V))) * smoothstep(.1, .6, dot(-V, uSol) * .5 + .5) * .6; gl_FragColor = vec4(niebla(c, vM), 1.); }`,
  });
}
/** Solo profundidad, para dibujar los mapas de sombra del mundo. */
export const matSombraMod = (hojas, piezas = 0) => new THREE.ShaderMaterial({ side: THREE.DoubleSide, colorWrite: false, defines: piezas ? { PIEZAS: 1 } : {}, uniforms: { ...uMundo, ...uRoto }, vertexShader: `${COLOCA} varying vec2 vUv; void main() { vUv = uv; vec3 l = gira((modelMatrix * vec4(position, 1.)).xyz * abs(iB.w));
  #ifdef PIEZAS
    vec3 n = vec3(0.); vUv = uv * iC.w + iC.yz; float e = mueve(l, n); if (${piezas === 2 ? 'e >= 0.' : 'e < 0.'}) { gl_Position = vec4(2., 2., 2., 1.); return; }      // la sombra fija ignora lo que se está moviendo; la dinámica solo dibuja eso
  #endif
  gl_Position = projectionMatrix * viewMatrix * vec4(l + iA.xyz, 1.); }`, fragmentShader: hojas ? 'uniform sampler2D uHojas; varying vec2 vUv; void main() { if (texture2D(uHojas, vUv).a < .4) discard; gl_FragColor = vec4(1.); }' : 'void main() { gl_FragColor = vec4(1.); }' });
export const matMarca = () => new THREE.ShaderMaterial({ polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -8, uniforms: { ...comunes(...TODAS), ...uMundo }, vertexShader: `varying vec3 vM; void main() { vM = position; gl_Position = projectionMatrix * viewMatrix * vec4(position, 1.); }`,
  fragmentShader: /* glsl */`precision highp sampler2DArray; uniform sampler2DArray uCapas; varying vec3 vM; ${NIEBLA} ${SOMBRA} ${SOMBRA_MUNDO} void main() { float g = texture(uCapas, vec3(vM.xz * .23, 1.)).g; float s = sombraMundo(vM, vec3(0., 1., 0.)) * sombraDin(vM, .0022); vec3 c = vec3(.90, .89, .85) * mix(.86, 1.04, g) * mix(vec3(.62, .67, .88), vec3(1.10, 1.04, .98), s); gl_FragColor = vec4(niebla(c, vM), 1.); }` });
/** Sombra de contacto al pie de edificios y muebles: los asienta en la acera. */
export const matPie = () => new THREE.ShaderMaterial({ transparent: true, depthWrite: false, blending: THREE.MultiplyBlending, premultipliedAlpha: true, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -12, vertexShader: `varying float vK; varying float vD; void main() { vK = uv.x; vec4 p = viewMatrix * vec4(position, 1.); vD = -p.z; gl_Position = projectionMatrix * p; }`, fragmentShader: `varying float vK, vD; void main() { gl_FragColor = vec4(mix(vec3(1.), vec3(.56, .53, .70), vK * vK * (1. - smoothstep(110., 200., vD))), 1.); }` });
export { U };
