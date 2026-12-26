// Física de escombros: cuerpos rígidos con caja, giro, rebote, rozamiento y reposo. Solo existe lo que se acaba de
// romper; lo que se queda quieto se duerme y deja de costar. Los choques son esquinas contra cajas (suelo, muros y
// otros escombros) resueltos con impulsos. No depende de three.js: se puede probar aparte.
export const G = 20, MATERIAL = {      // densidad relativa, rebote y rozamiento
  piedra: { d: 2.2, e: .18, f: .65 }, madera: { d: .6, e: .30, f: .50 }, metal: { d: 3.2, e: .34, f: .38 }, hoja: { d: .12, e: .05, f: .80 }, pavimento: { d: 2.2, e: .15, f: .70 },
};
const CEL = 4, SUB = 1 / 60, MAXC = 10, clave = (i, j) => (i + 4096) * 8192 + j + 4096;
let serie = 0;
export class Cuerpo {
  /** c = centro (mundo), rot = giro del modelo, lo/hi = caja respecto al centro en ejes del modelo. */
  constructor(x, y, z, rot, lo, hi, vol, mat) {
    this.id = serie++; this.x = x; this.y = y; this.z = z; this.vx = this.vy = this.vz = this.wx = this.wy = this.wz = 0; this.q = [0, 0, 0, 1]; this.cr = Math.cos(rot); this.sr = Math.sin(rot); this.lo = lo; this.hi = hi; this.mat = MATERIAL[mat]; this.m = Math.min(4e4, Math.max(.004, vol) * this.mat.d * 1000); this.im = 1 / this.m;
    const a = Math.max(.08, hi[0] - lo[0]), b = Math.max(.08, hi[1] - lo[1]), c = Math.max(.08, hi[2] - lo[2]), k = 12 / this.m; this.ii = [k / (b * b + c * c), k / (a * a + c * c), k / (a * a + b * b)]; this.r = Math.hypot(Math.max(-lo[0], hi[0]), Math.max(-lo[1], hi[1]), Math.max(-lo[2], hi[2])); this.rm = Math.min(a, b, c) / 2;
    this.e8 = new Float32Array(24); this.p8 = new Float32Array(24); for (let i = 0; i < 8; i++) { const u = i & 1 ? hi[0] : lo[0], v = i & 2 ? hi[1] : lo[1], w = i & 4 ? hi[2] : lo[2]; this.e8[i * 3] = u * this.cr + w * this.sr; this.e8[i * 3 + 1] = v; this.e8[i * 3 + 2] = -u * this.sr + w * this.cr; }
    this.duerme = false; this.quieto = 0; this.espera = 0; this.edad = 0; this.cerca = null; this.tc = 0; this.golpe = 0; this.toco = false; this.esquinas();
  }
  esquinas() { const [a, b, c, w] = this.q, e = this.e8, p = this.p8; for (let i = 0; i < 24; i += 3) { const x = e[i], y = e[i + 1], z = e[i + 2], tx = 2 * (b * z - c * y), ty = 2 * (c * x - a * z), tz = 2 * (a * y - b * x); p[i] = x + w * tx + b * tz - c * ty; p[i + 1] = y + w * ty + c * tx - a * tz; p[i + 2] = z + w * tz + a * ty - b * tx; } }
  /** Vector del mundo a los ejes del modelo de este cuerpo. */
  local(x, y, z, s) { const a = -this.q[0], b = -this.q[1], c = -this.q[2], w = this.q[3], tx = 2 * (b * z - c * y), ty = 2 * (c * x - a * z), tz = 2 * (a * y - b * x), X = x + w * tx + b * tz - c * ty, Y = y + w * ty + c * tx - a * tz, Z = z + w * tz + a * ty - b * tx; s[0] = X * this.cr - Z * this.sr; s[1] = Y; s[2] = X * this.sr + Z * this.cr; return s; }
  mundo(x, y, z, s) { const X = x * this.cr + z * this.sr, Z = -x * this.sr + z * this.cr, [a, b, c, w] = this.q, tx = 2 * (b * Z - c * y), ty = 2 * (c * X - a * Z), tz = 2 * (a * y - b * X); s[0] = X + w * tx + b * tz - c * ty; s[1] = y + w * ty + c * tx - a * tz; s[2] = Z + w * tz + a * ty - b * tx; return s; }
  inercia(x, y, z, s) { this.local(x, y, z, s); return this.mundo(s[0] * this.ii[0], s[1] * this.ii[1], s[2] * this.ii[2], s); }
  /** Impulso j·n aplicado en r (respecto al centro). */
  impulso(rx, ry, rz, jx, jy, jz) { this.vx += jx * this.im; this.vy += jy * this.im; this.vz += jz * this.im; const t = this.inercia(ry * jz - rz * jy, rz * jx - rx * jz, rx * jy - ry * jx, T1); this.wx += t[0]; this.wy += t[1]; this.wz += t[2]; }
  despertar() { this.duerme = false; this.quieto = 0; }
}
const T1 = [0, 0, 0], T2 = [0, 0, 0], L = [0, 0, 0], N = [0, 0, 0];
const limitar = (v, m) => v > m ? m : v < -m ? -m : v;

