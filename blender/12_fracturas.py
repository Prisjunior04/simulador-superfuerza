"""Paso 12: versión rompible de cada módulo del mundo, de los edificios de la plaza y de su mobiliario.

    python 12_fracturas.py                      todo (unos minutos)
    python 12_fracturas.py viejo_a roca_b       solo esos tipos
    blender -b -P 12_fracturas.py -- viejo_a    con Blender de escritorio

Lee modulos_*.blend y plaza.blend (la malla de cerca, la misma que se ve intacta) y corta cada modelo en trozos
irregulares con celdas de Voronoi: pequeños a la altura del puño, grandes arriba. La piel conserva posición, normales,
UV y color, así que con todos los trozos en su sitio la pieza es idéntica a la original. Lo que se añade es el interior:
  edificio  muros con grosor (la fachada extruida hacia dentro, con los huecos de las ventanas) y forjados por planta
  macizo    piedra y madera: cada corte se tapa con una superficie rugosa, igual en los dos trozos que se separan
  chapa     metal: láminas abiertas, sin relleno
  planta    el tronco se astilla y la copa se reparte en matas
Salida: assets/mundo/fracturas/<tipo>.glb (hay que pasarlo por herramientas/comprimir.mjs). El atributo _PIEZA dice de qué
trozo es cada vértice y la ficha de trozos (caja, choque, volumen, apoyo) viaja en los extras del nodo.
"""
import bpy, os, sys, json, math, glob
import numpy as np
from mathutils.geometry import tessellate_polygon
AQUI = os.path.dirname(os.path.abspath(__file__)); SAL = f"{AQUI}/../assets/mundo/fracturas"; os.makedirs(SAL, exist_ok=True)
_a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]; PEDIDO = [a for a in _a if not a.startswith("-")]
MUNDO = json.load(open(f"{AQUI}/../assets/mundo/mundo.json")); PLAZA = json.load(open(f"{AQUI}/../assets/plaza.json")); TIPOS = MUNDO["tipos"]
for _t in TIPOS.values(): _t["b"] = [b for b in _t["b"] if len(b) < 11]; _t["c"] = [c for c in _t["c"] if len(c) < 7]      # sin las cajas de azotea que añade azoteas.mjs
HORM, LADRI, MADERA, REVOQUE = (.66, .62, .58), (.72, .40, .31), (.83, .63, .40), (.80, .76, .71)

# clase, material físico, tamaño del trozo (m) a la altura del puño, tamaño arriba
FICHA = {}
def ficha(nombres, clase, mat, s0, s1=None, **k):
    for n in nombres.split(): FICHA[n] = dict(clase=clase, mat=mat, s0=s0, s1=s1 or s0, **k)
ficha("viejo_a viejo_b viejo_c viejo_e viejo_f viejo_g costa_a costa_b costa_c costa_d alto_b", "edificio", "piedra", 1.45, 3.3)
ficha("viejo_d viejo_h alto_a", "edificio", "piedra", 1.45, 3.3, dentro="ladrillo")
ficha("casa_a casa_b casa_c casa_d casa_e", "edificio", "piedra", 1.45, 2.6)
ficha("torre_deco torre_sesgo torre_cilindro torre_terrazas torre_gemelas torre_hotel torre_oficina torre_giro torre_mirador estacion", "edificio", "piedra", 2.1, 9)
ficha("fabrica fabrica_b taller_ind almacen", "edificio", "piedra", 1.9, 5, plantas=0)
ficha("refrigeracion faro observatorio", "edificio", "piedra", 2.0, 5, plantas=0)
ficha("tanque silos", "edificio", "metal", 2.2, 4, plantas=0, grosor=.10)
ficha("plataforma_a plataforma_b plataforma_c plataforma_d plataforma_e", "edificio", "piedra", 1.7, 4)
ficha("muro_prueba columna portico grada", "edificio", "piedra", 1.2, 2.4, plantas=0)
ficha("diana", "macizo", "madera", 1.0)
ficha("kiosco cabana", "edificio", "madera", 1.1, 1.8, plantas=0, grosor=.16, dentro="madera")
ficha("coche furgon", "chapa", "metal", 1.35, libre=1); ficha("autobus barca", "chapa", "metal", 2.1, libre=1); ficha("contenedor", "chapa", "metal", 1.7, libre=1)
ficha("semaforo farola", "chapa", "metal", 1.35, eje=1); ficha("parada baranda valla reja juegos", "chapa", "metal", 1.1); ficha("cartelera tuberias", "chapa", "metal", 2.2)
ficha("hidrante buzon papelera noray bolardo", "chapa", "metal", .6, libre=1)
ficha("grua_puerto grua_torre carguero noria", "chapa", "metal", 3.2, 7); ficha("velero", "chapa", "metal", 2.4); ficha("molino", "edificio", "piedra", 2.2, 8, plantas=0)
ficha("banco palets", "macizo", "madera", .62, libre=1); ficha("cerca", "macizo", "madera", .8); ficha("tronco", "macizo", "madera", 1.0, libre=1)
ficha("pergola quiosco socorrista vigia sombrilla", "macizo", "madera", 1.3, 1.9); ficha("muelle", "macizo", "madera", 1.7, fijo=1)
ficha("roca_a", "macizo", "piedra", .8); ficha("roca_b", "macizo", "piedra", 1.25); ficha("roca_c", "macizo", "piedra", 1.6, 2.8); ficha("penasco roca_roja", "macizo", "piedra", 2.1, 5); ficha("arco_roca", "macizo", "piedra", 2.3, 5)
ficha("fuente estatua", "macizo", "piedra", 1.2, 2.0); ficha("jardinera", "macizo", "piedra", 1.0)
ficha("arbol jacaranda roble abedul otono cerezo pino pino_alto abeto_nieve palmera cipres", "planta", "madera", 1.1)
ficha("arbusto flores helecho seto maceta", "planta", "hoja", .9); ficha("alcorque", "chapa", "metal", .8)
ficha("puente_colgante puente_acero", "chapa", "metal", 3.0, 8, fijo=1); ficha("puente_arcos", "macizo", "piedra", 2.6, 6, fijo=1)

