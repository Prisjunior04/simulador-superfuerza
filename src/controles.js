// Entrada táctil, ratón y teclado -> { mover:{x,y}, girar:{x,y}, golpe, salto } y los interruptores carrera y fuerza
export class Controles {
  constructor(lienzo) {
    this.mover = { x: 0, y: 0 }; this.girar = { x: 0, y: 0 }; this.golpe = this.salto = false; this.carrera = this.fuerza = this.lento = false; this.sens = 1; this.parado = 0; this.r = { x: 0, y: 0, giro: { x: 0, y: 0 }, golpe: false, salto: false, sostiene: false }; this.dedo = null; this.teclas = new Set(); this.pal = null; this.cam = null; const caja = document.getElementById('palanca'), perilla = caja.firstElementChild, R = 52;
    const fin = () => { this.pal = null; this.mover.x = this.mover.y = 0; perilla.style.transform = ''; caja.classList.remove('activa'); caja.style.cssText = ''; };
    lienzo.addEventListener('pointerdown', e => {
      try { lienzo.setPointerCapture(e.pointerId); } catch { /* puntero sintético */ }
      if (e.pointerType !== 'mouse' && e.clientX < innerWidth * .48 && !this.pal) { this.pal = { id: e.pointerId, x: e.clientX, y: e.clientY }; caja.style.cssText = `left:${e.clientX}px;top:${e.clientY}px;bottom:auto`; caja.classList.add('activa'); }
      else if (!this.cam) this.cam = { id: e.pointerId, x: e.clientX, y: e.clientY };
    });
    lienzo.addEventListener('pointermove', e => {
      if (this.pal?.id === e.pointerId) { let x = e.clientX - this.pal.x, y = e.clientY - this.pal.y; const l = Math.hypot(x, y); if (l > R) { x *= R / l; y *= R / l; } this.mover.x = x / R; this.mover.y = y / R; perilla.style.transform = `translate(${x}px,${y}px)`; }
      else if (this.cam?.id === e.pointerId) { const k = this.sens * 5.2 / Math.min(innerWidth, innerHeight * 1.4); this.girar.x += (e.clientX - this.cam.x) * k; this.girar.y += (e.clientY - this.cam.y) * k; this.cam.x = e.clientX; this.cam.y = e.clientY; }
    });
    const sube = e => { if (this.pal?.id === e.pointerId) fin(); if (this.cam?.id === e.pointerId) this.cam = null; }; for (const n of ['pointerup', 'pointercancel', 'lostpointercapture']) lienzo.addEventListener(n, sube);
    const b = document.getElementById('golpe'); b.addEventListener('pointerdown', e => { e.preventDefault(); try { b.setPointerCapture(e.pointerId); } catch { /* puntero sintético */ } this.golpe = true; this.dedo = e.pointerId; b.classList.add('activa'); }); this.suelta = e => { if (e && e.pointerId !== this.dedo) return; this.dedo = null; b.classList.remove('activa'); }; for (const n of ['pointerup', 'pointercancel', 'lostpointercapture']) b.addEventListener(n, this.suelta);      // mantener = ráfaga: el dedo puede resbalar fuera del botón sin cortarla
    // el salto se pide al pulsar, nunca por mantener
    const s = document.getElementById('salto'); s.addEventListener('pointerdown', e => { e.preventDefault(); this.salto = true; s.classList.add('activa'); }); for (const n of ['pointerup', 'pointercancel', 'pointerleave']) s.addEventListener(n, () => s.classList.remove('activa'));
    // carrera y superfuerza se encienden y apagan con un toque: el pulgar queda libre para la cámara
    this.bC = document.getElementById('carrera'); this.bF = document.getElementById('fuerza'); this.bC.addEventListener('pointerdown', e => { e.preventDefault(); this.pon('carrera', !this.carrera); }); this.bF.addEventListener('pointerdown', e => { e.preventDefault(); this.pon('fuerza', !this.fuerza); });
    this.bL = document.getElementById('lento'); this.bL.addEventListener('pointerdown', e => { e.preventDefault(); this.pon('lento', !this.lento); });
    addEventListener('keydown', e => { if (e.repeat || e.target.closest?.('#ajustes')) return; if (e.code === 'KeyK') this.salto = true; if (e.code === 'KeyE') this.pon('carrera', !this.carrera); if (e.code === 'KeyQ') this.pon('fuerza', !this.fuerza); if (e.code === 'KeyL') this.pon('lento', !this.lento); this.teclas.add(e.code); if (e.code === 'Space' || e.code === 'KeyJ') { if (e.target.closest?.('#barra')) return; e.preventDefault(); this.golpe = true; } }); addEventListener('keyup', e => this.teclas.delete(e.code)); addEventListener('blur', () => { this.teclas.clear(); fin(); this.suelta(); this.cam = null; this.pon('carrera', false); }); addEventListener('contextmenu', e => e.preventDefault());
  }
  pon(n, si) { if (this[n] === si) return; this[n] = si; this.parado = performance.now(); const b = n === 'carrera' ? this.bC : n === 'lento' ? this.bL : this.bF; b.classList.toggle('puesta', si); b.setAttribute('aria-pressed', si); if (n === 'fuerza') this.alCambiar?.(si); }
  leer() { const t = this.teclas, k = (a, b) => t.has(a) || t.has(b); let x = this.mover.x + (k('KeyD', 'ArrowRight') ? 1 : 0) - (k('KeyA', 'ArrowLeft') ? 1 : 0), y = this.mover.y + (k('KeyS', 'ArrowDown') ? 1 : 0) - (k('KeyW', 'ArrowUp') ? 1 : 0); const l = Math.hypot(x, y); if (l > 1) { x /= l; y /= l; } if (t.has('ShiftLeft')) { x *= .5; y *= .5; } const r = this.r, ya = performance.now(); if (l > .08) this.parado = ya; else if (this.carrera && ya - this.parado > 900) this.pon('carrera', false);      // al soltar el joystick la carrera se apaga sola
    r.x = x; r.y = y; r.giro.x = this.girar.x; r.giro.y = this.girar.y; r.golpe = this.golpe; r.salto = this.salto; r.sostiene = this.dedo !== null || k('Space', 'KeyJ'); this.golpe = this.salto = false; this.girar.x = this.girar.y = 0; return r; }
}
