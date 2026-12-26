// Simulador Superfuerza · etapa 1: demo visual. Punto de entrada y bucle principal.
import * as THREE from 'three';
import { cargarTodo, url } from './recursos.js';
import { PERFILES, perfilInicial, recordar, sensibilidad, recordarSens } from './calidad.js';
import { U } from './materiales.js';
import { Escena } from './escena.js';
import { Mundo } from './mundo.js';
import { reducir } from './lod.js';
import { Heroe } from './heroe.js';
import { Camara } from './camara.js';
import { Controles } from './controles.js';
import { Objetos } from './objetos.js';
import { Contacto } from './contacto.js';
import { Efectos } from './efectos.js';
import { Punos } from './punos.js';
import { Golpe } from './golpe.js';
import { Destruccion } from './destruccion.js';
import { Sonido } from './sonido.js';

const nor = new THREE.Vector3(), $ = s => document.querySelector(s), params = new URLSearchParams(location.search), lienzo = $('#juego'), carga = $('#carga');
const fallo = m => { carga.querySelector('span').textContent = m; carga.classList.remove('fuera'); };
async function iniciar() {
  let renderer; try { renderer = new THREE.WebGLRenderer({ canvas: lienzo, antialias: true, powerPreference: 'high-performance', stencil: false }); } catch { return fallo('Este navegador no tiene WebGL 2 disponible.'); }
  renderer.outputColorSpace = THREE.LinearSRGBColorSpace; renderer.info.autoReset = false;
  const R = await cargarTodo(renderer, k => { carga.querySelector('i').style.width = k * 100 + '%'; });
  let cuerpo; R.heroe.scene.traverse(o => { if (o.isSkinnedMesh && o.material.name === 'heroe') cuerpo = o; }); const lod = await reducir(cuerpo.geometry);
  const escena = new Escena(R), mundo = escena.mundo = new Mundo(R, R.terreno, R.gltf, url, escena.fachadas); escena.scene.add(mundo.grupo); const heroe = new Heroe(R.heroe, lod), camara = new Camara(), control = new Controles(lienzo), sonido = new Sonido(), objetos = new Objetos(escena.scene, R.objetos, R.tex, R.datos, R.mundo.pruebas, (x, z) => R.terreno.altura(x, z)), fx = new Efectos(escena.scene, R.tex, objetos); objetos.fx = fx; fx.normal = (x, z) => escena.normal(x, z, nor); fx.altura = (x, z) => escena.altura(x, z); fx.punos = new Punos(escena.scene, heroe); const contacto = new Contacto(escena.scene, objetos);
  const j = { renderer, escena, mundo, heroe, camara, control, sonido, objetos, fx }, destruccion = j.destruccion = new Destruccion(j, R, R.gltf, url), golpe = j.golpe = new Golpe(j); escena.scene.add(heroe.raiz); heroe.raiz.position.set(0, R.datos.suelo, 2.2); camara.foco.copy(heroe.raiz.position).setY(1.5);
  let perfil = perfilInicial(), W = 0, H = 0; const bCal = $('#calidad'), bSon = $('#sonido');
  const medir = () => { W = innerWidth; H = innerHeight; const p = PERFILES[perfil], pr = Math.min(devicePixelRatio || 1, p.pixeles); renderer.setPixelRatio(pr); renderer.setSize(W, H, false); U.uResol.value.set(W * pr, H * pr); camara.medida(W, H); };
  const aplicar = n => { perfil = n; const p = PERFILES[n]; escena.calidad(p); mundo.calidad(p); fx.calidad(p); objetos.calidad(p); destruccion.calidad(p); heroe.calidad(p); bCal.textContent = 'Calidad: ' + p.nombre; medir(); };
  aplicar(perfil); addEventListener('resize', medir); bCal.onclick = () => { const l = Object.keys(PERFILES), n = l[(l.indexOf(perfil) + 1) % l.length]; aplicar(n); recordar(n); $('#aviso').hidden = true; bCal.blur(); }; bSon.onclick = () => { sonido.iniciar(); const s = sonido.alternar(); bSon.textContent = 'Sonido: ' + (s ? 'Sí' : 'No'); bSon.setAttribute('aria-pressed', s); bSon.blur(); };
  const bAj = $('#abrir'), panel = $('#ajustes'), rSens = $('#sens'), oSens = $('#sens-valor'), verSens = () => { oSens.textContent = Math.round(control.sens * 100) + ' %'; };
  bAj.onclick = () => { panel.hidden = !panel.hidden; bAj.setAttribute('aria-expanded', !panel.hidden); bAj.blur(); }; control.sens = sensibilidad(); rSens.value = control.sens; verSens(); rSens.oninput = () => { control.sens = +rSens.value; verSens(); recordarSens(control.sens); }; rSens.onchange = () => rSens.blur();
  control.alCambiar = si => { if (si) { sonido.iniciar(); sonido.carga(); if (heroe.mov.enSuelo) fx.anilloPolvo(foco.copy(heroe.raiz.position), .4, 8, 2.4, .2); } };
  addEventListener('pointerdown', () => sonido.iniciar()); addEventListener('keydown', () => sonido.iniciar(), { once: true });
  lienzo.addEventListener('webglcontextlost', e => { e.preventDefault(); fallo('Se perdió el contexto gráfico. Recarga la página.'); });
  const vel = new THREE.Vector3(), quiere = new THREE.Vector3(), dir = new THREE.Vector3(), foco = new THREE.Vector3(), verFps = params.has('fps') ? $('#fps') : null; if (verFps) verFps.hidden = false; let tPolvo = 0, prev = 'suelo', tiempo = 1;
  j.paso = real => {
    const reloj = real;      // la restauración cuenta segundos de verdad, también en cámara lenta
    tiempo += ((control.lento ? .5 : 1) - tiempo) * (1 - Math.exp(-10 * real)); real *= tiempo;      // cámara lenta: todo el juego va a la mitad, con entrada suave
    const p0 = heroe.raiz.position; vel.set(Math.sin(heroe.rumbo), 0, Math.cos(heroe.rumbo)).multiplyScalar(heroe.mov.v); mundo.actualizar(p0, vel); escena.ref = p0.y; const e = control.leer(), s = Math.sin(camara.az), c = Math.cos(camara.az); quiere.set(e.x * c + e.y * s, 0, -e.x * s + e.y * c); if (e.golpe) golpe.iniciar(quiere); golpe.elegir(e.eleccion, quiere);
    heroe.mov.carrera = control.carrera; heroe.mov.fuerza = control.fuerza; const dt = real * golpe.ritmo(real); U.uTiempo.value += dt; heroe.actualizar(dt, quiere, escena, U.uTiempo.value, objetos, e.salto); golpe.actualizar(dt); objetos.actualizar(dt, escena, heroe.raiz.position); destruccion.actualizar(dt, reloj);
    const mv = heroe.mov, p = heroe.raiz.position, v = heroe.rapidez, k = mv.pisada; dir.set(Math.sin(heroe.rumbo), 0, Math.cos(heroe.rumbo));
    if (k) { sonido.paso(k); if (k > .7) fx.polvoPaso(p, dir); }
    // superfuerza: polvo continuo, salida e impacto
    const der = mv.modo === 'derrapa' && mv.v > 1; if (der || mv.modo === 'suelo' && v > 8.5) { tPolvo -= dt; if (tPolvo <= 0) { tPolvo = .045 * PERFILES.alta.polvo / PERFILES[perfil].polvo; if (mv.sobreAgua) fx.salpica(p, p.y, 3, 2.2); else if (der) fx.derrape(p, dir); else fx.polvoCarrera(p, dir, Math.min(1, v / 18)); } }
    if (mv.modo === 'prepara' && mv.gigante && prev !== 'prepara') sonido.carga(); prev = mv.modo;
    if (mv.chapuzon) { fx.salpica(p, mundo.terreno.nivelAgua(p.x, p.z), 26, 4); sonido.paso(1); } if (mv.vuelve) { mv.vuelve = false; camara.foco.copy(p).setY(p.y + 1.36); }
    zonas(real, p);
    if (mv.despegue > 10) { const y = escena.altura(p.x, p.z); fx.despegue(p, y); if (mv.techo) { fx.aterrizaje(p, y, 1); destruccion.pisoton(p, .3); camara.golpeSuelo(.7); sonido.explosion(.5); } sonido.silbido(); }
    if (mv.aterrizaje) { const f = Math.min(1, mv.aterrizaje / 19); if (mv.duro) { fx.aterrizaje(heroe.puno(foco), escena.altura(foco.x, foco.z), f); destruccion.pisoton(foco, f); camara.golpeSuelo(f); golpe.pausa = .07 * f; sonido.impacto(false); try { navigator.vibrate?.([20, 25, 45]); } catch { /* no disponible */ } } else { sonido.paso(1); fx.polvoPaso(p, dir); fx.polvoPaso(p, dir.negate()); } }
    fx.velocidad(heroe.enRafaga ? .30 + .35 * golpe.poder : camara.rapida * THREE.MathUtils.smoothstep(Math.max(v, mv.modo === 'aire' && mv.gigante ? Math.abs(mv.vy) : 0), 8, 15) + camara.turbo * .4);
    fx.humoM.material.uniforms.uLuz.value = heroe.enSol; camara.actualizar(real, heroe, e.giro, escena, golpe.carga()); fx.actualizar(dt, real, camara.c);
  };
  j.dibujar = () => { renderer.info.reset(); foco.copy(heroe.raiz.position).add(dir.set(-Math.sin(camara.az) * 1.4, .6, -Math.cos(camara.az) * 1.4)); const lejos = mundo.dibujar(camara.c); escena.plaza.visible = escena.inst.grupo.visible = !lejos; if (!lejos) escena.inst.actualizar(camara.c, escena.lod); contacto.actualizar(escena, heroe); escena.sombra(renderer, foco, destruccion.fisica.activos || destruccion.vuelven.size ? destruccion.rotos.dinamica : null); mundo.sombras.actualizar(renderer, heroe.raiz.position, vel, 1 / 60); renderer.render(escena.scene, camara.c); };
  // ---- viajes y nombre de la zona
  const cartel = $('#zona'); let tZona = 0, zona = '', sel = $('#ir'); const zonas = (dt, p) => { tZona -= dt; if (tZona > 0) return; tZona = .5; const z = mundo.nombreZona(p.x, p.z); if (z === zona) return; zona = z; if (!z) return; cartel.textContent = z; cartel.classList.remove('ver'); void cartel.offsetWidth; cartel.classList.add('ver'); };
  for (const [n] of R.mundo.ir) sel.add(new Option(n, n));
  /** Lleva al héroe a un punto: espera a que el sector esté montado, así nunca aparece en el vacío. */
  j.ir = async (x, z, rot = 180) => { const p = heroe.raiz.position; if (typeof x === 'string') { const l = R.mundo.ir.find(i => i[0].toLowerCase() === x.toLowerCase()); if (!l) return false; [, x, z, rot] = l; } j.viaje = true; await mundo.preparar({ x, z }); let y = escena.altura(x, z, 60); p.set(x, y, z); escena.ref = y; heroe.mov.recolocar(p); heroe.rumbo = rot * Math.PI / 180; camara.az = heroe.rumbo + Math.PI; camara.foco.copy(p).setY(y + 1.36); camara.dReal = undefined; mundo.sombras.actualizar(renderer, p, vel.set(0, 0, 0), 9, true); j.viaje = false; return true; };
  sel.onchange = async () => { const n = sel.value; if (!n) return; sel.disabled = true; await j.ir(n); sel.disabled = false; sel.value = ''; sel.blur(); panel.hidden = true; bAj.setAttribute('aria-expanded', 'false'); };
  carga.querySelector('span').textContent = 'Levantando la ciudad'; const barra = k => { carga.querySelector('i').style.width = k * 100 + '%'; }; let np = 0; const paq = ['ciudad', 'calle', 'natura']; barra(0); await Promise.all(paq.map(n => mundo.mod.paquete(n).then(() => barra(++np / 4)))); const ir = params.get('ir'); if (!ir || !await j.ir(ir)) { await mundo.preparar(heroe.raiz.position, 200, k => barra(.75 + k * .25)); mundo.sombras.actualizar(renderer, heroe.raiz.position, vel, 9, true); }
  (async () => { for (const n of ['centro', 'casas', 'costa', 'puentes', 'industria', 'arena']) { try { await mundo.mod.paquete(n); } catch (e) { console.error('No se pudo cargar ' + n, e); } mundo.version++; } j.completo = true; document.documentElement.dataset.mundo = '1'; })();
  // compila todo antes de mostrar la escena: el primer golpe no se traba
  const oc = [...fx.gr, fx.suelo, fx.aire, fx.aire2, fx.dest, fx.traz, fx.est, fx.lin, fx.cono, fx.punos.m, ...fx.mini, ...fx.chis, ...Object.values(objetos.frag).flat().flatMap(s => s.l.map(f => f.g))], v = oc.map(o => o.visible); oc.forEach(o => { o.visible = true; }); const mu = destruccion.rotos.muestras(); escena.scene.add(...mu); j.paso(1 / 60); renderer.compile(escena.scene, camara.c); j.dibujar(); escena.scene.remove(...mu); mu[0].geometry.dispose(); await destruccion.pav; oc.forEach((o, i) => { o.visible = v[i]; });
  carga.classList.add('fuera'); setTimeout(() => { carga.hidden = true; carga.style.display = 'none'; }, 600);
  let ant = performance.now(), n = 0, ac = 0, lentos = 0, avisado = '';
  const bucle = a => {
    const d = Math.max(0, Math.min(.05, (a - ant) / 1000)), bruto = a - ant; ant = a; if (!j.viaje) j.paso(d); j.dibujar(); n++; ac += bruto;
    if (ac >= 1000) { const fps = n * 1000 / ac; if (verFps) verFps.textContent = `${fps.toFixed(0)} FPS · ${renderer.info.render.calls} dibujos · ${(renderer.info.render.triangles / 1000).toFixed(0)}k · ${mundo.dibujadas} piezas · ${mundo.S.size} sectores`; n = ac = 0; lentos = fps < 40 && document.visibilityState === 'visible' ? lentos + 1 : 0; if (lentos >= 6 && avisado !== perfil && perfil !== 'ligera') { avisado = perfil; lentos = 0; sugerir(); } }
  };
  const sugerir = () => { const a = $('#aviso'); a.innerHTML = '<span>El juego va por debajo de 40 FPS.</span><button type="button">Usar ' + (perfil === 'alta' ? 'Rendimiento' : 'Ligera') + '</button><button type="button" style="background:transparent">Seguir igual</button>'; a.hidden = false; const [s, no] = a.querySelectorAll('button'); s.onclick = () => bCal.click(); no.onclick = () => { a.hidden = true; }; };
  globalThis.juego = j; if (!params.has('prueba')) renderer.setAnimationLoop(bucle); document.documentElement.dataset.listo = '1';
}
iniciar().catch(e => { console.error(e); fallo('No se pudo cargar la demo: ' + e.message); });