# ------------------------------------------------------------------ leer mallas: triángulos con todos sus datos por esquina
# columnas: 0-2 posición (ejes del juego), 3-5 normal, 6-7 uv, 8-11 color, 12-13 uv de luz
def leer(ob):
    m = ob.data; m.calc_loop_triangles(); n = len(m.loop_triangles); mw = np.array(ob.matrix_world)
    li = np.empty(n * 3, np.int32); m.loop_triangles.foreach_get("loops", li); mi = np.empty(n, np.int32); m.loop_triangles.foreach_get("material_index", mi)
    vi = np.empty(len(m.loops), np.int32); m.loops.foreach_get("vertex_index", vi); co = np.empty(len(m.vertices) * 3); m.vertices.foreach_get("co", co); co = co.reshape(-1, 3) @ mw[:3, :3].T + mw[:3, 3]
    nn = np.empty(len(m.loops) * 3); m.corner_normals.foreach_get("vector", nn); nn = nn.reshape(-1, 3) @ np.linalg.inv(mw[:3, :3]); nn /= np.linalg.norm(nn, axis=1, keepdims=True) + 1e-9
    uvs = [np.zeros((len(m.loops), 2)) for _ in range(2)]
    for q, u in enumerate(m.uv_layers[:2]): a = np.empty(len(m.loops) * 2); u.uv.foreach_get("vector", a); uvs[q] = a.reshape(-1, 2)
    ca = m.color_attributes[0]; c = np.empty(len(ca.data) * 4); ca.data.foreach_get("color", c); c = c.reshape(-1, 4); c = c[vi] if ca.domain == "POINT" else c
    T = np.concatenate([co[vi], nn, uvs[0], c, uvs[1]], 1)[li]; T = T.reshape(n, 3, 14); g = lambda k: (T[..., k + 2].copy(), -T[..., k + 1].copy())
    for k in (0, 3): T[..., k + 1], T[..., k + 2] = g(k)
    return T, np.array([m.materials[i].name.split(".")[0] if m.materials else "mundo" for i in mi])

# ------------------------------------------------------------------ corte por celdas
def recorta(P, a, b):
    """Parte del polígono P (n×14) más cerca de la semilla a que de b."""
    d = P[:, :3] @ (a - b) * 2 - (a @ a - b @ b); dentro = d >= -1e-7
    if dentro.all(): return P
    if not dentro.any(): return None
    s, n = [], len(P)
    for i in range(n):
        j = (i + 1) % n
        if dentro[i]: s.append(P[i])
        if dentro[i] != dentro[j]: s.append(P[i] + (P[j] - P[i]) * (d[i] / (d[i] - d[j])))
    return np.array(s) if len(s) > 2 else None
def repartir(T, S, entero=None):
    """Reparte triángulos entre las celdas de las semillas S. Devuelve [(celda, polígono, índice de triángulo)]."""
    D = np.linalg.norm(T[:, :, None, :3] - S[None, None], axis=-1); q = D.argmin(-1); R = []; igual = (q[:, 0] == q[:, 1]) & (q[:, 1] == q[:, 2]); DS = np.linalg.norm(S[:, None] - S[None], axis=-1); orden = DS.argsort(1)
    for t in range(len(T)):
        if igual[t]: R.append((q[t, 0], T[t], t)); continue
        if entero is not None and entero[t]: R.append((((S - T[t, :, :3].mean(0)) ** 2).sum(1).argmin(), T[t], t)); continue
        c = T[t, :, :3].mean(0); r = np.linalg.norm(T[t, :, :3] - c, axis=1).max(); dc = np.linalg.norm(S - c, axis=1); K = np.nonzero(dc <= dc.min() + 2 * r + 1e-6)[0]
        for i in K:
            P = T[t]; lejos = np.linalg.norm(P[:, :3] - S[i], axis=1).max()
            for j in orden[i][1:]:      # de la semilla más próxima a la más lejana; pasado el doble del radio ya no puede cortar
                if DS[i, j] > 2 * lejos + 1e-6: break
                Q = recorta(P, S[i], S[j])
                if Q is None: P = None; break
                if Q is not P: P = Q; lejos = np.linalg.norm(P[:, :3] - S[i], axis=1).max()
            if P is not None and area(P) > 1e-6: R.append((i, P, t))
    return R
def area(P): return np.linalg.norm(sum(np.cross(P[i, :3] - P[0, :3], P[i + 1, :3] - P[0, :3]) for i in range(1, len(P) - 1))) / 2
def az3(p): f = np.sin(np.array([p @ (127.1, 311.7, 74.7), p @ (269.5, 183.3, 246.1), p @ (113.5, 271.9, 124.6)])) * 43758.5453; return f - np.floor(f) - .5

