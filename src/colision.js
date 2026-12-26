// Colisiones del mundo: cajas orientadas con altura y cubierta (parapeto, tejado, rampa) y círculos,
// repartidos en una rejilla de 16 m. Cada consulta mira solo la celda donde está el punto.
// No depende de three.js: se puede probar aparte.
const CEL = 16, BORDE = .6, RIM = .3;
const clave = (i, j) => (i + 512) * 1024 + j + 512;
export const ESCALON = .55;            // lo que se sube andando, sin saltar

export class Colision {
  constructor() { this.rejilla = new Map(); this.toca = null; this.sube = -Infinity; }
  /** l = lista de {tipo, x, z, ...}; se guarda en qué celdas quedó para poder quitarla al descargar el sector. */
  anadir(l) {
    for (const o of l) {
      const ex = (o.r ?? Math.abs(o.c) * o.hw + Math.abs(o.s) * o.hd) + BORDE, ez = (o.r ?? Math.abs(o.s) * o.hw + Math.abs(o.c) * o.hd) + BORDE; o.k = [];
      for (let i = Math.floor((o.x - ex) / CEL); i <= Math.floor((o.x + ex) / CEL); i++) for (let j = Math.floor((o.z - ez) / CEL); j <= Math.floor((o.z + ez) / CEL); j++) { const k = clave(i, j); let g = this.rejilla.get(k); if (!g) this.rejilla.set(k, g = []); g.push(o); o.k.push(k); }
    }
  }
  quitar(l) { const claves = new Set(), fuera = new Set(l); for (const o of l) for (const k of o.k) claves.add(k); for (const k of claves) { const g = this.rejilla.get(k)?.filter(o => !fuera.has(o)); if (g?.length) this.rejilla.set(k, g); else this.rejilla.delete(k); } }
  celda(x, z) { return this.rejilla.get(clave(Math.floor(x / CEL), Math.floor(z / CEL))); }

