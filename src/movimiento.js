// Movimiento del héroe: aceleración, giro, gravedad, colisiones, y qué animación toca en cada momento.
// Todo avanza con el tiempo transcurrido: a 30, 60 o 120 FPS se recorre y se salta lo mismo.
import * as THREE from 'three';
import { ESCALON } from './colision.js';

export const GRAVEDAD = 20;                                  // la misma para el héroe y los objetos
const V_CAMINAR = 1.6, V_CORRER = 5.8, FRENADA = 13;         // V_CORRER y FRENADA son las de blender/poses.py
const V_SALTO = 6.6;                                         // sube 1,09 m; 0,66 s en el aire
const V_ESPRINT = 7.8, V_EXTREMA = 80, V_GIGANTE = 19;       // botón de carrera, carrera de superfuerza y salto gigante (9 m; 1,9 s)
const V_AIRE = 60, DERRAPE = V_EXTREMA / .6, CAIDA_DURA = 10;            // velocidad en el salto gigante, frenazo extremo y caída que ya es un impacto
const T_PATINA = V_EXTREMA / DERRAPE, T_PUNO = .045;             // derrape desde la velocidad máxima; y lo que tarda el puño en clavarse al caer (poses.py)
const RADIO = .38, PASO_FISICA = 1 / 90, RAD_CICLO = 100 * Math.PI / 180;      // radianes que gira el cuerpo en un ciclo de "girar"
// velocidad y metros por ciclo de cada marcha (la zancada la imprime blender/08_movimiento.py)
const MARCHAS = [['caminar', V_CAMINAR, 1.262], ['trotar', 3.5, 2.048], ['correr', V_CORRER, 2.848], ['correr_extremo', 12, 6.5]];      // la postura extrema entra entera a 12 m/s; de ahí a 18 sube la cadencia y después se alarga la zancada
const UNICOS = ['frenar_izq', 'frenar_der', 'salto_preparar', 'salto_subir', 'salto_caer', 'salto_aterrizar', 'super_preparar', 'super_subir', 'super_caer', 'super_aterrizar'];
const lim = THREE.MathUtils.clamp, suave = THREE.MathUtils.smoothstep, vuelta = a => Math.atan2(Math.sin(a), Math.cos(a)), S = new THREE.Vector3(), S2 = new THREE.Vector3();
const ABANICO = [0, -1.4, 1.4, -3, 3], LADOS = [[.8, 0], [-.8, 0], [0, .8], [0, -.8]];
const SOBRA = 2.8, V_LIMITE = 75;                          // metros por encima del borde en el salto a una azotea; velocidad máxima de caída