export class Fisica {
  /** mundo: { suelo(x, z) -> altura del terreno, estaticos(x, z, r, cuerpo) -> cajas y círculos cercanos } */
  constructor(mundo) { this.mundo = mundo; this.l = []; this.max = 70; this.con = []; this.n = 0; this.rejilla = new Map(); this.choques = []; this.ac = 0; this.activos = 0; }
  anadir(c) { this.l.push(c); return c; }
  quitar(c) { const i = this.l.indexOf(c); if (i >= 0) this.l.splice(i, 1); }
  #contacto(a, b, px, py, pz, nx, ny, nz, hondo, o) {      // n apunta hacia fuera de b (o del mundo), empuja a "a"
    let c = this.con[this.n]; if (!c) this.con[this.n] = c = { r: [0, 0, 0], s: [0, 0, 0] }; const ra = c.r, rb = c.s; ra[0] = px - a.x; ra[1] = py - a.y; ra[2] = pz - a.z; let vx = a.vx + a.wy * ra[2] - a.wz * ra[1], vy = a.vy + a.wz * ra[0] - a.wx * ra[2], vz = a.vz + a.wx * ra[1] - a.wy * ra[0];
    if (b) { rb[0] = px - b.x; rb[1] = py - b.y; rb[2] = pz - b.z; vx -= b.vx + b.wy * rb[2] - b.wz * rb[1]; vy -= b.vy + b.wz * rb[0] - b.wx * rb[2]; vz -= b.vz + b.wx * rb[1] - b.wy * rb[0]; }
    const vn = vx * nx + vy * ny + vz * nz; if (b?.duerme) { if (vn < -1.6 && a.m > b.m * .15) b.despertar(); }
    this.n++; c.a = a; c.b = b && !b.duerme ? b : null; c.nx = nx; c.ny = ny; c.nz = nz; c.h = hondo; c.j = 0; c.vn = vn; c.obj = vn < -1.2 ? -vn * Math.min(a.mat.e, b ? b.mat.e : 1) : Math.min(1.6, Math.max(0, hondo - .015) * 7); c.f = a.mat.f; a.toco = true;
    const k = (q, r) => { const t = q.inercia(r[1] * nz - r[2] * ny, r[2] * nx - r[0] * nz, r[0] * ny - r[1] * nx, T1); return q.im + nx * (t[1] * r[2] - t[2] * r[1]) + ny * (t[2] * r[0] - t[0] * r[2]) + nz * (t[0] * r[1] - t[1] * r[0]); }; c.k = 1 / (k(a, ra) + (c.b ? k(b, rb) : 0));
    if (vn < -3 && -vn > a.golpe) { a.golpe = -vn; a.gp = [px, py, pz]; a.go = o ?? null; }
  }
  #resolver() {
    for (let v = 0; v < 4; v++) for (let i = 0; i < this.n; i++) {
      const c = this.con[i], { a, b, r, s, nx, ny, nz } = c; let vx = a.vx + a.wy * r[2] - a.wz * r[1], vy = a.vy + a.wz * r[0] - a.wx * r[2], vz = a.vz + a.wx * r[1] - a.wy * r[0]; if (b) { vx -= b.vx + b.wy * s[2] - b.wz * s[1]; vy -= b.vy + b.wz * s[0] - b.wx * s[2]; vz -= b.vz + b.wx * s[1] - b.wy * s[0]; }
      const vn = vx * nx + vy * ny + vz * nz; let j = (c.obj - vn) * c.k; const j0 = c.j; c.j = Math.max(0, j0 + j); j = c.j - j0; const tx = vx - vn * nx, ty = vy - vn * ny, tz = vz - vn * nz, t = Math.sqrt(tx * tx + ty * ty + tz * tz), jt = t > 1e-4 ? -Math.min(c.f * c.j * .5, t * c.k * .7) / t : 0, X = nx * j + tx * jt, Y = ny * j + ty * jt, Z = nz * j + tz * jt;
      a.impulso(r[0], r[1], r[2], X, Y, Z); if (b) b.impulso(s[0], s[1], s[2], -X, -Y, -Z);
    }
  }
  #estatico(a) {
    const p = a.p8; if (--a.tc <= 0 || !a.cerca) { a.tc = 8; a.cerca = this.mundo.estaticos(a.x, a.z, a.r + 1.2, a); } let n = 0;
    for (let i = 0; i < 24 && n < MAXC; i += 3) {
      const x = a.x + p[i], y = a.y + p[i + 1], z = a.z + p[i + 2], h = this.mundo.suelo(x, z) - y; if (h > 0) { this.#contacto(a, null, x, y, z, 0, 1, 0, h, null); n++; }
      for (const o of a.cerca) {
        if (o.nada || y <= o.y0 || y >= o.max) continue; const dx = x - o.x, dz = z - o.z;
        if (o.r !== undefined) { const l2 = dx * dx + dz * dz; if (l2 >= o.r * o.r) continue; const l = Math.sqrt(l2) || 1e-3, up = o.y1 - y, m = o.r - l; if (up < m) this.#contacto(a, null, x, y, z, 0, 1, 0, up, o); else this.#contacto(a, null, x, y, z, dx / l, 0, dz / l, m, o); n++; continue; }
        const lx = dx * o.c - dz * o.s, lz = dx * o.s + dz * o.c, ax = o.hw - Math.abs(lx), az = o.hd - Math.abs(lz); if (ax <= 0 || az <= 0) continue; let top = o.y1; if (o.t === 2) top += Math.min(1, Math.min(ax, az) / o.a) * o.b; else if (o.t >= 3) top += o.a * (o.t === 4 || o.b === 1 ? (lx + o.hw) / (2 * o.hw) : (o.hd - lz) / (2 * o.hd)); else if (o.t === 1 && Math.min(ax, az) < .3) top += o.a;
        const up = top - y; if (up <= 0) continue; const ab = y - o.y0; if (up <= ax && up <= az || up < .5 && a.vy < 0) this.#contacto(a, null, x, y, z, 0, 1, 0, up, o); else if (ab < ax && ab < az && a.vy > 0) this.#contacto(a, null, x, y, z, 0, -1, 0, ab, o); else if (ax < az) { const s = Math.sign(lx) || 1; this.#contacto(a, null, x, y, z, s * o.c, 0, -s * o.s, Math.min(.5, ax), o); } else { const s = Math.sign(lz) || 1; this.#contacto(a, null, x, y, z, s * o.s, 0, s * o.c, Math.min(.5, az), o); } n++;
      }
    }
    // un bolardo o un poste pueden quedar entre dos esquinas: se prueban por el centro
    for (const o of a.cerca) { if (o.nada || (o.r ?? Math.min(o.hw, o.hd)) > a.r * .8 || o.y0 > a.y + a.r || o.max < a.y - a.r) continue; const y = Math.max(o.y0, Math.min(o.max, a.y)); a.local(o.x - a.x, y - a.y, o.z - a.z, L); const { lo, hi } = a; if (L[0] < lo[0] || L[0] > hi[0] || L[1] < lo[1] || L[1] > hi[1] || L[2] < lo[2] || L[2] > hi[2]) continue; const dx = a.x - o.x, dz = a.z - o.z, l = Math.hypot(dx, dz) || 1; this.#contacto(a, null, o.x, y, o.z, dx / l, 0, dz / l, .1, o); }
  }
  /** Esquinas de a dentro de la caja de b. */
  #par(a, b) {
    const p = a.p8, { lo, hi } = b; let n = 0; for (let i = 0; i < 24 && n < 4; i += 3) {
      const x = a.x + p[i], y = a.y + p[i + 1], z = a.z + p[i + 2]; b.local(x - b.x, y - b.y, z - b.z, L); let m = 1e9, e = 0, s = 1, fuera = false; for (let q = 0; q < 3; q++) { const u = L[q] - lo[q], v = hi[q] - L[q]; if (u <= 0 || v <= 0) { fuera = true; break; } if (u < m) { m = u; e = q; s = -1; } if (v < m) { m = v; e = q; s = 1; } } if (fuera) continue;
      T2[0] = T2[1] = T2[2] = 0; T2[e] = s; b.mundo(T2[0], T2[1], T2[2], N); this.#contacto(a, b, x, y, z, N[0], N[1], N[2], Math.min(m, .4), null); n++;
    }
  }
  paso(dt) {
    this.choques.length = 0; if (!this.l.length) { this.activos = 0; return; } this.ac = Math.min(this.ac + dt, SUB * 3.5); let n = 0; while (this.ac >= SUB * .999 && n < 3) { this.ac -= SUB; this.#sub(SUB); n++; }
  }
  #sub(dt) {
    const R = this.rejilla, l = this.l; R.clear(); this.n = 0; let act = 0;
    for (const b of l) { if (b.espera > 0) { b.espera -= dt; continue; } if (!b.duerme) { act++; b.edad += dt; b.golpe = 0; b.toco = false; b.vy -= G * dt; b.esquinas(); } const k = clave(Math.floor(b.x / CEL), Math.floor(b.z / CEL)); const g = R.get(k); if (g) g.push(b); else R.set(k, [b]); }
    this.activos = act; if (!act) return;
    for (const a of l) {
      if (a.duerme || a.espera > 0) continue; this.#estatico(a); const i = Math.floor(a.x / CEL), j = Math.floor(a.z / CEL), e = a.r > 2.5 ? 2 : 1;
      for (let u = -e; u <= e; u++) for (let v = -e; v <= e; v++) { const g = R.get(clave(i + u, j + v)); if (g) for (const b of g) { if (b === a || !b.duerme && b.id < a.id || a.edad < .12 && b.edad < .12) continue; const d = a.r + b.r; if ((a.x - b.x) ** 2 + (a.y - b.y) ** 2 + (a.z - b.z) ** 2 > d * d) continue; this.#par(a, b); if (!b.duerme) this.#par(b, a); } }
    }
    this.#resolver();
    for (let i = 0; i < this.n; i++) { const c = this.con[i]; if (c.h > .02) { const k = Math.min(.12, (c.h - .02) * .22), a = c.a, w = c.b ? a.im / (a.im + c.b.im) : 1; a.x += c.nx * k * w; a.y += c.ny * k * w; a.z += c.nz * k * w; if (c.b) { const u = 1 - w; c.b.x -= c.nx * k * u; c.b.y -= c.ny * k * u; c.b.z -= c.nz * k * u; } } }
    for (const b of l) {
      if (b.duerme || b.espera > 0) continue; const wm = b.toco ? 14 : 18; b.vx = limitar(b.vx, 32); b.vy = limitar(b.vy, 36); b.vz = limitar(b.vz, 32); b.wx = limitar(b.wx, wm); b.wy = limitar(b.wy, wm); b.wz = limitar(b.wz, wm);
      if (b.toco) { const k = Math.exp(-1.6 * dt), w = Math.exp(-3.2 * dt); b.vx *= k; b.vz *= k; b.wx *= w; b.wy *= w; b.wz *= w; } b.x += b.vx * dt; b.y += b.vy * dt; b.z += b.vz * dt; const q = b.q, h = dt / 2, [x, y, z, w] = q; q[0] += h * (b.wx * w + b.wy * z - b.wz * y); q[1] += h * (b.wy * w + b.wz * x - b.wx * z); q[2] += h * (b.wz * w + b.wx * y - b.wy * x); q[3] += h * (-b.wx * x - b.wy * y - b.wz * z); const s = 1 / Math.hypot(...q); q[0] *= s; q[1] *= s; q[2] *= s; q[3] *= s;
      if (b.golpe > 0) this.choques.push([b, b.golpe, b.gp, b.go]);
      const e = b.vx ** 2 + b.vy ** 2 + b.vz ** 2 + (b.wx ** 2 + b.wy ** 2 + b.wz ** 2) * b.r * b.r * .5; if (b.toco && e < .22) b.quieto += dt; else b.quieto = Math.max(0, b.quieto - dt * 2); if (b.quieto > .35 || b.edad > 9 && b.toco || b.edad > 20) this.dormir(b);
    }
    if (act > this.max) { let v = null; for (const b of l) if (!b.duerme && b.toco && b.espera <= 0 && (!v || b.edad > v.edad)) v = b; if (v && v.edad > 1.2) this.dormir(v); }      // demasiados a la vez: descansa el que más lleva
  }
  dormir(b) { b.duerme = true; b.vx = b.vy = b.vz = b.wx = b.wy = b.wz = 0; b.cerca = null; b.esquinas(); b.recien = true; }
  /** Despierta lo que descansaba cerca de un punto (se le ha quitado el apoyo). */
  sacudir(x, y, z, r) { for (const b of this.l) if (b.duerme && (b.x - x) ** 2 + (b.z - z) ** 2 < (r + b.r) ** 2 && b.y > y - r - 1) b.despertar(); }
}