  /** Apoyo más alto en (x, z) que no supere y + paso. Devuelve -Infinity si no hay. En this.toca queda la pieza. */
  apoyo(x, z, y, paso = ESCALON) {
    const g = this.celda(x, z); let m = -Infinity; this.toca = null; if (!g) return m;
    for (const o of g) { if (o.y0 > y + paso || o.pisa === false) continue; const h = cubierta(o, x, z); if (h > m && h <= y + paso) { m = h; this.toca = o; } }
    return m;
  }
  /** Empuja un círculo fuera de lo que tenga delante. y = pies, alto = cuerpo. Devuelve la altura de lo tocado, o -Infinity. */
  chocar(p, r, y, { muros = false, paso = ESCALON, alto = 1.7, postes = false } = {}) {
    const g = this.celda(p.x, p.z); let tope = -Infinity; this.sube = -Infinity; if (!g) return tope;
    for (let v = 0; v < 2; v++) {      // dos vueltas: en una esquina entre dos casas la segunda corrige a la primera
      let hubo = false;
      for (const o of g) {
        if (o.y0 >= y + alto || o.max <= y + paso || postes && o.pisa !== false) continue; const dx = p.x - o.x, dz = p.z - o.z;
        if (o.r !== undefined) { if (muros && o.r < 1.2) continue; const R = o.r + r, l2 = dx * dx + dz * dz; if (l2 >= R * R) continue; const l = Math.sqrt(l2); if (l > 1e-5) { p.x = o.x + dx / l * R; p.z = o.z + dz / l * R; } else p.x += R; hubo = true; tope = Math.max(tope, o.y1); if (o.pisa) this.sube = Math.max(this.sube, o.y1); continue; }
        let lx = dx * o.c - dz * o.s, lz = dx * o.s + dz * o.c; if (Math.abs(lx) >= o.hw + r || Math.abs(lz) >= o.hd + r) continue;
        const dentro = Math.abs(lx) < o.hw && Math.abs(lz) < o.hd; let h, ax = lx, az = lz;
        // de pie en una azotea: solo cierra el paso el borde del parapeto
        if (o.t === 1 && y + paso >= o.y1 && dentro) { const qx = o.hw - RIM - r, qz = o.hd - RIM - r; if (Math.abs(lx) <= qx && Math.abs(lz) <= qz || qx < .2 || qz < .2 || Math.abs(lx) > o.hw - RIM * .5 || Math.abs(lz) > o.hd - RIM * .5) continue; lx = Math.max(-qx, Math.min(qx, lx)); lz = Math.max(-qz, Math.min(qz, lz)); h = o.y1 + o.a; }
        else {
          const cx = Math.max(-o.hw, Math.min(o.hw, lx)), cz = Math.max(-o.hd, Math.min(o.hd, lz)); h = cubiertaLocal(o, cx, cz); if (h <= y + paso) continue;
          // tejados y rampas: el muro es la parte que queda más alta que los pies
          const ex = lx - cx, ez = lz - cz, l = Math.hypot(ex, ez); if (l >= r) continue;
          if (l > 1e-5) { lx = cx + ex / l * r; lz = cz + ez / l * r; }
          else if (o.t >= 2 && y > o.y1 - .8) continue;      // ya está sobre la cubierta: lo sube el apoyo
          else { const m0 = lx + o.hw, m1 = o.hw - lx, m2 = lz + o.hd, m3 = o.hd - lz, m = Math.min(m0, m1, m2, m3); if (m === m0) lx = -o.hw - r; else if (m === m1) lx = o.hw + r; else if (m === m2) lz = -o.hd - r; else lz = o.hd + r; }
        }
        if (lx === ax && lz === az) continue; p.x = o.x + lx * o.c + lz * o.s; p.z = o.z - lx * o.s + lz * o.c; hubo = true; tope = Math.max(tope, h); this.sube = Math.max(this.sube, h);
      }
      if (!hubo) break;
    }
    return tope;
  }
  /** ¿Hay algo macizo en el punto? (sombra del sol sobre el héroe) */
  ocupado(x, y, z) { const g = this.celda(x, z); if (!g) return false; for (const o of g) if (y > o.y0 && y < o.max && y < cubierta(o, x, z)) return true; return false; }
}
function cubierta(o, x, z) {
  const dx = x - o.x, dz = z - o.z; if (o.r !== undefined) return dx * dx + dz * dz <= o.r * o.r ? o.y1 : -Infinity;
  const lx = dx * o.c - dz * o.s, lz = dx * o.s + dz * o.c; return Math.abs(lx) > o.hw || Math.abs(lz) > o.hd ? -Infinity : cubiertaLocal(o, lx, lz);
}
function cubiertaLocal(o, lx, lz) {
  if (!o.t) return o.y1; const e = Math.min(o.hw - Math.abs(lx), o.hd - Math.abs(lz));
  if (o.t === 1) return e < RIM ? o.y1 + o.a : o.y1; if (o.t === 2) return o.y1 + Math.min(1, Math.max(0, e) / o.a) * o.b;
  return o.y1 + o.a * (o.t === 4 || o.b === 1 ? (lx + o.hw) / (2 * o.hw) : (o.hd - lz) / (2 * o.hd));
}
const subida = (t, a, b) => t === 1 || t === 3 || t === 4 ? Math.max(0, a) : t === 2 ? b : 0;
/** Pasa las cajas y círculos de un módulo (metros del modelo) a su sitio en el mundo. */
export function colocar(meta, x, y, z, rot, esc, sale = [], dueno = null) {
  const c = Math.cos(rot), s = Math.sin(rot);
  for (const [cx, cz, hw, hd, y0, y1, g, t, a, b] of meta.b) { const r = rot + g, e = t === 3 && b === 0 && a < 0; sale.push({ t, x: x + (cx * c + cz * s) * esc, z: z + (-cx * s + cz * c) * esc, hw: hw * esc, hd: hd * esc, c: Math.cos(r), s: Math.sin(r), y0: y + y0 * esc, y1: y + y1 * esc, a: a * esc, b: t === 3 ? b : b * esc, max: y + (y1 + (e ? 0 : subida(t, a, b))) * esc, dueno }); }
  for (const [cx, cz, r, y0, y1, pisa] of meta.c) sale.push({ x: x + (cx * c + cz * s) * esc, z: z + (-cx * s + cz * c) * esc, r: r * esc, y0: y + y0 * esc, y1: y + y1 * esc, max: y + y1 * esc, pisa: !!pisa, dueno });
  return sale;
}
export const losa = (x0, z0, x1, z1, y0, y1) => ({ t: 0, x: (x0 + x1) / 2, z: (z0 + z1) / 2, hw: (x1 - x0) / 2, hd: (z1 - z0) / 2, c: 1, s: 0, y0, y1, max: y1 });