# ------------------------------------------------------------------ dónde van los cortes
def paso(y, f, alto): return f["s0"] if y < 5 else min(f["s1"], f["s0"] + (y - 5) * .22 * f.get("k", 1))
def semillas_edificio(m, f, r):
    """Puntos sobre los muros y las cubiertas de las cajas de choque: densos abajo, espaciados arriba."""
    S = []; cajas = m["b"]; circ = [c for c in m["c"] if c[2] > .5]; tope = max([b[5] for b in cajas] + [c[4] for c in circ])
    def fila(largo, en, y0, y1):
        y = max(y0, 0) + .3
        while y < y1:
            s = paso(y, f, tope); n = max(1, round(largo / s)); de = r.random()
            for i in range(n): S.append((*en((i + de * .5 + r.uniform(0, .5)) / n * largo, y + r.uniform(-.38, .38) * s),))
            y += s * .86
    for cx, cz, hw, hd, y0, y1, g, t, a, b in cajas:
        c, s = math.cos(g), math.sin(g); W = lambda lx, lz, y: (cx + lx * c + lz * s, y, cz - lx * s + lz * c); per = 4 * (hw + hd)
        def en(u, y):
            u %= per
            for l, q in ((2 * hw, lambda k: (k - hw, hd)), (2 * hd, lambda k: (hw, hd - k)), (2 * hw, lambda k: (hw - k, -hd)), (2 * hd, lambda k: (-hw, k - hd))):
                if u <= l: return W(*q(u), y)
                u -= l
        fila(per, en, y0, y1); s = max(2.0, min(f["s1"], 3.4 if hw < 12 and y1 < 40 and f.get("k", 1) < 20 else 8)); q = y1 + (b * .5 if t == 2 else 0)
        for i in range(max(1, round(2 * hw / s))):
            for j in range(max(1, round(2 * hd / s))): S.append(W(-hw + (i + r.uniform(.15, .85)) * 2 * hw / max(1, round(2 * hw / s)), -hd + (j + r.uniform(.15, .85)) * 2 * hd / max(1, round(2 * hd / s)), q))
    for cx, cz, R, y0, y1, _ in circ:
        fila(2 * math.pi * R, lambda u, y: (cx + math.cos(u / R) * R, y, cz + math.sin(u / R) * R), y0, y1)
        for i in range(max(1, round(R * R / 9))): a_, q = r.uniform(0, 6.28), R * math.sqrt(r.random()) * .9; S.append((cx + math.cos(a_) * q, y1, cz + math.sin(a_) * q))
    return np.array(S)
def semillas_volumen(T, f, r):
    """Puntos cerca de la propia superficie, separados según la altura (disco de Poisson)."""
    A = np.linalg.norm(np.cross(T[:, 1, :3] - T[:, 0, :3], T[:, 2, :3] - T[:, 0, :3]), axis=1); k = r.choice(len(T), 6000, p=A / A.sum()); u, v = r.random((2, 6000)); m = u + v > 1; u[m], v[m] = 1 - u[m], 1 - v[m]
    P = T[k, 0, :3] * (1 - u - v)[:, None] + T[k, 1, :3] * u[:, None] + T[k, 2, :3] * v[:, None]; c = (T[..., :3].min((0, 1)) + T[..., :3].max((0, 1))) / 2; esc = .25 if f["clase"] == "macizo" else 0
    P = P + (c - P) * esc * r.random((6000, 1)); S = []
    if f.get("eje"):      # postes: segmentos a lo alto
        y, h = .5, P[:, 1].max(); ys = []
        while y < h: ys.append(y); y += f["s0"] * r.uniform(.8, 1.2)
        for y in ys: q = P[np.abs(P[:, 1] - y) < .3]; S.append([*(np.median(q, 0)[[0]] if len(q) else [0]), y, *(np.median(q, 0)[[2]] if len(q) else [0])])
        S = [np.array(s) + (r.uniform(-.03, .03), 0, r.uniform(-.03, .03)) for s in S]; q = P[np.argmax(np.hypot(P[:, 0], P[:, 2]))]
        if np.hypot(q[0], q[2]) > .5: S.append(q)
        return np.array(S)
    for p in P:
        if all(np.linalg.norm(p - s) > paso(p[1], f, 0) * .78 for s in S): S.append(p)
    return np.array(S)

