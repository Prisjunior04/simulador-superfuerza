// Perfiles de calidad. "alta" es el valor por defecto; el juego nunca la baja por su cuenta:
// si detecta pocos FPS solo lo sugiere (ver main.js). La segunda línea de cada uno es la del mundo abierto:
// radio de carga (m), distancias de detalle, hierba y tamaño de las sombras.
export const PERFILES = {
  alta:        { nombre: 'Alta',        pixeles: 2.0,  sombra: 1024, autosombra: true,  mallaHeroe: 'alta',  follaje: 1.0,  lod: 1.0,  contornoObjetos: true,  polvo: 44, escombros: 34, petalos: 60, cuerpos: 70, rotos: 48,
                 carga: 620, lodMundo: 1.0,  vista: 1.0,  plaza: 240, terreno: 1.0,  hierba: 11000, radioHierba: 42, sombraMundo: 2048, radioSombra: 125, trozoSombra: 90000 },
  rendimiento: { nombre: 'Rendimiento', pixeles: 1.15, sombra: 512,  autosombra: false, mallaHeroe: 'medio', follaje: 0.62, lod: 0.55, contornoObjetos: false, polvo: 22, escombros: 16, petalos: 0, cuerpos: 44, rotos: 36,
                 carga: 480, lodMundo: 0.62, vista: 0.75, plaza: 170, terreno: 0.8,  hierba: 4200,  radioHierba: 30, sombraMundo: 1536, radioSombra: 110, trozoSombra: 60000 },
  ligera:      { nombre: 'Ligera',      pixeles: 0.80, sombra: 512,  autosombra: false, mallaHeroe: 'medio', follaje: 0.42, lod: 0.35, contornoObjetos: false, polvo: 14, escombros: 10, petalos: 0, cuerpos: 26, rotos: 24,
                 carga: 380, lodMundo: 0.40, vista: 0.55, plaza: 125, terreno: 0.65, hierba: 0,     radioHierba: 20, sombraMundo: 1024, radioSombra: 90,  trozoSombra: 40000 },
};
const CLAVE_SENS = 'superfuerza.sensibilidad';
export function sensibilidad() { try { const v = parseFloat(localStorage.getItem(CLAVE_SENS)); return v >= .3 && v <= 2.5 ? v : 1; } catch { return 1; } }
export function recordarSens(v) { try { localStorage.setItem(CLAVE_SENS, v); } catch { /* sin almacenamiento */ } }
const CLAVE = 'superfuerza.calidad';
export function perfilInicial() {
  const p = new URLSearchParams(location.search).get('calidad');
  if (PERFILES[p]) return p;
  try { const g = localStorage.getItem(CLAVE); if (PERFILES[g]) return g; } catch { /* almacenamiento bloqueado */ }
  return 'alta';
}
export function recordar(p) { try { localStorage.setItem(CLAVE, p); } catch { /* sin almacenamiento */ } }
