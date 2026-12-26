// Sonido sintetizado con WebAudio: sin archivos. Se activa con el primer toque.
export class Sonido {
  constructor() { this.si = true; }
  iniciar() { if (this.x) { if (this.x.state === 'suspended') this.x.resume(); return; } const C = window.AudioContext || window.webkitAudioContext; if (!C) return; const x = this.x = new C(); this.m = x.createGain(); this.m.gain.value = this.si ? .8 : 0; const k = x.createDynamicsCompressor(); this.m.connect(k).connect(x.destination); const n = x.sampleRate * 1.5 | 0, b = this.r = x.createBuffer(1, n, x.sampleRate), d = b.getChannelData(0); for (let i = 0; i < n; i++) d[i] = Math.random() * 2 - 1; }
  alternar() { this.si = !this.si; if (this.m) this.m.gain.value = this.si ? .8 : 0; return this.si; }
  #ruido(t, dur, tipo, f0, f1, g, q = 1) { const x = this.x, s = x.createBufferSource(), f = x.createBiquadFilter(), v = x.createGain(); s.buffer = this.r; s.loop = true; f.type = tipo; f.Q.value = q; f.frequency.setValueAtTime(f0, t); f.frequency.exponentialRampToValueAtTime(f1, t + dur); v.gain.setValueAtTime(g, t); v.gain.exponentialRampToValueAtTime(.001, t + dur); s.connect(f).connect(v).connect(this.m); s.start(t, Math.random()); s.stop(t + dur); }
  #tono(t, dur, f0, f1, g, tipo = 'sine') { const x = this.x, o = x.createOscillator(), v = x.createGain(); o.type = tipo; o.frequency.setValueAtTime(f0, t); o.frequency.exponentialRampToValueAtTime(f1, t + dur); v.gain.setValueAtTime(g, t); v.gain.exponentialRampToValueAtTime(.001, t + dur); o.connect(v).connect(this.m); o.start(t); o.stop(t + dur); }
  carga() { if (!this.x) return; const t = this.x.currentTime; this.#ruido(t, .34, 'bandpass', 220, 900, .16, 2.5); this.#tono(t, .34, 55, 95, .22); }
  silbido() { if (!this.x) return; this.#ruido(this.x.currentTime, .16, 'bandpass', 2600, 500, .5, 1.2); }
  impacto(lleno) { if (!this.x) return; const t = this.x.currentTime; this.#ruido(t, .06, 'highpass', 1800, 900, .55); this.#tono(t, .62, 130, 30, 1.0); this.#tono(t, .16, 260, 70, .5, 'triangle'); this.#ruido(t + .01, .9, 'lowpass', 1500, 90, lleno ? .75 : .5); if (lleno) for (let i = 0; i < 6; i++) this.#ruido(t + .16 + Math.random() * .6, .07, 'bandpass', 900 + Math.random() * 1400, 500, .16, 3); }
  /** Algo se rompe: piedra grave y seca, madera que cruje, metal que resuena, hojas. f = 0..1 */
  rotura(mat, f) {
    if (!this.x || f < .03) return; const t = this.x.currentTime; if (mat === 'madera') { for (let i = 0; i < 4; i++) this.#ruido(t + i * .035 * Math.random(), .06, 'bandpass', 1400 + Math.random() * 1500, 500, .34 * f, 4); this.#tono(t, .14, 210, 80, .3 * f, 'triangle'); }
    else if (mat === 'metal') { const b = 260 + Math.random() * 260; this.#tono(t, .5, b, b * .97, .13 * f, 'triangle'); this.#tono(t, .32, b * 2.76, b * 2.7, .07 * f); this.#ruido(t, .05, 'highpass', 2600, 1500, .3 * f); }
    else if (mat === 'hoja') this.#ruido(t, .25, 'highpass', 3600, 1800, .14 * f); else { this.#ruido(t, .28, 'lowpass', 1100, 110, .6 * f); for (let i = 0; i < 3; i++) this.#ruido(t + .03 + Math.random() * .22, .06, 'bandpass', 700 + Math.random() * 1100, 380, .2 * f, 3); }
  }
  derrumbe(f) { if (!this.x) return; const t = this.x.currentTime; this.#ruido(t + .1, 1.6, 'lowpass', 520, 60, .85 * f); this.#tono(t + .1, 1.1, 62, 26, .6 * f); for (let i = 0; i < 7; i++) this.#ruido(t + .2 + Math.random() * 1.1, .10, 'bandpass', 400 + Math.random() * 900, 260, .22 * f, 2.5); }
  rehacer(f) { if (!this.x || f < .03) return; const t = this.x.currentTime; this.#ruido(t, .95, 'bandpass', 240, 1300, .22 * f, 1.6); this.#ruido(t + .95, .10, 'lowpass', 700, 130, .4 * f); }
  /** Puño de la ráfaga: seco y corto; el tono cambia para que no suene a máquina. */
  golpecito(n) { if (!this.x) return; const t = this.x.currentTime, a = 1 + (n * 7 % 5 - 2) * .09; this.#ruido(t, .05, 'bandpass', 2300 * a, 700, .30, 1.1); this.#tono(t, .09, 210 * a, 60, .34, 'triangle'); }
  explosion(f) { if (!this.x) return; const t = this.x.currentTime; this.#tono(t, 1.3, 90, 22, 1.0 * f); this.#ruido(t, 1.7, 'lowpass', 2600, 60, .8 * f); this.#ruido(t + .05, .5, 'bandpass', 3200, 300, .35 * f, .8); }
  paso(f) { if (!this.x) return; this.#ruido(this.x.currentTime, .07, 'lowpass', 520, 160, .10 * f); }
}