# ------------------------------------------------------------------ interior
def tapas(cortes, S, i, col, cod):
    """Cierra los cortes de un trozo macizo: une los bordes de cada plano en un anillo y lo rellena con relieve."""
    R = []
    for j, L in cortes.items():
        V = {}; A = {}; k = lambda p: tuple(np.round(p * 500).astype(int))
        for p, q in L: a, b = k(p), k(q); V[a] = p; V[b] = q; (A.setdefault(a, []).append(b), A.setdefault(b, []).append(a)) if a != b else None
        visto = set(); n = S[j] - S[i]; n = n / np.linalg.norm(n); lados = (min(i, j), max(i, j)); s_ = 1 if i < j else -1
        for a0 in list(A):
            if a0 in visto: continue
            anillo, a, ant = [a0], a0, None; visto.add(a0)
            while True:
                b = next((b for b in A[a] if b not in visto), None)
                if b is None: break
                visto.add(b); anillo.append(b); ant, a = a, b
            if len(anillo) < 3 or a0 not in A[a]: continue
            P = np.array([V[q] for q in anillo]); c = P.mean(0); nn = sum(np.cross(P[q] - c, P[(q + 1) % len(P)] - c) for q in range(len(P)))
            if np.linalg.norm(nn) < 1e-5: continue
            if nn @ n < 0: P = P[::-1]
            tam = np.linalg.norm(P - c, axis=1).mean(); eje = n * s_; e1 = np.cross(n, (0, 1, 0) if abs(n[1]) < .9 else (1, 0, 0)); e1 /= np.linalg.norm(e1); e2 = np.cross(n, e1)
            def vert(p, prof): q = p + eje * prof; k_ = .88 + .26 * (az3(np.round(p, 2))[0] + .5); return np.array([*q, *n, p @ e1 * .5, p @ e2 * .5, *(np.array(col) * k_).clip(0, 1), cod, 0, 0])
            med = [vert(c + (p - c) * (.55 + .2 * az3(np.round(p, 2))[1]), tam * .26 * az3(np.round(p, 2))[2]) for p in P]; bor = [vert(p, 0) for p in P]; cen = vert(c + (e1 * az3(c)[0] + e2 * az3(c)[1]) * tam * .3, tam * .30 * az3(np.round(c, 2))[2])
            for q in range(len(P)):
                w = (q + 1) % len(P); R += [np.array([bor[q], bor[w], med[w]]), np.array([bor[q], med[w], med[q]]), np.array([med[q], med[w], cen])]
    for t in R: g = np.cross(t[1, :3] - t[0, :3], t[2, :3] - t[0, :3]); l = np.linalg.norm(g); t[:, 3:6] = g / l if l > 1e-9 else (0, 1, 0)
    return [t for t in R if area(t) > 1e-6]
def cara(pts, n, col, cod, esc=.4):
    pts = np.array(pts); n = np.array(n, float); a = 1 if abs(n[1]) < .7 else 2; b = 0 if abs(n[0]) < .7 else 2; b = b if b != a else 0
    return np.array([[*p, *n, p[b] * esc, p[a] * esc, *(np.array(col) * (.90 + .2 * (az3(np.round(p, 1))[0] + .5))).clip(0, 1), cod, 0, 0] for p in pts])
def en_muro(P, m, tol=.06):
    """¿El polígono es parte de un muro o de una azotea? Devuelve hacia dónde está el interior y cuánto grosor cabe."""
    n = np.cross(P[1, :3] - P[0, :3], P[-1, :3] - P[0, :3]); l = np.linalg.norm(n)
    if l < 1e-9: return None
    n /= l; c = P[:, :3].mean(0)
    for cx, cz, hw, hd, y0, y1, g, t, a, b in m["b"]:
        co, s = math.cos(g), math.sin(g); L = lambda p: ((p[0] - cx) * co - (p[2] - cz) * s, (p[0] - cx) * s + (p[2] - cz) * co); x, z = L(c); nx, nz = n[0] * co - n[2] * s, n[0] * s + n[2] * co
        if y0 - .1 < c[1] < y1 + .1 and abs(nx) > .9 and abs(abs(x) - hw) < tol and abs(z) < hd + tol: q = -np.sign(x); return np.array([q * co, 0, -q * s]), hw
        if y0 - .1 < c[1] < y1 + .1 and abs(nz) > .9 and abs(abs(z) - hd) < tol and abs(x) < hw + tol: q = -np.sign(z); return np.array([q * s, 0, q * co]), hd
        if t != 2 and abs(n[1]) > .9 and abs(c[1] - y1) < .35 and abs(x) < hw and abs(z) < hd: return np.array([0., -1, 0]), 1
    for cx, cz, R, y0, y1, _ in m["c"]:
        d = c - (cx, c[1], cz); r_ = np.linalg.norm(d)
        if r_ > .5 and y0 - .1 < c[1] < y1 + .1 and abs(r_ - R) < max(.35, R * .22) and abs(n @ d) / r_ > .7: return -d / r_, R
        if abs(n[1]) > .9 and abs(c[1] - y1) < .35 and r_ < R: return np.array([0., -1, 0]), 1
    return None