export class Movimiento {
  constructor(a) {
    this.a = a; this.v = 0; this.ac = 0; this.w = 0; this.vy = 0; this.rapidez = 0; this.fase = 0; this.faseGiro = 0; this.ladeo = 0; this.modo = 'suelo'; this.t = 0; this.pedido = 0; this.golpeSuelo = 0; this.pisada = 0; this.sentido = 1; this.carrera = this.fuerza = this.gigante = this.duro = false; this.origen = 0; this.sueloAnt = null; this.hundido = 0; this.sobreAgua = this.chapuzon = false; this.firme = new THREE.Vector3(0, .16, 2.2); this.tFirme = 0; this.v0 = V_SALTO; this.despegue = this.aterrizaje = 0; this.pend = -1; this.g = GRAVEDAD; this.techo = null;
    this.peso = {}; this.dur = {}; for (const n of ['reposo', 'caminar', 'trotar', 'correr', 'correr_extremo', 'derrapar', 'girar_izq', 'girar_der', ...UNICOS]) { const c = a[n]; this.dur[n] = c.getClip().duration; this.peso[n] = n === 'reposo' ? 1 : 0; c.play(); if (n !== 'reposo') c.timeScale = 0; if (UNICOS.includes(n)) { c.setLoop(THREE.LoopOnce); c.clampWhenFinished = true; } c.setEffectiveWeight(this.peso[n]); }
    this.meta = { ...this.peso };
  }
  get enSuelo() { return this.modo !== 'aire' && this.modo !== 'prepara'; }
  /** Un salto por pulsación: el pedido caduca enseguida, así que mantener el botón no repite. */
  pedirSalto() { this.pedido = .12; }
  /** Tras un viaje o una caída al agua: de pie y quieto en p. */
  recolocar(p) { this.v = this.vy = this.ac = this.rapidez = this.hundido = 0; this.sueloAnt = null; this.firme.copy(p); this.#pasa('suelo'); }
  #pasa(m) { this.modo = m; this.t = 0; }

  mover(h, dt, quiere, m, escena, objetos) {
    const p = h.raiz.position; this.pisada = this.despegue = this.aterrizaje = 0; this.chapuzon = false; this.pedido -= dt; const x0 = p.x, z0 = p.z;
    const n = Math.max(1, Math.ceil(dt / PASO_FISICA * Math.max(1, this.v / 20) - 1e-6)), d = dt / n; for (let i = 0; i < n && d > 0; i++) this.#paso(h, d, quiere, m, escena, objetos, p);
    // rapidez real: contra una pared las piernas no siguen corriendo
    if (dt > 1e-4) { const r = ((p.x - x0) * Math.sin(h.rumbo) + (p.z - z0) * Math.cos(h.rumbo)) / dt; this.rapidez += (lim(r, 0, this.v + .01) - this.rapidez) * (1 - Math.exp(-22 * dt)); if (r < this.v - .4 && this.enSuelo) this.v = Math.max(0, this.v + (Math.max(r, 0) - this.v) * (1 - Math.exp(-14 * dt))); }
  }
  #paso(h, dt, quiere, m, escena, objetos, p) {
    if (this.hundido > 0) return this.#hundir(dt, p, escena);
    this.t += dt; escena.ref = p.y; if (this.techo && this.modo !== 'aire' && this.modo !== 'prepara') this.techo = null; const T = this.techo; if (T && this.modo === 'aire' && this.t > .3 && m > .3 && (quiere.x * (T.x - p.x) + quiere.z * (T.z - p.z)) < -.6 * m * Math.hypot(T.x - p.x, T.z - p.z)) this.techo = null;      // empujar la palanca hacia atrás suelta la azotea
    const guia = this.techo, mueve = guia ? Math.hypot(guia.x - p.x, guia.z - p.z) > .3 : m > .08 && !h.ocupado; if (guia) quiere = S2.set(guia.x - p.x, 0, guia.z - p.z);
    const dif = mueve ? vuelta(Math.atan2(quiere.x, quiere.z) - h.rumbo) : 0, ad = Math.abs(dif);
    let vm = !mueve ? 0 : this.carrera ? (this.fuerza ? V_EXTREMA : V_ESPRINT) : m < .55 ? V_CAMINAR : V_CAMINAR + (m - .55) / .45 * (V_CORRER - V_CAMINAR), wm = 0;
    // ---- cambios de estado
    const M = this.modo;
    if (this.enSuelo && this.pedido > 0 && !h.ocupado) { this.pedido = 0; this.gigante = this.fuerza; this.techo = this.gigante ? this.#techo(p, mueve ? Math.atan2(quiere.x, quiere.z) : h.rumbo, escena) : null; this.tPrep = this.gigante ? (this.v > 7 ? .15 : .30) : this.v > 2.5 ? .07 : .12; this.#pasa('prepara'); }
    else if (M === 'prepara' && this.t >= this.tPrep) { this.g = GRAVEDAD; if (this.techo && this.v > 6) this.techo = this.#techo(p, h.rumbo, escena) ?? this.techo; this.v0 = this.vy = this.gigante ? V_GIGANTE : V_SALTO; if (this.techo) { const alto = this.techo.y - p.y; this.g = GRAVEDAD + 20 * suave(alto, 10, 140); this.v0 = this.vy = Math.max(V_GIGANTE, Math.sqrt(2 * this.g * (alto + SOBRA))); } this.despegue = this.vy; this.#pasa('aire'); }
    else if (h.ocupado && this.enSuelo) this.modo = 'suelo';
    else if (M === 'suelo' && this.v > 9 && (!mueve || ad > 2.0)) { this.#pasa('derrapa'); this.t = Math.max(0, (V_EXTREMA - this.v) / DERRAPE); }
    else if (M === 'derrapa' && (this.t >= this.dur.derrapar || mueve && (ad < 1.6 || this.v < 1.5))) this.#pasa('suelo');
    else if ((M === 'suelo' || M === 'aterriza' && !this.duro && this.t > .12) && this.v > 3.2 && (!mueve || ad > 2.0)) { this.primero = this.fase % 1 < .5 ? 'frenar_der' : 'frenar_izq'; this.#pasa('frena'); this.t = Math.max(0, (V_CORRER - this.v) / FRENADA); }      // el clip entra en el punto que corresponde a la velocidad
    else if (M === 'frena' && mueve && (ad < 1.6 || this.v < 1.5)) this.#pasa('suelo');
    else if (M === 'frena' && this.t >= this.dur.frenar_izq) this.#pasa('suelo');
    else if (M === 'suelo' && ad > .95 && this.v < 1.55) { this.sentido = Math.sign(dif); this.#pasa('gira'); }
    else if (M === 'gira' && (!mueve || ad < .6)) this.#pasa('suelo');
    else if (M === 'aterriza' && (this.t >= this.dur[this.duro ? 'super_aterrizar' : 'salto_aterrizar'] || mueve && this.t > (this.duro ? .44 : .14))) this.#pasa('suelo');
    const E = this.modo;
    // ---- giro: el cuerpo mira hacia donde va; rápido en parado, amplio al correr
    if (E === 'frena' && this.v > 0) this.t = Math.max(0, (V_CORRER - this.v) / FRENADA);
    if (E === 'derrapa' && this.v > 0) this.t = Math.min(T_PATINA, Math.max(0, (V_EXTREMA - this.v) / DERRAPE));      // al pararse sigue con la incorporación
    if (mueve && E !== 'frena' && E !== 'derrapa' && !(E === 'aterriza' && this.duro && this.t < .36)) {
      let dd = dif; if (E === 'gira' && ad > 2.6 && Math.sign(dif) !== this.sentido) dd += this.sentido * 2 * Math.PI;      // no duda entre los dos lados en la media vuelta
      const tope = E === 'aire' ? (this.gigante ? 3.4 : 1.6) : E === 'prepara' ? 2.5 : E === 'gira' ? 6.6 : THREE.MathUtils.lerp(6.2, 3.7, suave(this.v, 1.5, 5.5)) - 1.1 * suave(this.v, 6, V_EXTREMA); wm = lim(dd * 9, -tope, tope);
    }
    this.w += (wm - this.w) * (1 - Math.exp(-(h.ocupado ? 40 : 20) * dt)); if (h.ocupado) this.w = 0; h.rumbo += this.w * dt;
    // ---- velocidad: arranque progresivo, curvas más lentas y frenado constante
    if (E === 'aire' && guia) { const d = Math.hypot(guia.x - p.x, guia.z - p.z), q = this.vy * this.vy - 2 * this.g * (guia.y - p.y), t = q > 0 ? (this.vy + Math.sqrt(q)) / this.g : .1; h.rumbo += dif * (1 - Math.exp(-14 * dt)); this.v = Math.min(70, d / Math.max(.05, t - .04)) * Math.max(0, Math.cos(dif)); this.ac = 0; const l = RADIO + .25 + this.v * dt; if (this.vy > 0 && escena.altura(p.x + Math.sin(h.rumbo) * l, p.z + Math.cos(h.rumbo) * l, 900) > p.y + .3) this.v = 0; if (this.vy < 0 && p.y < guia.y - .6) this.techo = null; }      // va derecho a la azotea: llega encima justo al caer
    else if (E === 'aire' && this.gigante) { const va = mueve ? (this.carrera ? V_AIRE : 10) * Math.min(1, m * 1.25) * Math.max(0, Math.cos(dif)) : 0; this.v = Math.max(0, this.v + lim((va - this.v) * 4, mueve ? -16 : -6, 30) * dt); this.ac = 0; }
    else if (E === 'aire') { const a = mueve ? lim((vm * Math.max(0, Math.cos(dif)) - this.v) * 4, -3.5, 3.5) : -1.2; this.v = Math.max(0, this.v + a * dt); this.ac = 0; }
    else if (E === 'derrapa') { this.v = Math.max(0, this.v - DERRAPE * dt); this.ac = 0; }
    else if (E === 'frena') { this.v = Math.max(0, this.v - FRENADA * dt); this.ac = -FRENADA; }
    else {
      if (E === 'gira') vm = 0; else if (E === 'prepara') vm = this.v * (this.gigante ? .9 : .97); else { if (E === 'aterriza') vm = this.duro ? (this.t < .36 ? 0 : vm) : this.t < .14 ? this.v * .9 : vm; vm *= 1 - .62 * suave(ad, .35, 1.7); }
      const am = h.ocupado ? -this.v * 13 : lim((vm - this.v) * 9, this.v > 8 ? -Math.max(18, this.v * 1.5) : -11, this.v < V_CAMINAR ? 9.5 : this.fuerza ? (this.v > 6 ? 48 : 15) : 12); this.ac += (am - this.ac) * (1 - Math.exp(-(am < this.ac ? 30 : 16) * dt)); const va = this.v; this.v = Math.max(0, this.v + this.ac * dt); if ((va - vm) * (this.v - vm) < 0) { this.v = vm; this.ac = 0; }
    }
    const ax = p.x, az = p.z; p.x += Math.sin(h.rumbo) * this.v * dt; p.z += Math.cos(h.rumbo) * this.v * dt; objetos.chocar(p, .34, p.y); escena.chocar(p, RADIO);      // los muros mandan siempre
    if (E === 'aire') { const f = escena.sube - p.y; if (f > ESCALON && f < 1.35 && this.v > 1 && this.vy < 7) this.vy = Math.max(this.vy, Math.sqrt(2 * this.g * (f + .12))); }      // casi llega al borde: un último impulso y sube
    else this.#ladera(p, ax, az, escena);
    if (this.pend > 0 && (this.pend -= dt) <= 0) this.aterrizaje = this.golpeSuelo;      // el impacto llega con el puño, no con los pies
    // ---- vertical: gravedad con integración exacta; el suelo es el límite
    let suelo = escena.altura(p.x, p.z, p.y), origen = escena.origen; const agua = escena.mundo.terreno.nivelAgua(p.x, p.z); this.sobreAgua = false;
    if (suelo < agua - 1.05) {      // agua honda: a la carrera de superfuerza se corre por encima; si no, se hunde
      if (this.v > 8.5 && (E !== 'aire' || p.y > agua - .6)) { suelo = agua; origen = 9; this.sobreAgua = true; } else if (p.y <= agua - .1) { this.chapuzon = true; this.hundido = 1e-3; return; }
    }
    if (E !== 'aire') {      // el suelo baja de golpe (borde de azotea, barranco): a caer
      const baja = p.y - suelo; if (baja > .75 || this.v > 7 && this.sueloAnt !== null && origen === this.origen && (this.sueloAnt - suelo) / Math.max(1e-3, Math.hypot(p.x - ax, p.z - az)) > 1.5) { this.gigante = this.v > 8 || baja > 12; this.v0 = this.gigante ? V_GIGANTE : V_SALTO; this.vy = 0; this.g = GRAVEDAD; this.sueloAnt = null; this.#pasa('aire'); return; }
      if ((this.tFirme -= dt) < 0 && !this.sobreAgua && suelo > agua + .2) { this.tFirme = .4; if (escena.normal(p.x, p.z, S, .8).y > .85 && Math.abs(suelo - p.y) < .2) this.firme.set(p.x, suelo, p.z); }
    }
    if (E === 'aire') {
      p.y += this.vy * dt - .5 * this.g * dt * dt; this.vy = Math.max(-V_LIMITE, this.vy - this.g * dt);
      if (this.vy < 0) this.#esquiva(p, dt, suelo, escena, objetos);
      if (this.vy <= 0 && p.y <= suelo) { this.golpeSuelo = -this.vy; p.y = suelo; this.vy = 0; this.duro = this.golpeSuelo > CAIDA_DURA; if (this.duro) this.pend = T_PUNO; else this.aterrizaje = this.golpeSuelo; this.v *= this.duro ? .35 : .86; this.fase = .97; this.#pasa('aterriza'); }
      else if (p.y < suelo) p.y = suelo;
      this.sueloAnt = null;
    } else { if (this.sueloAnt !== null && origen === this.origen) p.y += suelo - this.sueloAnt; this.sueloAnt = suelo; this.origen = origen; p.y += (suelo - p.y) * (1 - Math.exp(-16 * dt)); if (p.y < suelo - .2) p.y = suelo - .2; }      // la pendiente se sigue exacta; bordillos: 16 cm repartidos en el paso; los pies se ajustan en pies.js
  }

  /** Busca la azotea que tiene delante y devuelve dónde caer, o null. Mira en abanico; más lejos cuanto más corre. */
  #techo(p, rumbo, escena) {
    const s = Math.sin(rumbo), c = Math.cos(rumbo), lejos = 11 + Math.min(this.v, 45) * 1.1; let d0 = 0, mejor = null, nota = 0; const alt = (x, z) => escena.altura(x, z, 900);
    for (let d = .6; d < (d0 ? Math.min(d0 + 15, lejos + 15) : lejos); d += .9) for (const l of ABANICO) {
      const e = l * Math.min(1, .3 + d * .12), x = p.x + s * d + c * e, z = p.z + c * d - s * e, y = alt(x, z); if (y - p.y < 2.6) continue; if (!d0) d0 = d; const n = y - .35 * (d - d0) - .25 * Math.abs(e); if (mejor && n <= nota) continue;
      if (escena.mundo.terreno.altura(x, z) > y - 1.5) continue;      // una ladera no es una azotea
      let cae = 0; for (const [a, b] of LADOS) cae = Math.max(cae, Math.abs(alt(x + a, z + b) - y)); if (cae > .95 || mejor && n - cae * 2 <= nota) continue; let pico = 0; for (const [a, b] of LADOS) if (y - alt(x + a * 3, z + b * 3) > 1.5) pico += 4; if (mejor && n - cae * 2 - pico <= nota) continue;      // sitio para los dos pies; mejor llano que inclinado, y antes una terraza amplia que la punta de una aguja
      S.set(x, y, z); escena.chocar(S, RADIO, false, y); if (Math.hypot(S.x - x, S.z - z) > .02) continue; nota = n - cae * 2 - pico; mejor = { x, y, z };
    } return mejor;
  }
  /** Una pared de roca no se sube andando: se resbala a lo largo de ella. Con superfuerza se trepa mucho más. */
  #ladera(p, ax, az, escena) {
    const dx = p.x - ax, dz = p.z - az, d = Math.hypot(dx, dz); if (d < 1e-4) return; const T = escena.mundo.terreno, a = T.altura(ax, az), tope = this.fuerza ? 2.4 : 1.15; if (Math.abs(escena.ref - a) > .8) return;
    if ((T.altura(p.x, p.z) - a) / d <= tope) return; const e = .5, nx = T.altura(ax + e, az) - T.altura(ax - e, az), nz = T.altura(ax, az + e) - T.altura(ax, az - e), l = Math.hypot(nx, nz) || 1, k = Math.max(0, (dx * nx + dz * nz) / l); p.x = ax + dx - nx / l * k; p.z = az + dz - nz / l * k;
    if ((T.altura(p.x, p.z) - a) / d > tope) { p.x = ax; p.z = az; } else escena.chocar(p, RADIO);
  }
  /** En agua honda se hunde un momento y vuelve al último suelo firme: nunca se queda atrapado. */
  #hundir(dt, p, escena) { this.hundido += dt; this.v *= Math.exp(-6 * dt); this.modo = 'suelo'; p.y -= 1.9 * dt; if (this.hundido < .85) return; p.copy(this.firme); this.recolocar(p); escena.ref = p.y; this.vuelve = true; }
  /** Si va a caer sobre un obstáculo, se desvía poco a poco antes de tocarlo: nunca queda dentro ni salta de golpe. */
  #esquiva(p, dt, suelo, escena, objetos) {
    const falta = (this.vy + Math.sqrt(this.vy * this.vy + 2 * this.g * Math.max(0, p.y - suelo))) / this.g; if (falta > .8) return;
    S.copy(p); objetos.chocar(S, .34); S.y = suelo; const fijo = escena.chocar(S, RADIO, false, suelo, true); if (S.x === p.x && S.z === p.z) return;
    const tope = fijo ? Math.min(suelo + 5, escena.tope) : suelo + 1.1, resta = (this.vy + Math.sqrt(this.vy * this.vy + 2 * this.g * Math.max(0, p.y - tope))) / this.g, k = Math.min(1, dt / Math.max(dt, resta - .03));      // llega apartado justo antes de tocar su parte alta
    p.x += (S.x - p.x) * k; p.z += (S.z - p.z) * k;
  }
  /** Pesos y tiempos de los clips. libre = parte del cuerpo que no ocupa el golpe. */
  animar(dt, libre) {
    const { a, meta: M, peso: P, dur: D, modo: E } = this, v = this.rapidez; for (const k in M) M[k] = 0; let r = 13;
    // marcha: dos clips vecinos con la misma fase; la fase avanza con los metros recorridos
    let zan = MARCHAS[0][2]; const anda = suave(v, .08, 1.0), g = MARCHAS, i = v < g[1][1] ? 0 : v < g[2][1] ? 1 : 2, k = lim((v - g[i][1]) / (g[i + 1][1] - g[i][1]), 0, 1); zan = g[i][2] + (g[i + 1][2] - g[i][2]) * k; if (v > 18) zan *= v / 18;
    if (E === 'suelo') { M[g[i][0]] = anda * (1 - k); M[g[i + 1][0]] = anda * k; M.reposo = 1 - anda; r = v > .6 ? 15 : 9; }
    else if (E === 'gira') { M[this.sentido > 0 ? 'girar_izq' : 'girar_der'] = 1; r = 18; }
    else if (E === 'frena') { M[this.primero] = 1; r = 20; }
    else if (E === 'derrapa') { M.derrapar = 1; r = 16; }
    else if (E === 'prepara') { M[this.gigante ? 'super_preparar' : 'salto_preparar'] = 1; r = this.gigante ? 26 : 34; }
    else if (E === 'aire') { M[(this.gigante ? 'super_' : 'salto_') + (this.vy > 0 ? 'subir' : 'caer')] = 1; r = 30; }
    else { M[this.duro ? 'super_aterrizar' : 'salto_aterrizar'] = 1; r = 34; }
    let s = 0; const q = 1 - Math.exp(-r * dt); for (const n in M) { P[n] += (M[n] - P[n]) * q; if (P[n] < .002) P[n] = 0; s += P[n]; } for (const n in M) a[n].setEffectiveWeight((P[n] /= s) * libre);
    // pisadas en el instante del contacto
    const f0 = this.fase; if (E === 'suelo' && v > .05) this.fase += v * dt / zan; else if (E === 'suelo' && anda === 0) this.fase = 0; if (E === 'suelo' && v > 1 && Math.floor(this.fase * 2) !== Math.floor(f0 * 2)) this.pisada = Math.min(1, v / V_CORRER); this.fase %= 1;
    for (const [n] of MARCHAS) a[n].time = this.fase * D[n];
    this.faseGiro = (this.faseGiro + Math.abs(this.w) * dt / RAD_CICLO) % 1; if (P.girar_izq + P.girar_der < .02) this.faseGiro = .02; a.girar_izq.time = a.girar_der.time = this.faseGiro * D.girar_izq;
    // los clips únicos siguen a la física, no a un reloj propio
    const pon = (n, t) => { const c = a[n]; c.paused = false; c.enabled = true; c.time = lim(t, 0, D[n] - 1e-4); };
    if (E === 'frena') pon(this.primero, this.t); if (E === 'derrapa') pon('derrapar', this.t); if (E === 'prepara') { const n = this.gigante ? 'super_preparar' : 'salto_preparar'; pon(n, this.t / this.tPrep * D[n]); } if (E === 'aterriza') pon(this.duro ? 'super_aterrizar' : 'salto_aterrizar', this.t);
    if (E === 'aire') { const n = (this.gigante ? 'super_' : 'salto_') + (this.vy > 0 ? 'subir' : 'caer'), k = this.vy / this.v0; pon(n, (k > 0 ? 1 - k : -k) * D[n]); }
    const l = E === 'suelo' ? lim(-this.w * v * .011, -.17 - .09 * suave(v, 6, 14), .17 + .09 * suave(v, 6, 14)) : 0; this.ladeo += (l - this.ladeo) * (1 - Math.exp(-9 * dt));      // se inclina hacia dentro de la curva
  }
}