# ------------------------------------------------------------------ un modelo
def fracturar(nombre, piel, meta, f, semilla):
    """piel = [(T, materiales)]; meta = b y c (cajas y círculos de choque). Devuelve triángulos por material y ficha de trozos."""
    r = np.random.default_rng(semilla); T = np.concatenate([p[0] for p in piel]); MT = np.concatenate([p[1] for p in piel]); hoja = MT == "hojas"; cl = f["clase"]; duro = T[~hoja]; md = MT[~hoja]
    dentro = dict(ladrillo=(LADRI, 2.5 / 16), madera=(MADERA, 4.5 / 16)).get(f.get("dentro"), (HORM, 1.5 / 16))
    if cl == "edificio":
        S = semillas_edificio(meta, f, r)
        while len(S) > 280: f = dict(f, s0=f["s0"] * 1.03, s1=f["s1"] * 1.15, k=f.get("k", 1) * 1.2); S = semillas_edificio(meta, f, r)      # en las torres los trozos de arriba crecen
    elif cl == "planta":
        c0, c1 = T[..., :3].min((0, 1)), T[..., :3].max((0, 1)); alto = c1[1]; S = []
        if len(duro) and f["mat"] == "madera":
            y = .55
            while y < alto * .42: S.append((r.uniform(-.05, .05), y, r.uniform(-.05, .05))); y += f["s0"] * r.uniform(.85, 1.2)
        H = T[hoja] if hoja.any() else T; c = H[..., :3].mean((0, 1)); e = H[..., :3].max((0, 1)) - H[..., :3].min((0, 1)); n = 6 if alto > 3 else 3
        for i in range(n): a = i * 2.4 + r.uniform(0, .5); S.append((c[0] + math.cos(a) * e[0] * .27, c[1] + (i / max(1, n - 1) - .5) * e[1] * .62, c[2] + math.sin(a) * e[2] * .27))
        S = np.array(S)
    else:
        S = semillas_volumen(T, f, r)
        while len(S) > 150: f = dict(f, s0=f["s0"] * 1.1, s1=f["s1"] * 1.15); S = semillas_volumen(T, f, r)
    n = len(S); G = np.arange(n)
    if cl == "edificio":      # une celdas vecinas de dos en dos: contornos quebrados, no polígonos regulares
        D = np.linalg.norm(S[:, None] - S[None], axis=-1); np.fill_diagonal(D, 1e9); libre = np.ones(n, bool)
        for i in r.permutation(n):
            j = D[i].argmin()
            if libre[i] and libre[j] and r.random() < .62 and D[i, j] < paso(S[i][1], f, 0) * 1.05: G[j] = G[i] = min(i, j); libre[i] = libre[j] = False
    PZ = {}; est = {}      # trozo -> [(material, polígono)], y puntos de su parte estructural
    def pon(g, mat, P, fuerte=True): PZ.setdefault(g, []).append((mat, P)); est.setdefault(g, []).append(P[:, :3]) if fuerte else None
    entero = np.array([en_muro(t, meta) is None for t in duro]) & (np.linalg.norm(duro[..., :3] - np.roll(duro[..., :3], 1, 1), axis=-1).max(1) < 1.1) if cl == "edificio" else None      # molduras, barandillas y marcos no se cortan: se van enteros con su trozo
    R = repartir(duro, S, entero) if len(duro) else []; dom = duro[..., 8:12].reshape(-1, 4) if len(duro) else np.array([[.5, .5, .5, 0]]); cortes = {}
    for i, P, t in R:
        g = G[i]; w = en_muro(P, meta) if cl == "edificio" else None; pon(g, md[t], P, w is not None or cl != "edificio"); L = P[:, :3]
        if len(P) == 3 and P is duro[t] or cl == "chapa": continue
        for a in range(len(P)) if cl in ("edificio", "macizo", "planta") else ():
            p, q = L[a], L[(a + 1) % len(P)]; m = (p + q) / 2; d = np.linalg.norm(S - m, axis=1); o = [j for j in np.nonzero(d < d[i] + 2e-4)[0] if G[j] != g and abs(np.linalg.norm(S[j] - p) - np.linalg.norm(S[i] - p)) < 4e-4 and abs(np.linalg.norm(S[j] - q) - np.linalg.norm(S[i] - q)) < 4e-4]
            if not o: continue
            if cl == "edificio":
                if w is None: continue
                e = w[0] * min(f.get("grosor", .42), w[1]); nn = np.cross(q - p, e); nn /= np.linalg.norm(nn) + 1e-9; nn *= np.sign(nn @ (m - L.mean(0))) or 1; pon(g, "mundo", cara([p, q, q + e, p + e], nn, *dentro))
            else: cortes.setdefault(i, {}).setdefault(o[0], []).append((p, q))
    if cl == "edificio":
        for i, P, t in R:      # cara interior del muro
            w = en_muro(P, meta)
            if w is None: continue
            vid = md[t] == "vidrio" or md[t] == "mundo" and int(P[0, 11] * 16) in (7, 10); e = w[0] * min(f.get("grosor", .42), w[1]) * (.3 if vid else 1); pon(G[i], "mundo", cara((P[:, :3] + e)[::-1], w[0], np.array((.42, .50, .56)) if vid else (MADERA if f.get("dentro") == "madera" else REVOQUE), dentro[1] if f.get("dentro") == "madera" else 1.5 / 16))
    else:
        m = np.median(dom[:, :3], 0); cod = np.median(dom[:, 3]); col, cod = (MADERA, 4.5 / 16) if f["mat"] == "madera" else ((m * 1.15).clip(0, 1), cod)
        for i, c in cortes.items():
            for t in tapas(c, S, i, col, cod): pon(G[i], "mundo", t, False)
    # follaje: cada tarjeta entera a la mata más cercana
    H = T[hoja]; ng = n
    if len(H):
        c = H[..., :3].mean(1); c = np.repeat((c[0::2] + c[1::2]) / 2, 2, 0) if len(H) % 2 == 0 else c; vivos = np.array(sorted({int(g) for g in PZ} | (set(range(n)) if cl == "planta" else set()))); q = np.linalg.norm(c[:, None] - S[vivos][None], axis=-1).argmin(1)
        for t in range(len(H)): pon(int(G[vivos[q[t]]]), "hojas", H[t], cl == "planta" and f["mat"] == "hoja")
    fijos = set()
    # forjados: una losa por planta, partida en trozos propios para que un muro roto no arrastre el suelo entero
    if cl == "edificio" and f.get("plantas", 1):
        hechos = []
        for b in sorted(meta["b"], key=lambda b: -b[2] * b[3]):
            cx, cz, hw, hd, y0, y1, g, t, a, bb = b
            if min(hw, hd) < 2.2 or y1 - max(y0, 0) < 2.5: continue
            ini = max([h[1] for h in hechos if abs(cx - h[0][0]) < h[0][2] and abs(cz - h[0][1]) < h[0][3]] + [max(0, y0)]); hechos.append((b, y1)); co, s = math.cos(g), math.sin(g); y = ini + (.03 if ini < .5 else 3.3); k = 0
            while y < y1 - 1.2:
                esp = 4.2 if y < 14 else 9; gx, gz = max(1, round(2 * hw / esp)), max(1, round(2 * hd / esp)); I = .40
                if y < .5: gx = gz = 1
                Q = np.array([(-hw + (i + .5 + r.uniform(-.28, .28)) * 2 * hw / gx, 0, -hd + (j + .5 + r.uniform(-.28, .28)) * 2 * hd / gz) for i in range(gx) for j in range(gz)]); base = np.zeros((4, 14)); base[:, [0, 2]] = [(-hw + I, -hd + I), (-hw + I, hd - I), (hw - I, hd - I), (hw - I, -hd + I)]
                for i in range(len(Q)):
                    P = base
                    for j in range(len(Q)):
                        if j != i and P is not None: P = recorta(P, Q[i], Q[j])
                    if P is None: continue
                    L = np.array([(cx + p[0] * co + p[2] * s, y, cz - p[0] * s + p[2] * co) for p in P[:, :3]]); e = np.array((0, .28 if y > .5 else .02, 0)); pon(ng, "mundo", cara(L, (0, 1, 0), (.74, .68, .60) if k else (.62, .60, .58), 1.5 / 16)); pon(ng, "mundo", cara((L - e)[::-1], (0, -1, 0), (.70, .67, .64), 1.5 / 16)); cen = L.mean(0)
                    for a_ in range(len(L)): p, q = L[a_], L[(a_ + 1) % len(L)]; nn = np.cross(e, q - p); nn /= np.linalg.norm(nn) + 1e-9; nn *= np.sign(nn @ ((p + q) / 2 - cen)) or 1; pon(ng, "mundo", cara([p, q, q - e, p - e], nn, *dentro)) if y > .5 else None
                    if y < .5: fijos.add(ng)
                    ng += 1
                k += 1; y += 3.3 if y < 13 else max(9.9, (y1 - y) / 7)
    # ---- los trozos diminutos (una esquina de cornisa) se suman al vecino
    caja = lambda g, d: (np.concatenate(d[g]).min(0), np.concatenate(d[g]).max(0)); todo = lambda g: np.concatenate([P[:, :3] for _, P in PZ[g]]); C = {g: todo(g).mean(0) for g in PZ}
    for g in list(PZ):
        p = todo(g); m = f["s0"] * .33
        if g in fijos or np.sort(p.max(0) - p.min(0))[1 if cl == "edificio" else 2] > m or len(PZ) < 3: continue
        o = min((h for h in PZ if h != g and h not in fijos), key=lambda h: np.linalg.norm(C[h] - C[g]), default=None)
        if o is not None: PZ[o] += PZ.pop(g); est.setdefault(o, []).extend(est.pop(g, []))
    orden = sorted(PZ, key=lambda g: C[g][1]); F = []; TRI = {}; ymin = min(todo(g)[:, 1].min() for g in PZ)
    for k, g in enumerate(orden):
        p = todo(g); a, b = p.min(0), p.max(0); ea, eb = caja(g, est) if est.get(g) else (a, b); ea, eb = np.maximum(ea, a), np.minimum(eb, b); choque = None; mejor = 0
        for q in [(cx, cz, hw if abs(math.sin(gi)) < .1 else math.hypot(hw, hd), hd if abs(math.sin(gi)) < .1 else math.hypot(hw, hd), y0, y1 + (max(0, a_) if t != 2 else b_), t) for cx, cz, hw, hd, y0, y1, gi, t, a_, b_ in meta["b"]] + [(cx, cz, R, R, y0, y1, 0) for cx, cz, R, y0, y1, _ in meta["c"]]:      # solo estorba lo que ya estorbaba intacto
            lo = np.maximum(ea, (q[0] - q[2] - .02, q[4], q[1] - q[3] - .02)); hi = np.minimum(eb, (q[0] + q[2] + .02, q[5] + .1, q[1] + q[3] + .02)); v = np.prod(np.maximum(hi - lo, 0) + .02)
            if (hi - lo > .03).all() and v > mejor: mejor = v; choque = (lo, hi)
        sup = sum(area(P) for m, P in PZ[g] if m != "hojas"); vol = min(float(np.prod(b - a)), sup * {"edificio": .2, "macizo": .22, "chapa": .03, "planta": .10}[cl] + .02)
        fl = 1 if g in fijos or f.get("fijo") and choque is not None else 0; r3 = lambda v: [round(float(q), 3) for q in v]; F.append([*r3((a + b) / 2), *r3((b - a) / 2), round(vol, 3), fl, int(a[1] < max(.35, ymin + .12)), *(r3((choque[0] + choque[1]) / 2) + r3((choque[1] - choque[0]) / 2) if choque else [])])
        for m, P in PZ[g]:
            for q in range(1, len(P) - 1): TRI.setdefault(m, []).append((k, P[[0, q, q + 1]]))
    # vecinos: trozos cuyas cajas estructurales se tocan
    A = np.array([(caja(g, est) if est.get(g) else (todo(g).min(0), todo(g).max(0))) for g in orden]); v = [[j for j in range(i + 1, len(orden)) if (A[i, 0] - .07 < A[j, 1]).all() and (A[j, 0] - .07 < A[i, 1]).all()] for i in range(len(orden))]
    return TRI, dict(m=f["mat"], c=cl, libre=int(bool(f.get("libre"))), fijo=int(bool(f.get("fijo"))), p=F, v=v)

# ------------------------------------------------------------------ exportar
def malla(nombre, L, uv):
    T = np.array([t for _, t in L]); T[..., 6:8] = (T[..., 6:8] - uv[:2]) / uv[2]; luz = np.ptp(T[..., 12:]) > 0; k = np.repeat([k for k, _ in L], 3); V = T.reshape(-1, 14); cl = np.concatenate([np.round(V[:, :3] * 2000), np.round(V[:, 3:6] * 40), np.round(V[:, 6:8] * 60000), np.round(V[:, 8:12] * 255), np.round(V[:, 12:] * 8000), k[:, None]], 1); _, u, inv = np.unique(cl, axis=0, return_index=True, return_inverse=True); inv = inv.reshape(-1, 3); inv = inv[(inv[:, 0] != inv[:, 1]) & (inv[:, 1] != inv[:, 2]) & (inv[:, 0] != inv[:, 2])]; V = V[u]; k = k[u]
    m = bpy.data.meshes.new(nombre); m.vertices.add(len(V)); m.vertices.foreach_set("co", np.stack([V[:, 0], -V[:, 2], V[:, 1]], 1).ravel()); m.loops.add(len(inv) * 3); m.loops.foreach_set("vertex_index", inv.ravel().astype(np.int32)); m.polygons.add(len(inv)); m.polygons.foreach_set("loop_start", np.arange(len(inv), dtype=np.int32) * 3); m.update(calc_edges=True)
    li = inv.ravel(); [m.uv_layers.new(name=n).uv.foreach_set("vector", V[li][:, c].ravel()) for n, c in (("UVMap", slice(6, 8)), ("Luz", slice(12, 14)))[:2 if luz else 1]]; c = m.color_attributes.new("Color", "FLOAT_COLOR", "POINT"); c.data.foreach_set("color", V[:, 8:12].ravel()); m.color_attributes.active_color = c; m.color_attributes.render_color_index = 0
    a = m.attributes.new("_PIEZA", "FLOAT", "POINT"); a.data.foreach_set("value", k.astype(np.float32)); m.normals_split_custom_set(np.stack([V[li][:, 3], -V[li][:, 5], V[li][:, 4]], 1)); return m, len(inv)
def exportar(tipo, TRI, info):
    obs, n = [], 0; q = np.concatenate([t[:, 6:8] for L in TRI.values() for _, t in L]); lo = q.min(0); uv = [*map(float, lo), float((q.max(0) - lo).max()) or 1.]; info["uv"] = [round(v, 5) for v in uv]; uv = np.array(info["uv"])      # UV en 0..1 para que se pueda cuantizar; el sombreador deshace la cuenta
    for mat, L in TRI.items(): m, q = malla(f"{tipo}_{mat}", L, uv); n += q; m.materials.append(bpy.data.materials.get(mat) or bpy.data.materials.new(mat)); o = bpy.data.objects.new(f"{tipo}_{mat}", m); bpy.context.scene.collection.objects.link(o); obs.append(o)
    e = bpy.data.objects.new("ficha", None); e["ficha"] = json.dumps(info, separators=(",", ":")); bpy.context.scene.collection.objects.link(e); obs.append(e); bpy.ops.object.select_all(action="DESELECT"); [o.select_set(True) for o in obs]; ruta = f"{SAL}/{tipo}.glb"
    bpy.ops.export_scene.gltf(filepath=ruta, use_selection=True, export_format="GLB", export_image_format="NONE", export_materials="EXPORT", export_vertex_color="ACTIVE", export_all_vertex_colors=False, export_normals=True, export_yup=True, export_animations=False, export_apply=False, export_attributes=True, export_extras=True, export_draco_mesh_compression_enable=False)
    print(f"{tipo:18s} {len(info['p']):4d} trozos {n:6d} tri {os.path.getsize(ruta) // 1024:6d} KB", flush=True); [bpy.data.objects.remove(o) for o in obs]; [bpy.data.meshes.remove(m) for m in list(bpy.data.meshes) if not m.users]
def quiere(t): return not PEDIDO or t in PEDIDO or t.split("_")[0] == "plaza" and "plaza" in PEDIDO

def pavimento():
    """Suelo roto: losas irregulares que se levantan alrededor del impacto y un fondo de tierra. Radio 1; el juego lo escala."""
    r = np.random.default_rng(77); S = np.array([(math.cos(a) * q, 0, math.sin(a) * q) for q, n in ((.0, 1), (.30, 6), (.62, 11), (.92, 16)) for a in (np.arange(n) * 2 * math.pi / n + r.uniform(0, .5, n) + q * 3) for q in [q * r.uniform(.88, 1.12)]]); TRI = {"mundo": []}; F = []
    n = 26; a = np.arange(n) * 2 * math.pi / n; R = .80 * (1 + .16 * np.array([az3(np.array((q, 1.7, 3.1)))[0] for q in a])); L = np.stack([np.cos(a) * R, np.full(n, .012), np.sin(a) * R], 1); c = np.array((0, .012, 0)); pon = lambda k, P: [TRI["mundo"].append((k, P[[0, q, q + 1]])) for q in range(1, len(P) - 1)]
    for i in range(n):
        j = (i + 1) % n; M_ = [c + (p - c) * .55 for p in (L[i], L[j])]; b, d = (.27, .215, .19), (.17, .13, .13); v = lambda p, col: cara([p], (0, 1, 0), col, .5 / 16)[0]; pon(0, np.array([v(L[j], b), v(L[i], b), v(M_[0], d), v(M_[1], d)])); pon(0, np.array([v(M_[1], d), v(M_[0], d), v(c, d)]))
    F.append([0, .01, 0, .8, .01, .8, .01, 1, 1]); borde = np.zeros((40, 14)); a = np.arange(40) * 2 * math.pi / 40; borde[:, 0] = np.cos(a) * 1.04; borde[:, 2] = -np.sin(a) * 1.04
    for i in range(len(S)):
        P = borde
        for j in range(len(S)):
            if j != i and P is not None: P = recorta(P, S[i], S[j])
        if P is None or len(P) < 3: continue
        L = P[:, :3]; cen = L.mean(0); L = cen + (L - cen) * .97; e = np.array((0, .11, 0)); k = len(F); q = cara(L, (0, 1, 0), (.98, .97, .96), 13.5 / 16, 1.); pon(k, q[::1] if np.cross(L[1] - L[0], L[2] - L[0])[1] > 0 else q[::-1]); B = cen + (L - cen) * .80 - e * (1 + np.array([az3(p)[1] for p in L])[:, None] * .7); pon(k, cara(B[::-1], (0, -1, 0), (.40, .33, .28), .5 / 16))
        for x in range(len(L)): w = (x + 1) % len(L); nn = np.cross(e, L[w] - L[x]); nn /= np.linalg.norm(nn) + 1e-9; nn *= np.sign(nn @ ((L[x] + L[w]) / 2 - cen)) or 1; q = cara([L[x], L[w], B[w], B[x]], nn, (.60, .57, .54), .5 / 16); q[2:, 8:11] *= .7; pon(k, q)
        a_, b_ = np.concatenate([L, B]).min(0), np.concatenate([L, B]).max(0); r3 = lambda v: [round(float(q), 3) for q in v]; F.append([*r3((a_ + b_) / 2), *r3((b_ - a_) / 2), round(float(np.prod(b_ - a_) * .7), 4), 0, 1])
    exportar("pavimento", TRI, dict(m="pavimento", c="pavimento", libre=0, fijo=0, p=F, v=[[] for _ in F]))

if quiere("pavimento"): pavimento()
for blend in sorted(glob.glob(f"{AQUI}/modulos_*.blend")):
    paq = os.path.basename(blend)[8:-6]; lista = [t for t, m in TIPOS.items() if m["p"] == paq and t in FICHA and quiere(t)]
    if not lista: continue
    bpy.ops.wm.open_mainfile(filepath=blend)
    for t in lista:
        piel = [leer(bpy.data.objects[n]) for n in (t, t + "_h") if n in bpy.data.objects]; exportar(t, *fracturar(t, piel, TIPOS[t], FICHA[t], sum(map(ord, t))))
if any(quiere(f"plaza_{i}") for i in range(23)) or any(quiere("p_" + k) for k in PLAZA["instancias"]):
    bpy.ops.wm.open_mainfile(filepath=f"{AQUI}/plaza.blend"); E, ME = leer(bpy.data.objects["edificios"]); HJ, MH = leer(bpy.data.objects["hojas"]); B = MUNDO["plaza"][:22] + [[0, -67, 5.6, 4.6]]; cen = E[..., :3].mean(1)
    dist = np.stack([np.hypot(np.maximum(np.abs(cen[:, 0] - b[0]) - b[2], 0), np.maximum(np.abs(cen[:, 2] - b[1]) - b[3], 0)) for b in B]); de = dist.argmin(0); ch = HJ[..., :3].mean(1); ch = np.repeat((ch[0::2] + ch[1::2]) / 2, 2, 0); dh = np.stack([np.hypot(np.maximum(np.abs(ch[:, 0] - b[0]) - b[2], 0), np.maximum(np.abs(ch[:, 2] - b[1]) - b[3], 0)) for b in B]); hh = np.where(dh.min(0) < .95, dh.argmin(0), -1); hh[(ch[:, 1] < 2) & (dh.min(0) > .5)] = -1
    for i, b in enumerate(B):      # cada edificio de la plaza, en sus coordenadas del mundo y con su luz horneada
        t = f"plaza_{i}"
        if not quiere(t): continue
        c = [[q[0], q[1], q[2], q[3], q[4], q[5], q[6], q[7], q[8], q[9]] for q in (MUNDO["plaza"][22:] if i == 22 else [MUNDO["plaza"][i]])]; exportar(t, *fracturar(t, [(E[de == i], ME[de == i]), (HJ[hh == i], MH[hh == i])], dict(b=c, c=[]), dict(clase="edificio", mat="piedra", s0=1.45, s1=3.2), 100 + i))
    for k in ("maceta", "farola", "banco", "papelera", "bolardo", "jardinera", "jacaranda", "arbol", "cipres", "valla"):
        if not quiere("p_" + k): continue
        piel = [leer(bpy.data.objects[n]) for n in (f"p_{k}", f"p_{k}_h") if n in bpy.data.objects]; q = np.concatenate([p[0][..., :3].reshape(-1, 3) for p in piel]); lo, hi = q.min(0), q.max(0); ra = .26 if k in ("jacaranda", "arbol", "cipres") else .28 if k == "farola" else None
        c = dict(b=[], c=[[0, 0, ra, 0, 4, 0]]) if ra else dict(b=[[(lo[0] + hi[0]) / 2, (lo[2] + hi[2]) / 2, (hi[0] - lo[0]) / 2, (hi[2] - lo[2]) / 2, 0, hi[1], 0, 0, 0, 0]], c=[]); exportar("p_" + k, *fracturar("p_" + k, piel, c, FICHA[k], 300 + len(k)))
