"""Paso 5: modela la ciudad, hornea la luz con Cycles y exporta plaza.glb, objetos.glb y plaza.json.

    python 05_plaza.py            modela + hornea + exporta
    python 05_plaza.py --rapido   horneado de baja calidad para iterar
Coordenadas Blender: x derecha, y fondo (norte), z arriba. En el juego: (x, z, -y).

Dos clases de geometría:
  - suelo y edificios cercanos: malla única por zona, con la luz del sol, la oclusión y el contacto horneados.
  - piezas repetidas (p_*: árboles, farolas, bancos, papeleras, edificios de fondo, torres): un solo modelo en
    el GLB y una lista de posiciones en plaza.json; el juego las dibuja como instancias (src/instancias.js).
    Las que terminan en "_l" son la versión ligera para lejos.
"""
import os, sys, math, json
AQUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, AQUI); SAL = f"{AQUI}/../assets"
import bpy, bmesh, numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
RAPIDO = "--rapido" in sys.argv; rng = np.random.default_rng(4)
SOL = np.array([-.60, -.38, .70]); SOL = SOL / np.linalg.norm(SOL)       # dirección hacia el sol
hx = lambda h: np.array([int(h.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)]) / 255.

class Lote:
    """Acumula polígonos por material con UV en metros y color por vértice."""
    def __init__(s): s.m = {}
    def cara(s, mat, V, col, uv=None, n=None):
        V = np.asarray(V, float); L = s.m.setdefault(mat, dict(V=[], F=[], UV=[], C=[], N=[])); b = len(L["V"]); L["V"] += V.tolist(); L["F"].append(tuple(range(b, b + len(V))))
        if uv is None:
            no = np.cross(V[1] - V[0], V[2] - V[0]); k = np.argmax(np.abs(no)); uv = V[:, [1, 2]] if k == 0 else V[:, [0, 2]] if k == 1 else V[:, [0, 1]]
        L["UV"] += np.asarray(uv, float).tolist(); L["C"] += [tuple(col)] * len(V) if np.ndim(col) == 1 else [tuple(c) for c in col]; L["N"] += [None] * len(V) if n is None else [tuple(q) for q in n]
class Marco:
    """Sistema local: u a lo ancho, v profundidad hacia fuera, z arriba."""
    def __init__(s, o, ang=0): s.o = np.array(o, float); a = math.radians(ang); s.u = np.array([math.cos(a), math.sin(a), 0]); s.v = np.array([math.sin(a), -math.cos(a), 0])
    def __call__(s, u, v, z): return s.o + s.u * u + s.v * v + np.array([0, 0, z])
G = Lote(); E = Lote(); O = {}; COL = {"cajas": [], "circulos": []}
def var(c, k=.05): return np.clip(np.asarray(c) * (1 + rng.uniform(-k, k)), 0, 1)
def caja(L, mat, M, c, t, col, bisel=0, sin=(), uvk=1.0):
    """Caja en marco local. c = centro de la base, t = tamaños (u,v,z)."""
    a, b, h = t[0] / 2, t[1] / 2, t[2]; q = lambda u, v, z: M(c[0] + u, c[1] + v, c[2] + z)
    if bisel:
        k = bisel; r0 = [(-a + k, -b), (a - k, -b), (a, -b + k), (a, b - k), (a - k, b), (-a + k, b), (-a, b - k), (-a, -b + k)]; sup = [(u * (1 - k / a), v * (1 - k / b)) for u, v in r0]
        for i in range(8):
            j = (i + 1) % 8; L.cara(mat, [q(*r0[j], 0), q(*r0[i], 0), q(*r0[i], h - k), q(*r0[j], h - k)], col); L.cara(mat, [q(*r0[j], h - k), q(*r0[i], h - k), q(*sup[i], h), q(*sup[j], h)], np.clip(np.array(col) * 1.12, 0, 1))
        L.cara(mat, [q(*p, h) for p in sup][::-1], col)
        return
    C = {"f": [(-a, b, 0), (a, b, 0), (a, b, h), (-a, b, h)][::-1], "t": [(-a, -b, 0), (a, -b, 0), (a, -b, h), (-a, -b, h)], "d": [(a, -b, 0), (a, b, 0), (a, b, h), (a, -b, h)], "i": [(-a, -b, 0), (-a, b, 0), (-a, b, h), (-a, -b, h)][::-1], "s": [(-a, -b, h), (a, -b, h), (a, b, h), (-a, b, h)], "b": [(-a, -b, 0), (a, -b, 0), (a, b, 0), (-a, b, 0)][::-1]}
    # marco (u, v fuera, z) es zurdo respecto al mundo: se invierte el orden
    for k, f in C.items():
        if k not in sin: L.cara(mat, [q(*p) for p in f][::-1], col)
def torno(L, mat, M, c, perfil, n, col, tapa=True):
    """Revolución: perfil = [(radio, z)...] de abajo hacia arriba."""
    A = [2 * math.pi * i / n for i in range(n)]
    for (r0, z0), (r1, z1) in zip(perfil, perfil[1:]):
        for i in range(n):
            a, b = A[i], A[(i + 1) % n]; p = [(r0, a, z0), (r0, b, z0), (r1, b, z1), (r1, a, z1)]; V = [M(c[0] + r * math.cos(t), c[1] - r * math.sin(t), c[2] + z) for r, t, z in p]
            nr = (z1 - z0), (r0 - r1); s_ = math.hypot(*nr) or 1; N = [M(math.cos(t) * nr[0] / s_, -math.sin(t) * nr[0] / s_, nr[1] / s_) - M.o for _, t, _ in p]
            if min(r0, r1) < 1e-4: V = V[:3] if r1 < 1e-4 else [V[0], V[2], V[3]]; N = N[:3] if r1 < 1e-4 else [N[0], N[2], N[3]]; uv = [(0, 0), (.3, 0), (.3, .3)]
            else: uv = [(r0 * a, z0 + r0), (r0 * (a if i == n else a + 2 * math.pi / n), z0 + r0), (r0 * (a + 2 * math.pi / n), z1 + r1), (r0 * a, z1 + r1)]
            L.cara(mat, V, col, uv, N)
    if tapa: r, z = perfil[-1]; L.cara(mat, [M(c[0] + r * math.cos(t), c[1] - r * math.sin(t), c[2] + z) for t in A], col) if r > 1e-3 else None
def varilla(L, mat, p0, p1, r, col, n=5):
    p0, p1 = np.array(p0, float), np.array(p1, float); T = (p1 - p0) / np.linalg.norm(p1 - p0); S = np.cross(T, [0, 0, 1.]); S = S / np.linalg.norm(S) if np.linalg.norm(S) > .01 else np.array([1., 0, 0]); B = np.cross(S, T)
    d = [math.cos(2 * math.pi * i / n) * S + math.sin(2 * math.pi * i / n) * B for i in range(n)]
    for i in range(n): a, b = d[i], d[(i + 1) % n]; L.cara(mat, [p0 + b * r, p0 + a * r, p1 + a * r, p1 + b * r], col, None, [b, a, a, b])
W0 = Marco((0, 0, 0))
CREMA, CORAL, PETROL, TINTA, HIERRO = hx("#efe3cc"), hx("#d9583d"), hx("#2b6a75"), hx("#2b3340"), hx("#39424f")

# =============================================================== SUELOS
def piso(mat, x0, x1, y0, y1, z, col=(1, 1, 1), esc=2.4, paso=4.):
    nx, ny = max(1, round((x1 - x0) / paso)), max(1, round((y1 - y0) / paso)); X, Y_ = np.linspace(x0, x1, nx + 1), np.linspace(y0, y1, ny + 1)
    for i in range(nx):
        for j in range(ny): V = np.array([(X[i], Y_[j], z), (X[i + 1], Y_[j], z), (X[i + 1], Y_[j + 1], z), (X[i], Y_[j + 1], z)]); G.cara(mat, V, col, V[:, :2] / esc)
# PX, PY: borde de la plaza. CX, CY: borde exterior de la calzada. FX, FY: línea de fachadas. LEJ: fin de las calles laterales
PX, PY, H = 15.5, 13.0, .16; CX, CY, FX, FY, LEJ, GRIS = 22.3, 20.2, 26.0, 24.2, 58.0, (.98, .97, .96)
CALZADAS = [(-CX, LEJ, PY, CY), (-LEJ, CX, -CY, -PY), (PX, CX, -PY, PY), (-CX, -PX, -PY, PY), (-4.2, 4.2, CY, 62)]      # x0, x1, y0, y1
piso("adoquin", -PX, PX, -PY, PY, H, (1, 1, 1), 3.2)
for c_ in CALZADAS: piso("asfalto", *c_, .0, (1, 1, 1), 5)
for c_ in ((-FX, -4.2, CY, FY), (4.2, LEJ, CY, FY), (-LEJ, FX, -FY, -CY), (CX, FX, -CY, 9.6), (CX, LEJ, 9.6, PY), (-FX, -CX, -9.6, CY), (-LEJ, -CX, -PY, -9.6), (-6.4, -4.2, FY, 62), (4.2, 6.4, FY, 62)): piso("acera", *c_, H, GRIS, 2.6)
BORDE = hx("#c9c3bb")
def bordillo(p, q, w=.26):
    p, q = np.array(p, float), np.array(q, float); L_ = np.linalg.norm(q - p); n = max(1, round(L_ / 1.6)); M = Marco((*p, 0), math.degrees(math.atan2(q[1] - p[1], q[0] - p[0])))
    for i in range(n): caja(G, "revoque", M, ((i + .5) * L_ / n, 0, 0), (L_ / n - .012, w, H + .025), var(BORDE, .06), .03)
def rejilla(p, q, a=.42):      # cuneta oscura junto al bordillo: separa calzada y acera
    p, q = np.array(p, float), np.array(q, float); d = (q - p) / np.linalg.norm(q - p); n = np.array([-d[1], d[0]]) * a; k = max(1, round(np.linalg.norm(q - p) / 4)); P = [p + (q - p) * t for t in np.linspace(0, 1, k + 1)]
    for u, v in zip(P, P[1:]): V = np.array([(*u, .006), (*v, .006), (*(v + n), .006), (*(u + n), .006)]); G.cara("asfalto", V, (.80, .80, .84), V[:, :2] / 5)
# cada tramo va con la calzada a la izquierda del sentido p -> q
for p, q in (((PX, PY), (-PX, PY)), ((-PX, PY), (-PX, -PY)), ((-PX, -PY), (PX, -PY)), ((PX, -PY), (PX, PY)), ((-CX, CY), (-4.2, CY)), ((4.2, CY), (LEJ, CY)), ((LEJ, PY), (CX, PY)), ((CX, PY), (CX, -CY)), ((CX, -CY), (-LEJ, -CY)), ((-LEJ, -PY), (-CX, -PY)), ((-CX, -PY), (-CX, CY)), ((-4.2, CY), (-4.2, 62)), ((4.2, 62), (4.2, CY))):
    bordillo(p, q); rejilla(q, p)
MARCA, TACTIL = hx("#ece7da"), hx("#e6b84c")
def marca(x0, x1, y0, y1, c_=MARCA): V = np.array([(x0, y0, .012), (x1, y0, .012), (x1, y1, .012), (x0, y1, .012)]); G.cara("revoque", V, c_, V[:, :2] / 1.3)
def tactil(x0, x1, y0, y1):    # franja podotáctil amarilla en el borde del paso
    V = np.array([(x0, y0, H + .006), (x1, y0, H + .006), (x1, y1, H + .006), (x0, y1, H + .006)]); G.cara("acera", V, TACTIL * 1.25, V[:, :2] * 1.6)
for s in (-1, 1):              # cuatro pasos de cebra, uno por lado, con línea de detención
    for i in range(8): x = -3.4 + i * .97; marca(x - .28, x + .28, *sorted((s * 13.6, s * 19.7)))
    for i in range(7): y = -2.9 + i * .97; marca(*sorted((s * 16.05, s * 21.75)), y - .28, y + .28)
    tactil(-3.7, 3.7, *sorted((s * 12.80, s * 12.35))); tactil(*sorted((s * 15.30, s * 14.85)), -3.2, 3.2); tactil(*sorted((s * 22.50, s * 22.95)), -3.2, 3.2)
    for t in (-1, 1): marca(*sorted((s * 16.0, s * 18.8)) if t * s > 0 else sorted((s * 19.0, s * 21.8)), *sorted((t * 3.9, t * 4.2)))
tactil(-3.7, 3.7, -20.85, -20.40)
for s in (-1, 1):
    for x in np.arange(5.5, 15, 2.6): marca(s * x - .7, s * x + .7, 16.55, 16.70); marca(s * x - .7, s * x + .7, -16.70, -16.55)
    for x in np.arange(24.5, 56, 2.6): marca(*sorted((s * x - .7, s * x + .7)), s * 16.62 - .075, s * 16.62 + .075)
    for y in (5.6, 8.2, 10.8): marca(s * 18.9 - .075, s * 18.9 + .075, y - .7, y + .7); marca(s * 18.9 - .075, s * 18.9 + .075, -y - .7, -y + .7)
for y in np.arange(24, 60, 3.4): marca(-.08, .08, y, y + 1.6)
# mosaico central (5,2 m)
n = 48; A = [2 * math.pi * i / n for i in range(n)]; c = np.array([0, 0, H + .008])
for i in range(n):
    a, b = A[i], A[(i + 1) % n]; V = [c, c + 5.2 * np.array([math.cos(a), math.sin(a), 0]), c + 5.2 * np.array([math.cos(b), math.sin(b), 0])]; G.cara("mosaico", V, (1, 1, 1), [(.5 + .48 * (p - c)[0] / 5.2, .5 + .48 * (p - c)[1] / 5.2) for p in V])
# franjas de adoquín teñido que ordenan la plaza
def franja(x0, x1, y0, y1, col): V = np.array([(x0, y0, H + .004), (x1, y0, H + .004), (x1, y1, H + .004), (x0, y1, H + .004)]); G.cara("adoquin", V, col, V[:, :2] / 1.6)
for x in (-11.2, 11.2): franja(x - .4, x + .4, -PY + .2, PY - .2, (.62, .70, .74))
for y in (-9.4, 9.4): franja(-10.8, 10.8, y - .4, y + .4, (.62, .70, .74))

# =============================================================== FACHADAS
def cuad(L, mat, P, col, hacia, uv=None):
    """Polígono orientado hacia un punto exterior: evita caras al revés en cubiertas y remates."""
    P = np.asarray(P, float); n = np.cross(P[1] - P[0], P[2] - P[0]); gira = np.dot(n, np.asarray(hacia, float) - P.mean(0)) < 0; L.cara(mat, P[::-1] if gira else P, col, None if uv is None else (np.asarray(uv)[::-1] if gira else uv))
VID = [hx("#6fa9b8"), hx("#5b93a8"), hx("#86bcc2")]
def ventana(L, M, u0, u1, z0, z1, muro, cm, marco, prof=.20, estilo=None, arco=False):
    """Hueco real: derrames, marco, travesaños, vidrio hundido, alféizar."""
    q = M; d = -prof; du, dz = u1 - u0, z1 - z0; cs = np.array(cm) * .80
    L.cara(muro, [q(u0, 0, z0), q(u1, 0, z0), q(u1, d, z0), q(u0, d, z0)][::1], cs); L.cara(muro, [q(u0, d, z1), q(u1, d, z1), q(u1, 0, z1), q(u0, 0, z1)], cs * .9); L.cara(muro, [q(u0, 0, z0), q(u0, d, z0), q(u0, d, z1), q(u0, 0, z1)], cs); L.cara(muro, [q(u1, d, z0), q(u1, 0, z0), q(u1, 0, z1), q(u1, d, z1)], cs)
    cv = VID[rng.integers(3)]; L.cara("vidrio", [q(u0, d, z0), q(u1, d, z0), q(u1, d, z1), q(u0, d, z1)], cv, [(0, 0), (1, 0), (1, 1), (0, 1)]); f = .065; um = (u0 + u1) / 2
    B = lambda a, b, c_, d_: caja(L, "liso", M, ((a + b) / 2, d + .03, c_), (b - a, .06, d_ - c_), marco, sin=("t",)); B(u0, u1, z0, z0 + f); B(u0, u1, z1 - f, z1); B(u0, u0 + f, z0 + f, z1 - f); B(u1 - f, u1, z0 + f, z1 - f); B(um - .025, um + .025, z0 + f, z1 - f)
    if dz > 1.3: B(u0 + f, u1 - f, z0 + dz * .68, z0 + dz * .68 + .045)
    # cortinas interiores
    if rng.random() < .6:
        k = rng.uniform(.18, .34) * du; cc = var(CREMA, .1) if rng.random() < .7 else var(hx("#d99a7c"), .1)
        for a, b in ((u0 + f, u0 + k), (u1 - k, u1 - f)): L.cara("liso", [q(a, d + .012, z0 + f), q(b, d + .012, z0 + f), q(b * .6 + a * .4 if a < um else b, d + .012, z1 - f), q(a if a < um else a * .6 + b * .4, d + .012, z1 - f)], cc)
    caja(L, "liso", M, (um, .06, z0 - .09), (du + .26, .20, .09), marco * .97, sin=("t",))
def muro(L, M, W, z0, z1, huecos, mat, col):
    """Pared con huecos rectangulares, sin caras ocultas."""
    U = sorted({0, W, *[h[0] for h in huecos], *[h[1] for h in huecos]}); Z = sorted({z0, z1, *[h[2] for h in huecos], *[h[3] for h in huecos]})
    for a, b in zip(U, U[1:]):
        for c_, d in zip(Z, Z[1:]):
            m = ((a + b) / 2, (c_ + d) / 2)
            if any(h[0] < m[0] < h[1] and h[2] < m[1] < h[3] for h in huecos): continue
            k = lambda z: np.array(col) * (.84 + .16 * min(1, max(0, (z - .2) / 2.2)))     # base más sucia
            L.cara(mat, [M(a, 0, c_), M(b, 0, c_), M(b, 0, d), M(a, 0, d)], [k(c_), k(c_), k(d), k(d)], np.array([(a, c_), (b, c_), (b, d), (a, d)]) / (1.55 if mat == "ladrillo" else 4.0))
def letrero(M, u, z, i, an=3.4, al=.52): v0 = 1 - (i + 1) / 8; caja(E, "liso", M, (u, .13, z - .04), (an + .10, .10, al + .08), TINTA, sin=("t",)); E.cara("letreros", [M(u - an / 2, .19, z), M(u + an / 2, .19, z), M(u + an / 2, .19, z + al), M(u - an / 2, .19, z + al)], (1, 1, 1), [(.004, v0 + .003), (.996, v0 + .003), (.996, v0 + .122), (.004, v0 + .122)])
def toldo(M, u, z, an, c1, c2, sal=1.25, cai=.55):
    n = max(4, round(an / .38)); n += 1 - n % 2; w = an / n
    for i in range(n):
        a, b = u - an / 2 + i * w, u - an / 2 + (i + 1) * w; c_ = c1 if i % 2 == 0 else c2; P = [(.02, z), (sal * .55, z - cai * .42), (sal, z - cai)]
        for (v0, z0), (v1, z1) in zip(P, P[1:]): E.cara("liso", [M(a, v1, z1), M(b, v1, z1), M(b, v0, z0), M(a, v0, z0)], c_); E.cara("liso", [M(a, v0, z0 - .015), M(b, v0, z0 - .015), M(b, v1, z1 - .015), M(a, v1, z1 - .015)], c_ * .62)
        m = (a + b) / 2; E.cara("liso", [M(a, sal, z - cai - .16), M(m, sal, z - cai - .24), M(b, sal, z - cai - .16), M(b, sal, z - cai), M(a, sal, z - cai)], c_ * .95); E.cara("liso", [M(a, sal - .01, z - cai - .16), M(m, sal - .01, z - cai - .24), M(b, sal - .01, z - cai - .16), M(b, sal - .01, z - cai), M(a, sal - .01, z - cai)][::-1], c_ * .6)
    for s in (-1, 1): varilla(E, "liso", M(u + s * (an / 2 - .05), .03, z - cai - .1), M(u + s * (an / 2 - .05), sal - .03, z - cai), .016, HIERRO)
def balcon(M, u, z, an, col):
    caja(E, "liso", M, (u, .45, z - .14), (an, .90, .14), col * .95); r = HIERRO
    for v, a, b in ((.86, -an / 2 + .04, an / 2 - .04),): 
        caja(E, "liso", M, (u, v, z + .92), (an - .04, .05, .05), r); caja(E, "liso", M, (u, v, z + .08), (an - .04, .03, .03), r)
        for k in np.linspace(a, b, max(4, int(an / .17))): caja(E, "liso", M, (u + k, v, z), (.022, .022, .92), r, sin=("b", "s"))
    for s in (-1, 1):
        caja(E, "liso", M, (u + s * (an / 2 - .04), .43, z + .92), (.05, .86, .05), r)
        for k in np.linspace(.1, .74, 5): caja(E, "liso", M, (u + s * (an / 2 - .04), k, z), (.022, .022, .92), r, sin=("b", "s"))
    if rng.random() < .75: maceta(E, M(u + rng.uniform(-.25, .25) * an, .62, z), .17, .8)
TARJ = {}      # tarjetas de follaje por lote
def tarjeta(k, p, n, tam, col, celda, giro=None, rot=0., ao=1.):
    """Plano con textura de hojas; normal esférica para sombrear como una masa."""
    d = rng.normal(size=3) if giro is None else np.array(giro, float); d /= np.linalg.norm(d); s = np.cross(d, [0, 0, 1.]); s = s / max(np.linalg.norm(s), .01); t = np.cross(s, d); ca, sa = math.cos(rot), math.sin(rot); s, t = s * ca + t * sa, t * ca - s * sa; h = tam / 2
    x0, y0 = (celda % 2) * .5 + .004, .5 - (celda // 2) * .5 + .004; TARJ.setdefault(k, []).append(([p - s * h - t * h, p + s * h - t * h, p + s * h + t * h, p - s * h + t * h], [(x0, y0), (x0 + .492, y0), (x0 + .492, y0 + .492), (x0, y0 + .492)], n, col, ao))
def masa(k, c, r, n, tam, cols, celda=0, achata=1.):
    """Copa: tarjetas sobre una esfera irregular, color según altura y profundidad."""
    c = np.array(c, float)
    for _ in range(n):
        d = rng.normal(size=3); d /= np.linalg.norm(d); d[2] = d[2] if d[2] > -.5 else -d[2] * .4; f = rng.random() ** .35; p = c + d * r * f * np.array([1, 1, achata]); col = cols[rng.integers(len(cols))] * rng.uniform(.9, 1.1); tarjeta(k, p, d, tam * rng.uniform(.8, 1.25), col, celda, d * .6 + rng.normal(size=3) * .55, rng.uniform(0, 6.28), .35 + .65 * f * (.65 + .35 * d[2]))
VERDE = [hx("#5f9a4a"), hx("#79ad4d"), hx("#4f8a4c"), hx("#92bb58")]; LILA = [hx("#9a7fd0"), hx("#b296e0"), hx("#8468bf"), hx("#c7aeea")]; ROSA = [hx("#e8788a"), hx("#f29aa0"), hx("#5f9a4a")]
def maceta(L, p, r, k=1., flor=True):
    M = Marco(p); c_ = var(hx("#b8603f"), .1); torno(L, "revoque", M, (0, 0, 0), [(r * .72, 0), (r * .98, r * 1.5), (r * 1.10, r * 1.5), (r * 1.10, r * 1.8), (r * .92, r * 1.8), (r * .9, r * 1.6)], 10, c_, True); masa("hojas", np.array(p) + [0, 0, r * 2.5], r * 1.35, int(12 * k) + 4, r * 2.3, ROSA if flor and rng.random() < .6 else VERDE[:3], 0, .9)
def aire(M, u, z): caja(E, "liso", M, (u, .22, z), (.78, .36, .52), hx("#d9d6cf"), .03); [caja(E, "liso", M, (u - .10, .405, z + .10 + i * .075), (.44, .012, .03), hx("#7f858c"), sin=("t",)) for i in range(5)]; caja(E, "liso", M, (u, .2, z - .05), (.6, .34, .05), HIERRO)
PIZARRA, BARRO = hx("#5f7488"), hx("#c8694a")
def cornisa(M, W, z, marco, tipo="clasica"):
    """Remate volado. clasica = ménsulas y tres molduras; dentada = dados de ladrillo; simple = losa moderna."""
    if tipo == "simple": caja(E, "liso", M, (W / 2, .16, z - .20), (W + .5, .44, .30), marco, sin=("t",)); return
    for v, zz, hh, cc in ((.16, 0, .16, .95), (.30, .16, .14, 1.), (.42, .30, .12, 1.04)): caja(E, "liso", M, (W / 2, v / 2 - .02, z - .28 + zz), (W + v * 2, v + .04, hh), np.clip(marco * cc, 0, 1), sin=("t",))
    paso, an, al = (.75, .13, .22) if tipo == "clasica" else (.36, .18, .16)
    for u_ in np.arange(paso / 2, W, paso): caja(E, "liso", M, (u_, .14, z - .28 - al), (an, .24, al), marco * .85, sin=("t",))
def fronton(M, u, z, an, col, tipo):
    """Guardapolvo sobre la ventana: recto, triangular o en arco."""
    a = an / 2 + .16; caja(E, "liso", M, (u, .09, z + .05), (2 * a, .20, .09), col, sin=("t",))
    P = [(-a, 0), (a, 0), (0, .36)] if tipo == "tri" else [(-a, 0), (a, 0)] + [(a * math.cos(t), .40 * math.sin(t)) for t in np.linspace(0, math.pi, 8)[1:-1]] if tipo == "arco" else []
    if P:
        F = [M(u + p, .13, z + .14 + q) for p, q in P]; E.cara("liso", F, col * .93)
        for i in range(1, len(P)): p, q = P[i], P[(i + 1) % len(P)]; cuad(E, "liso", [M(u + p[0], .0, z + .14 + p[1]), M(u + p[0], .19, z + .14 + p[1]), M(u + q[0], .19, z + .14 + q[1]), M(u + q[0], .0, z + .14 + q[1])], col, M(u + (p[0] + q[0]), .1, z + 3))
def persianas(M, h, col):
    u_ = (h[0] + h[1]) / 2; cp = var(col, .06)
    for s in (-1, 1): uc = u_ + s * ((h[1] - h[0]) / 2 + .31); caja(E, "madera", M, (uc, .035, h[2]), (.52, .06, h[3] - h[2]), cp, sin=("t",)); [caja(E, "liso", M, (uc, .072, h[2] + .12 + q * .19), (.40, .018, .07), cp * .78, sin=("t", "b", "d", "i")) for q in range(int((h[3] - h[2] - .2) / .19))]
def mirador(M, u, z0, z1, alto, col, marco, ang, an=2.0, sal=.75):
    """Cuerpo acristalado que sobresale de la fachada a lo largo de varios pisos."""
    F = Marco(M(u - an / 2, sal, 0), ang); D = Marco(M(u + an / 2, sal, 0), ang + 90); I = Marco(M(u - an / 2, 0, 0), ang - 90); n = round((z1 - z0) / alto)
    for K, w, hs in ((F, an, [(.16, an - .16)]), (D, sal, [(.12, sal - .12)]), (I, sal, [(.12, sal - .12)])):
        hu = [(a, b, z0 + p * alto + .75, z0 + p * alto + 2.65) for p in range(n) for a, b in hs]; muro(E, K, w, z0, z1, hu, "madera", col); [ventana(E, K, *h, "madera", col, marco, .10) for h in hu]
    for k, (e, hh) in enumerate(((.0, .18), (.22, .16))): caja(E, "liso", M, (u, sal / 2 - e / 2, z0 - .18 - k * .16), (an + .14 - 2 * e, sal - e + .07, hh), marco * (1 - .1 * k), sin=("t",))
    for p in range(1, n): caja(E, "liso", M, (u, sal / 2, z0 + p * alto - .06), (an + .10, sal + .05, .12), marco, sin=("t",))
    caja(E, "liso", M, (u, sal / 2, z1), (an + .30, sal + .15, .14), marco, sin=("t",)); T = [M(u + a, b, z1 + .14) for a, b in ((-an / 2, 0), (-an / 2, sal), (an / 2, sal), (an / 2, 0))]; C = [M(u - an / 4, 0, z1 + .62), M(u + an / 4, 0, z1 + .62)]
    for P in ([T[1], T[2], C[1], C[0]], [T[0], T[1], C[0]], [T[2], T[3], C[1]]): cuad(E, "teja", P, PIZARRA, M(u, 9, z1 + 9))
def torreon(C, ang, z0, z1, alto, col, marco, dirs, r=1.75, techo=PIZARRA):
    """Torrecilla octogonal de esquina con cubierta apuntada; dirs = caras (en pasos de 45 grados) que dan a la calle."""
    ap, la = r * math.cos(math.pi / 8), 2 * r * math.sin(math.pi / 8); n = round((z1 - z0) / alto); C = np.array([C[0], C[1], H]); K0 = Marco(C)
    for k in dirs:
        a = ang + k * 45; Q = Marco((0, 0, 0), a); K = Marco(C + Q.v * ap - Q.u * la / 2, a); hu = [(.22, la - .22, z0 + p * alto + .8, z0 + p * alto + 2.65) for p in range(n)]; muro(E, K, la, z0, z1 + .5, hu, "revoque", col); [ventana(E, K, *h, "revoque", col, marco, .14) for h in hu]
        for z in [z0 + p * alto - .08 for p in range(n)] + [z1 + .05, z1 + .38]: caja(E, "liso", K, (la / 2, .04, z), (la + .07, .12, .14), marco)
    torno(E, "revoque", K0, (0, 0, z0 - 1.15), [(0, .30), (.16, .34), (.20, .50), (.62, .60), (.66, .74), (1.08, .82), (1.12, .97), (r * .98, 1.04), (r * 1.0, 1.12)], 16, marco * .95, False)
    torno(E, "teja", K0, (0, 0, z1 + .5), [(r * 1.18, 0), (r * 1.02, .35), (r * .62, 1.6), (r * .30, 2.9), (0, 4.0)], 16, techo); torno(E, "liso", K0, (0, 0, z1 + 4.3), [(.03, 0), (.03, .5), (.14, .62), (.14, .72), (.02, .9), (0, 1.5)], 6, hx("#e2b04a"))
def mansarda(M, W, D_, z, ang, nv, col, marco, h=2.7, s=1.15):
    """Cubierta empinada de pizarra con buhardillas."""
    a, b = [(0, .12), (W, .12), (W, -D_), (0, -D_)], [(s, -s), (W - s, -s), (W - s, -D_ + s), (s, -D_ + s)]; cen = M(W / 2, -D_ / 2, z)
    for i in range(4): j = (i + 1) % 4; P = [M(*a[i], z), M(*a[j], z), M(*b[j], z + h), M(*b[i], z + h)]; l = W if i % 2 == 0 else D_; cuad(E, "teja", P, col, cen + (np.mean(P, 0) - cen) * 5, np.array([(0, 0), (l, 0), (l - s, h), (s, h)]) / 1.6)
    E.cara("revoque", [M(*p, z + h) for p in b][::1], hx("#a59a92")); caja(E, "liso", M, (W / 2, -s, z + h - .05), (W - 2 * s + .2, .2, .16), marco); aw = W / nv
    for i in range(nv):
        u0 = (i + .5) * aw - .7
        if u0 < s * .7 or u0 + 1.4 > W - s * .7: continue
        K = Marco(M(u0, -.12, 0), ang); hd = (.18, 1.22, z + .45, z + 1.85); muro(E, K, 1.4, z + .1, z + 2.0, [hd], "revoque", marco); ventana(E, K, *hd, "revoque", marco, marco, .12)
        for u_, o in ((0, -5), (1.4, 5)): cuad(E, "teja", [K(u_, 0, z + .1), K(u_, 0, z + 2.0), K(u_, -s, z + 2.0), K(u_, -s, z + .1)], col * .95, K(u_ + o, 0, z + 1))
        for u_, o in ((-.14, -5), (1.54, 5)): cuad(E, "teja", [K(u_, .14, z + 1.94), K(.7, .14, z + 2.55), K(.7, -s - .2, z + 2.55), K(u_, -s - .2, z + 1.94)], col * 1.08, K(u_ + o, 0, z + 9))
        E.cara("liso", [K(-.14, .13, z + 1.94), K(1.54, .13, z + 1.94), K(.7, .13, z + 2.55)], marco * .97)
def tejado(M, W, D_, z, col, h=None, vuelo=.45):
    """Cubierta a cuatro aguas con alero, para los edificios bajos."""
    h = h or min(W, D_) * .34; e = vuelo; k = min(W, D_) / 2; R1, R2 = ((k, -D_ / 2), (W - k, -D_ / 2)) if W >= D_ else ((W / 2, -k), (W / 2, -D_ + k)); A = [M(-e * .2, e, z), M(W + e * .2, e, z), M(W + e * .2, -D_ - e, z), M(-e * .2, -D_ - e, z)]; r1, r2 = M(*R1, z + h), M(*R2, z + h); up = M(W / 2, -D_ / 2, z + 40)
    caras = ([A[0], A[1], r2, r1], [A[1], A[2], r2], [A[2], A[3], r1, r2], [A[3], A[0], r1]) if W >= D_ else ([A[0], A[1], r1], [A[1], A[2], r2, r1], [A[2], A[3], r2], [A[3], A[0], r1, r2])
    for P in caras: P = np.array(P); d = P[1] - P[0]; d /= np.linalg.norm(d); g = P[-1] - P[0]; g = g - d * (g @ d); g /= np.linalg.norm(g); cuad(E, "teja", P, col, up, np.array([((p - P[0]) @ d, (p - P[0]) @ g) for p in P]) / 1.6)
    varilla(E, "liso", r1 + [0, 0, .02], r2 + [0, 0, .021], .10, col * .8, 6); caja(E, "liso", M, (W / 2, e - .03, z - .12), (W + .2, .10, .16), CREMA); cuad(E, "liso", [M(0, e, z - .01), M(W, e, z - .01), M(W, 0, z - .01), M(0, 0, z - .01)], CREMA * .8, M(W / 2, 0, -50))
    c = M(W * .28, -D_ * .62, z + h * .35); caja(E, "ladrillo", Marco(c), (0, 0, 0), (.7, .55, h * .95), hx("#b9614a")); caja(E, "liso", Marco(c), (0, 0, h * .95), (.86, .7, .10), CREMA)
def azotea(M, W, D_, z, techo, ang, mat, col, marco):
    """Lo que se ve por encima del pretil: es lo que da silueta a la manzana."""
    R_ = Marco(M(W * .68, -D_ * .5, z), ang)
    if techo == "agua":
        [varilla(E, "liso", R_(a, b, 0), R_(a * .9, b * .9, 1.5), .06, HIERRO) for a in (-.8, .8) for b in (-.8, .8)]; torno(E, "madera", R_, (0, 0, 1.5), [(1.15, 0), (1.18, 1.9), (1.28, 1.92), (0, 2.75)], 14, hx("#a8674a")); [torno(E, "liso", R_, (0, 0, 1.5 + q), [(1.19, 0), (1.19, .06)], 14, HIERRO, False) for q in (.35, 1.0, 1.6)]
    elif techo == "caseta": caja(E, mat, R_, (0, 0, 0), (2.8, 2.4, 2.3), np.array(col) * .92); caja(E, "liso", R_, (0, 0, 2.3), (3.1, 2.7, .16), marco); caja(E, "liso", R_, (0, 1.21, .05), (.9, .04, 1.95), PETROL); varilla(E, "liso", R_(-1, 0, 2.4), R_(-1, 0, 5.4), .035, HIERRO); [varilla(E, "liso", R_(-1.6 + q * .15, 0, 4.2 + q * .4), R_(-.4 - q * .15, 0, 4.2 + q * .4), .02, HIERRO) for q in range(3)]
    elif techo == "cartel": f_ = D_ * .5 - .9; caja(E, "liso", R_, (-W * .18, f_, 1.1), (4.4, .14, 2.4), TINTA); q = [R_(-W * .18 + a, f_ + .08, b) for a, b in ((-2.1, 1.2), (2.1, 1.2), (2.1, 3.4), (-2.1, 3.4))]; E.cara("letreros", q, (1, 1, 1), [(.255, .035), (.495, .035), (.495, .20), (.255, .20)]); [varilla(E, "liso", R_(-W * .18 + s, f_ - .1, 0), R_(-W * .18 + s, f_ - .1, 1.4), .06, HIERRO) for s in (-1.7, 1.7)]
    elif techo == "jardin":
        for u_ in np.arange(.9, W - .4, 1.5): caja(E, "madera", M, (u_, -.65, z), (1.2, .5, .75), hx("#8a5a40")); masa("hojas", M(u_, -.6, z + 1.0), .55, 11, .62, VERDE if rng.random() < .7 else ROSA, 0, .8)
        for a in (-1.5, 1.5): [varilla(E, "madera", R_(a, b, 0), R_(a, b, 2.4), .07, hx("#b57a4d"), 4) for b in (-1.2, 1.4)]
        for b in np.linspace(-1.5, 1.7, 7): caja(E, "madera", R_, (0, b, 2.4), (3.7, .10, .14), hx("#b57a4d"))
        masa("hojas", R_(0, .2, 2.62), 1.4, 24, .8, VERDE, 0, .25)
def ropa(M, u, z):          # ropa tendida en el balcón
    varilla(E, "liso", M(u - .8, .98, z + 1.25), M(u + .8, .98, z + 1.25), .012, TINTA, 3)
    for k in range(4): a = u - .66 + k * .36; c_ = [CREMA, CORAL, hx("#8fb8cf"), hx("#e5b75c")][rng.integers(4)]; h_ = rng.uniform(.4, .62); [E.cara("liso", [M(a, .98, z + 1.24 - h_), M(a + .28, .98, z + 1.24 - h_), M(a + .28, .98, z + 1.24), M(a, .98, z + 1.24)][::q], c_) for q in (1, -1)]
def banderola(M, u, z, i):  # letrero saliente con cartel por ambas caras
    caja(E, "liso", M, (u, .66, z), (.10, .92, 1.0), TINTA); x0 = i * .25; uv = [(x0 + .01, .01), (x0 + .24, .01), (x0 + .24, .24), (x0 + .01, .24)]
    for s in (-1, 1): P = [M(u + s * .055, a, b) for a, b in ((.25, z + .05), (1.07, z + .05), (1.07, z + .95), (.25, z + .95))]; E.cara("letreros", P if s < 0 else [P[1], P[0], P[3], P[2]], (1, 1, 1), uv)
    varilla(E, "liso", M(u, 0, z + .9), M(u, .25, z + .9), .03, HIERRO)
def edificio(o, ang, W, D_, pisos, col, mat="revoque", marco=CREMA, alto=3.25, pb=4.1, tienda=None, vanos=None, balc=(), laterales=99, techo="agua", acento=CORAL, corn="clasica", front=None, mira=(), corrido=(), atico=0, sillares=True, bandera=None, postigos=3, frontal2=None):
    """laterales = primer piso con ventanas en las medianeras; mira = vanos con mirador; corrido = pisos con balcón continuo; atico = pisos retranqueados."""
    M = Marco((*o, H), ang); nv = vanos or max(2, round(W / 2.3)); aw = W / nv; tope = pb + pisos * alto; col = np.array(col); c2 = col if frontal2 is None else np.array(frontal2)
    # planta baja
    if tienda is not None:
        tc = np.array(tienda[1]); pu = nv // 2 * aw + aw / 2 if nv % 2 else W * .5; hu = [(a, b, .62, 2.85) for a, b in ((.45, pu - .85), (pu + .85, W - .45))] + [(pu - .55, pu + .55, .02, 2.75)]; muro(E, M, W, 0, pb, hu, "madera", tc)
        for a, b, c_, d in hu[:2]:
            ventana(E, M, a, b, c_, d, "madera", tc * .9, marco, .28); caja(E, "madera", M, ((a + b) / 2, .04, .02), (b - a - .3, .06, .46), tc * 1.18)
            for u_ in np.arange(a + .35, b - .2, .55): caja(E, "liso", M, (u_, -.16, c_ + .06), (rng.uniform(.18, .34), .16, rng.uniform(.18, .5)), var([CORAL, CREMA, PETROL, hx("#e0a64c")][rng.integers(4)], .1), sin=("t", "b")) if rng.random() < .8 else None
        a, b, c_, d = hu[2]; ventana(E, M, a, b, c_, d, "madera", tc * .8, var(hx("#8a4a35"), .1), .30); toldo(M, W / 2, 3.12, W - .7, tienda[2], CREMA); letrero(M, W / 2, 3.32, tienda[0], min(4.2, W - 1.2)); caja(E, "revoque", M, ((a + b) / 2, .35, 0), (1.7, .7, .07), BORDE)
        for u_ in (.9, W - .9): caja(E, "liso", M, (u_, .10, 3.35), (.14, .2, .26), hx("#f7d58c"), .03)
        for u_ in (.7, W - .7): PON("maceta", M(u_, .62, 0), rng.uniform(0, 360), rng.uniform(.9, 1.15), 1 if rng.random() < .5 else 0)
    else:
        hu = [((i + .5) * aw - .62, (i + .5) * aw + .62, 1.0, 3.0) for i in range(nv)]; k = nv // 2; hu[k] = (hu[k][0], hu[k][1], .02, 2.85); muro(E, M, W, 0, pb, hu, mat, c2 * .96); um = (hu[k][0] + hu[k][1]) / 2
        for i, h in enumerate(hu): ventana(E, M, *h, mat, c2, marco if i != k else var(acento, .08), .24); fronton(M, (h[0] + h[1]) / 2, h[3], 1.24, marco, "recto") if i != k else None
        caja(E, "liso", M, (um, .42, 3.0), (1.9, .84, .12), marco); [caja(E, "revoque", M, (um, .30 * (2 - q), .10 * q), (1.8 - .0 * q, .60 * (2 - q), .10), BORDE) for q in (0, 1)]; [caja(E, "liso", M, (um + s * .82, .10, 0), (.16, .20, 3.0), marco, sin=("t", "s")) for s in (-1, 1)]
        for i in range(nv + 1):     # zócalo de piedra, interrumpido en la puerta
            a, b = max(0, i * aw - aw / 2 + .0), min(W, i * aw + aw / 2); a, b = (0 if i == 0 else (i - .5) * aw), (W if i == nv else (i + .5) * aw)
            if a < um < b: a = um + .92
            elif abs(b - um) < .01: b = um - .92
            elif abs(a - um) < .01: a = um + .92
            if b - a > .1: caja(E, "revoque", M, ((a + b) / 2, .05, 0), (b - a, .12, .62), marco * .72, sin=("t",))
    caja(E, "liso", M, (W / 2, .10, pb - .16), (W + .16, .26, .20), marco, sin=("t",)); caja(E, "liso", M, (W / 2, .06, pb - .28), (W + .08, .16, .12), marco * .88, sin=("t",))
    if bandera is not None: banderola(M, .45, pb + .3, bandera)
    def planta(M, W, nv, z, p):
        aw = W / nv; cor = p in corrido; ts = [i for i in range(nv) if not (i in mira and p < pisos)]; hu = [((i + .5) * aw - .56, (i + .5) * aw + .56, z + (.08 if (i, p) in balc or cor else .85), z + 2.65) for i in ts]; muro(E, M, W, z, z + alto, hu, mat, col)
        for i, h in zip(ts, hu):
            ventana(E, M, *h, mat, col, marco); u_ = (h[0] + h[1]) / 2; con = False
            if front: fronton(M, u_, h[3], 1.12, marco, front if p == 0 or front == "arco" else "recto")
            if cor: continue
            if (i, p) in balc: balcon(M, u_, z + .02, 1.75, marco); ropa(M, u_, z) if rng.random() < .22 else None
            elif postigos and (i + p) % postigos == 0 or techo == "contra": persianas(M, h, acento)
            elif rng.random() < .16: aire(M, u_ + .1, z + .22)
            elif rng.random() < .40: caja(E, "madera", M, (u_, .20, h[2] - .02), (1.0, .22, .20), hx("#7a4a35")); masa("hojas", M(u_, .20, h[2] + .26), .30, 9, .42, ROSA, 0, .6)
        if cor: balcon(M, W / 2, z + .02, W - .5, marco)
        if p: caja(E, "liso", M, (W / 2, .035, z - .06), (W + .04, .09, .12), marco * .95, sin=("t",))
    for p in range(pisos): planta(M, W, nv, pb + p * alto, p)
    for i in mira: mirador(M, (i + .5) * aw, pb + .1, pb + .1 + max(1, pisos - 1) * alto, alto, acento * .95, marco, ang)
    if sillares:
        for s in (0, 1):
            for k in range(int((tope - pb) / .5)): caja(E, "revoque", M, (s * W + (1 - 2 * s) * (.20 if k % 2 else .28), .025, pb + k * .5 + .02), (.40 if k % 2 else .56, .07, .46), marco * .95, sin=("t",))
    else:
        for s in (.14, W - .14): caja(E, "liso", M, (s, .04, pb), (.28, .10, tope - pb - .3), marco, sin=("t", "s", "b"))
    cornisa(M, W, tope, marco, corn); plano_ = techo not in ("mansarda", "tejado"); alt_mur = tope + (.8 if plano_ else .14)
    if plano_: caja(E, mat, M, (W / 2, -.12, tope + .14), (W, .24, .72), col * .95); caja(E, "liso", M, (W / 2, -.12, tope + .86), (W + .12, .36, .09), marco)
    # medianeras, fondo y cubierta
    for lado in (0, 1):
        ML = Marco(M(0, -D_, 0), ang - 90) if lado == 0 else Marco(M(W, 0, 0), ang + 90); l0 = laterales[lado] if isinstance(laterales, tuple) else laterales
        k = max(1, int(D_ / 3.2)); hu = [((i + .5) * D_ / k - .5, (i + .5) * D_ / k + .5, pb + p * alto + .9, pb + p * alto + 2.5) for i in range(k) for p in range(max(0, l0), pisos)]; muro(E, ML, D_, 0, alt_mur, hu, mat, col * .97)
        for h in hu: ventana(E, ML, *h, mat, col, marco); fronton(ML, (h[0] + h[1]) / 2, h[3], 1.0, marco, "recto")
        if l0 == 0:
            for i in range(k):
                u_ = (i + .5) * D_ / k; caja(E, "liso", ML, (u_, .03, .95), (1.36, .06, 2.0), marco, sin=("t",)); x0 = ((i + len(COL["cajas"])) % 4) * .25
                if i % 2: E.cara("letreros", [ML(u_ + a, .075, b) for a, b in ((-.6, 1.05), (.6, 1.05), (.6, 2.85), (-.6, 2.85))], (1, 1, 1), [(x0 + .02, .01), (x0 + .23, .01), (x0 + .23, .24), (x0 + .02, .24)])
                else: E.cara("vidrio", [ML(u_ + a, .075, b) for a, b in ((-.58, 1.05), (.58, 1.05), (.58, 2.85), (-.58, 2.85))], VID[i % 3], [(0, 0), (1, 0), (1, 1), (0, 1)]); [caja(E, "liso", ML, (u_, .09, 1.05 + q), t_, marco, sin=("t",)) for q, t_ in ((0, (.05, .04, 1.8)), (1.2, (1.2, .04, .05)))]
                fronton(ML, u_, 2.95, 1.16, marco, "arco")
            caja(E, "liso", ML, (D_ / 2, .06, pb - .2), (D_, .16, .2), marco, sin=("t",)); caja(E, "liso", ML, (D_ / 2, .10, tope - .2), (D_, .24, .26), marco, sin=("t",)); caja(E, "revoque", ML, (D_ / 2, .05, 0), (D_, .12, .62), marco * .72, sin=("t",))
    MF = Marco(M(W, -D_, 0), ang + 180); muro(E, MF, W, 0, alt_mur, [], mat, col * .9)
    if techo == "mansarda": mansarda(M, W, D_, tope + .14, ang, nv, PIZARRA, marco)
    elif techo == "tejado": tejado(M, W, D_, tope + .16, BARRO)
    else:
        z = tope + .15; E.cara("revoque", [M(0, 0, z), M(0, -D_, z), M(W, -D_, z), M(W, 0, z)][::-1], hx("#a59a92"))
        if atico:               # pisos altos retranqueados: rompen la línea del pretil
            r, wa = 1.7, W - 2.2; A = Marco(M(1.1, -r, 0), ang); na = max(2, nv - 1); za = z + atico * alto; [planta(A, wa, na, z + p * alto, pisos + 1 + p) for p in range(atico)]
            for ML, l in ((Marco(A(0, -(D_ - r), 0), ang - 90), D_ - r), (Marco(A(wa, 0, 0), ang + 90), D_ - r)): h_ = [(l / 2 - .5, l / 2 + .5, z + p * alto + .9, z + p * alto + 2.5) for p in range(atico)]; muro(E, ML, l, z, za + .7, h_, mat, col * .97); [ventana(E, ML, *h, mat, col, marco) for h in h_]
            muro(E, Marco(A(wa, -(D_ - r), 0), ang + 180), wa, z, za + .7, [], mat, col * .9); cornisa(A, wa, za, marco, corn); caja(E, mat, A, (wa / 2, -.12, za + .14), (wa, .24, .62), col * .95); caja(E, "liso", A, (wa / 2, -.12, za + .76), (wa + .12, .36, .09), marco); E.cara("revoque", [A(0, 0, za + .1), A(0, -D_ + r, za + .1), A(wa, -D_ + r, za + .1), A(wa, 0, za + .1)][::-1], hx("#a59a92"))
            azotea(A, wa, D_ - r, za + .1, techo, ang, mat, col, marco); [masa("hojas", M(u_, -.8, z + .45), .5, 10, .6, VERDE, 0, .7) for u_ in (1.0, W * .5, W - 1.0)]
        else: azotea(M, W, D_, z, techo, ang, mat, col, marco)
    p1, p2 = M(0, 0, 0), M(W, -D_, 0); COL["cajas"].append([min(p1[0], p2[0]), min(p1[1], p2[1]), max(p1[0], p2[0]), max(p1[1], p2[1])]); return M, tope
INST = {}
def PON(tipo, p, rot=0, esc=1., tono=0): INST.setdefault(tipo, []).append((float(p[0]), float(p[1]), float(p[2]), float(rot), float(esc), int(tono)))
OCRE, TERRA, SALV, ROSADO, AZUL, HUESO, LADR = hx("#efc071"), hx("#d4714c"), hx("#a3c9ae"), hx("#efae9b"), hx("#8dbad0"), hx("#f0e4cd"), hx("#bd5f47")
MAR, VDE, MIEL, VINO = hx("#33507a"), hx("#3f7a5c"), hx("#e2a13f"), hx("#8c3b2e")
# El sol entra por el suroeste: los edificios altos van al norte y al este (reciben la luz) y los bajos al sur y al oeste (dejan pasar el sol).
# norte (la fachada mira a -Y)
edificio((-FX, FY), 0, 6.8, 9, 5, OCRE, tienda=(1, hx("#8c4030"), CORAL), balc={(1, 0), (1, 2), (0, 3)}, techo="agua", acento=PETROL, front="tri", laterales=(99, 2), bandera=1)
edificio((-19.2, FY), 0, 5.6, 9, 2, HUESO, tienda=(5, hx("#6d4420"), MIEL), techo="tejado", acento=VDE, postigos=1, vanos=2)
_, t_ = edificio((-13.6, FY), 0, 7.2, 9, 3, LADR, "ladrillo", tienda=(0, hx("#1f4b56"), PETROL), balc={(0, 1), (0, 0), (1, 2)}, techo="mansarda", laterales=(99, 0), acento=PETROL, corn="dentada", front="arco"); torreon((-6.4 - .55, FY - .1), 0, 4.1, t_, 3.25, HUESO, CREMA, (0, 1, 2, 7), 1.55)
_, t_ = edificio((6.4, FY), 0, 7.0, 9, 4, SALV, tienda=(3, hx("#38604c"), hx("#4c8a66")), balc={(1, 0), (2, 2), (1, 3)}, techo="mansarda", acento=VDE, laterales=(0, 2), front="recto", postigos=1)
edificio((13.4, FY), 0, 5.8, 9, 2, TERRA, tienda=(4, hx("#33426a"), hx("#41588f")), techo="jardin", acento=hx("#f0d9a8"), corn="dentada", vanos=2, front="arco", bandera=2)
edificio((19.2, FY), 0, 9.2, 9, 5, ROSADO, tienda=(2, VINO, CORAL), balc={(0, 1), (3, 3), (0, 4)}, corrido={0}, mira=(2,), techo="caseta", acento=MAR, atico=1, laterales=(2, 0), front="tri")
# este (mira a -X)
_, t_ = edificio((FX, 9.6), -90, 8.4, 8, 4, HUESO, tienda=(0, MAR, hx("#41588f")), balc={(2, 0), (2, 2)}, mira=(1,), techo="mansarda", acento=CORAL, laterales=(0, 2), front="arco"); torreon((FX + .1, 9.6 - .5), -90, 4.1, t_, 3.25, ROSADO, CREMA, (0, 1, 7, 6), 1.55, BARRO)
edificio((FX, 1.2), -90, 7.4, 8, 6, AZUL, tienda=(5, hx("#6d4420"), MIEL), corrido={1, 3, 5}, techo="agua", acento=CORAL, corn="simple", sillares=False, laterales=3, atico=1, postigos=0, bandera=0)
edificio((FX, -6.2), -90, 8.0, 8, 3, LADR, "ladrillo", tienda=(1, hx("#8c4030"), CORAL), balc={(0, 1), (2, 1)}, techo="cartel", acento=PETROL, corn="dentada", front="recto", laterales=(99, 1))
edificio((FX, -14.2), -90, 10.0, 8, 2, OCRE, balc={(1, 0), (2, 0)}, techo="tejado", acento=VDE, postigos=2)
# oeste (mira a +X)
edificio((-FX, -9.6), 90, 9.0, 8, 2, ROSADO, tienda=(3, hx("#38604c"), hx("#4c8a66")), balc={(1, 1), (2, 1)}, techo="jardin", acento=PETROL, laterales=(0, 99), front="arco")
edificio((-FX, -.6), 90, 7.2, 8, 3, LADR, "ladrillo", tienda=(4, MAR, hx("#41588f")), mira=(1,), techo="mansarda", acento=PETROL, corn="dentada", laterales=2)
edificio((-FX, 6.6), 90, 8.4, 8, 1, HUESO, tienda=(2, VINO, CORAL), balc={(1, 0), (2, 0)}, techo="tejado", acento=CORAL, postigos=1)
edificio((-FX, 15.0), 90, 9.2, 8, 3, SALV, corrido={1}, techo="caseta", acento=CORAL, corn="simple", laterales=1, front="recto")
# sur (mira a +Y)
edificio((FX, -FY), 180, 8.6, 7, 3, TERRA, balc={(1, 1), (2, 1)}, techo="mansarda", acento=hx("#f0d9a8"), front="tri")
edificio((17.4, -FY), 180, 8.2, 7, 2, HUESO, tienda=(5, hx("#6d4420"), MIEL), balc={(0, 0), (3, 0)}, techo="agua", acento=PETROL, laterales=1, vanos=4)
edificio((9.2, -FY), 180, 7.4, 7, 3, AZUL, tienda=(0, hx("#1f4b56"), PETROL), mira=(1,), techo="mansarda", acento=MAR, front="recto", laterales=2)
edificio((1.8, -FY), 180, 8.0, 7, 1, LADR, "ladrillo", tienda=(3, hx("#38604c"), hx("#4c8a66")), techo="jardin", acento=VDE, corn="dentada", front="arco")
edificio((-6.2, -FY), 180, 9.2, 7, 2, OCRE, balc={(1, 1), (2, 1)}, techo="cartel", acento=CORAL, laterales=1, front="tri")
edificio((-15.4, -FY), 180, 10.6, 7, 3, SALV, tienda=(1, hx("#8c4030"), CORAL), corrido={0}, techo="caseta", acento=VINO, corn="simple", laterales=1)
# calle del norte: primera pareja modelada; el resto son edificios de fondo instanciados
edificio((-6.4, 33.2), 90, 8.8, 6, 4, AZUL, techo="caseta", acento=PETROL, balc={(1, 1), (2, 2)}, front="recto"); edificio((6.4, 42.0), -90, 8.8, 6, 3, ROSADO, techo="mansarda", acento=CORAL, balc={(1, 0), (2, 1)})
# Torre del Reloj: remata la calle y se reconoce desde toda la plaza
def torre_reloj(x, y):
    M = Marco((x, y, H)); w = 6.4; c_, p_ = hx("#f1dfbd"), CREMA; F = lambda a, r: Marco(np.array([x, y, H]) + Marco((0, 0, 0), a).v * r - Marco((0, 0, 0), a).u * r, a)
    K = Marco((x - 5.5, y - 4.5, H)); hu = [(.9 + i * 3.5, 3.1 + i * 3.5, .02, 3.6) for i in range(3)]; caja(E, "revoque", Marco((x, y + .3, H)), (0, 0, 0), (11, 8.4, 6.2), c_, sin=("f",)); muro(E, K, 11, 0, 6.2, hu, "revoque", c_)
    for h in hu:
        ventana(E, K, *h, "revoque", c_, hx("#8a4a35"), .55); u_ = (h[0] + h[1]) / 2; q = [(1.35 * math.cos(t), 1.35 * math.sin(t)) for t in np.linspace(0, math.pi, 11)]
        E.cara("vidrio", [K(u_ + a * .82, .03, 3.6 + b * .82) for a, b in q], VID[0], [(.5 + a * .4, b * .4) for a, b in q])
        for (a, b), (c, d) in zip(q, q[1:]): cuad(E, "liso", [K(u_ + a, .12, 3.6 + b), K(u_ + c, .12, 3.6 + d), K(u_ + c * .82, .12, 3.6 + d * .82), K(u_ + a * .82, .12, 3.6 + b * .82)], hx("#d08a63"), K(u_, 9, 3.6)); cuad(E, "liso", [K(u_ + a, .12, 3.6 + b), K(u_ + c, .12, 3.6 + d), K(u_ + c, 0, 3.6 + d), K(u_ + a, 0, 3.6 + b)], hx("#b9704c"), K(u_ + a * 9, 0, 3.6 + b * 9 + .1))
    for u_ in (.45, 3.55 + .2, 7.05 + .2, 10.55): caja(E, "liso", K, (u_, .10, 0), (.5, .24, 5.9), p_, sin=("t",))
    caja(E, "liso", M, (0, 0, 6.2), (11.6, 9.6, .4), p_)
    for a in (0, 90, 180, 270):
        K = F(a, w / 2); hu = [(w / 2 - .55, w / 2 + .55, z, z + 2.6) for z in (8.2, 12.4, 16.6)]; muro(E, K, w, 6.2, 25.5, hu, "ladrillo", hx("#d08a63")); [ventana(E, K, *h, "ladrillo", c_, p_) for h in hu]; [fronton(K, w / 2, h[3], 1.1, p_, "arco") for h in hu]
        for u_ in (.35, w - .35): caja(E, "revoque", K, (u_, .10, 6.2), (.7, .24, 19.3), c_, sin=("t",))
        r = 1.95; cz = 22.6; D = [(math.cos(t), math.sin(t)) for t in np.linspace(0, 2 * math.pi, 24, endpoint=False)]; E.cara("liso", [K(w / 2 + (r + .28) * p, .14, cz + (r + .28) * q) for p, q in D], hx("#a8452f")); E.cara("liso", [K(w / 2 + r * p, .17, cz + r * q) for p, q in D], hx("#fff4dc"))
        for i in range(12): t = i * math.pi / 6; E.cara("liso", [K(w / 2 + (1.65 + a_) * math.cos(t) - b_ * math.sin(t), .19, cz + (1.65 + a_) * math.sin(t) + b_ * math.cos(t)) for a_, b_ in ((-.17, -.06), (.17, -.06), (.17, .06), (-.17, .06))], TINTA)
        for t, l, g in ((math.radians(90 - 135), 1.0, .10), (math.radians(90 - 180), 1.45, .07)): E.cara("liso", [K(w / 2 + a_ * math.cos(t) - b_ * math.sin(t), .21, cz + a_ * math.sin(t) + b_ * math.cos(t)) for a_, b_ in ((-.25, -g), (l, -g * .5), (l, g * .5), (-.25, g))], TINTA)      # las cuatro y media
    for z, k in ((25.5, 7.4), (25.9, 7.0)): caja(E, "liso", M, (0, 0, z), (k, k, .4), p_)
    for a in (-1, 1): [caja(E, "revoque", M, (a * 2.4, b * 2.4, 26.3), (.7, .7, 3.2), c_) for b in (-1, 1)]
    caja(E, "liso", M, (0, 0, 29.5), (6.4, 6.4, .4), p_); torno(E, "liso", M, (0, 0, 26.9), [(1.05, 0), (.85, .3), (.62, 1.2), (.3, 1.6)], 12, hx("#d9a441"))
    A = [M(a * 3.3, b * 3.3, 29.9) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]; T = M(0, 0, 37.5); [cuad(E, "teja", [A[i], A[(i + 1) % 4], T], hx("#4f8a8c"), T + (A[i] + A[(i + 1) % 4] - 2 * M(0, 0, 29.9)) * 4, np.array([(0, 0), (6.6, 0), (3.3, 8)]) / 1.6) for i in range(4)]; torno(E, "liso", M, (0, 0, 37.2), [(.06, 0), (.06, 1.0), (.26, 1.2), (.26, 1.4), (.03, 1.7), (0, 3.4)], 8, hx("#e2b04a"))
torre_reloj(0, 67)
for i, y in enumerate((27.5, 33.5, 40, 47)):      # banderines entre fachadas
    a, b = np.array([-6.2, y, 7.4]), np.array([6.2, y + .8, 7.2]); P = [a + (b - a) * t - np.array([0, 0, 1.0 * 4 * t * (1 - t)]) for t in np.linspace(0, 1, 17)]
    for p, q in zip(P, P[1:]): varilla(E, "liso", p, q, .012, TINTA, 3); m = (p + q) / 2; d = (q - p) * .36; c_ = [CORAL, CREMA, hx("#e5a94a"), PETROL][rng.integers(4)]; [E.cara("liso", ([m - d, m - [0, 0, .42], m + d])[::z], c_) for z in (1, -1)]

# =============================================================== PIEZAS REPETIDAS (prototipos en el origen + posiciones)
PROTO = {}                   # nombre -> dict(L=Lote, h=altura, r=radio, lod=distancia)
def pieza(nombre, fn, h, r, lod=0):
    """Modela la pieza en el origen; con lod > 0 crea también la versión ligera "<nombre>_l"."""
    for suf, det in (("", 1.),) + ((("_l", .4),) if lod else ()): L = Lote(); fn(L, det, nombre + suf); PROTO[nombre + suf] = dict(L=L, h=h, r=r, lod=lod)
def f_farola(L, det, k):
    M, c_, n = W0, hx("#2f4a55"), 10 if det == 1 else 5; torno(L, "liso", M, (0, 0, 0), [(.24, 0), (.24, .10), (.17, .16), (.15, .55), (.10, .64), (.065, .72), (.052, 3.5), (.085, 3.55), (.085, 3.62), (.045, 3.68), (.040, 4.0)] if det == 1 else [(.24, 0), (.15, .55), (.06, .72), (.05, 4.0)], n, c_)
    for s in (-1, 1):
        P = [M(s * t * .72, 0, 3.75 + .32 * math.sin(t * 2.7)) for t in np.linspace(0, 1, 7 if det == 1 else 4)]; [varilla(L, "liso", p, q, .026, c_, 5 if det == 1 else 3) for p, q in zip(P, P[1:])]; b = P[-1]; K = Marco((b[0], b[1], b[2] - .56)); m = 8 if det == 1 else 5
        torno(L, "liso", K, (0, 0, .42), [(.20, 0), (.17, .05), (.05, .14), (.02, .22)], m, c_); torno(L, "farol", K, (0, 0, 0), [(.07, 0), (.15, .08), (.17, .42)], m, hx("#fff0c9"), False); torno(L, "liso", K, (0, 0, -.03), [(.03, -.03), (.08, .03)], m, c_)
def f_banco(L, det, k):
    M, m = W0, hx("#b06b40")
    for s in (-.78, .78): caja(L, "liso", M, (s, 0, 0), (.09, .50, .40), HIERRO, .015); caja(L, "liso", M, (s, -.27, .40), (.07, .07, .50), HIERRO)
    for i in range(4): caja(L, "liso", M, (0, .19 - i * .125, .40), (2.0, .105, .05), var(m, .1), .012)
    for i in range(3): caja(L, "liso", M, (0, -.24 - i * .015, .53 + i * .135), (2.0, .045, .11), var(m, .1), .010)
def f_papelera(L, det, k):
    torno(L, "liso", W0, (0, 0, 0), [(.19, 0), (.21, .06), (.25, .78), (.29, .79), (.29, .86), (.21, .86), (.19, .6), (0, .58)], 12, PETROL, False)
    for i in range(12): a = i * math.pi / 6 + .26; varilla(L, "liso", (.222 * math.cos(a), .222 * math.sin(a), .10), (.262 * math.cos(a), .262 * math.sin(a), .74), .012, PETROL * .72, 3)
    for z in (.30, .62): torno(L, "liso", W0, (0, 0, z), [(.21 + z * .06 + .012, 0), (.21 + z * .06 + .015, .05)], 12, CREMA, False)
    for s in (-1, 1): varilla(L, "liso", (s * .25, 0, .84), (s * .25, 0, 1.0), .016, HIERRO, 4)
    torno(L, "liso", W0, (0, 0, .98), [(.31, 0), (.30, .04), (.18, .13), (0, .17)], 12, PETROL * .85, False); torno(L, "liso", W0, (0, 0, .979), [(0, 0), (.31, .001)], 12, PETROL * .5, False)
def f_bolardo(L, det, k): torno(L, "liso", W0, (0, 0, 0), [(.11, 0), (.11, .06), (.075, .1), (.07, .72), (.10, .76), (.10, .84), (.05, .92)], 8, hx("#2f4a55")); torno(L, "liso", W0, (0, 0, .58), [(.080, 0), (.080, .09)], 8, CREMA, False)
def f_maceta(L, det, k):
    r = .26; torno(L, "liso", W0, (0, 0, 0), [(r * .72, 0), (r * .98, r * 1.5), (r * 1.10, r * 1.5), (r * 1.10, r * 1.8), (r * .92, r * 1.8), (r * .9, r * 1.6)], 10, hx("#c4683f"), True); masa(k, [0, 0, r * 2.5], r * 1.45, 18, r * 2.3, [hx("#ffffff"), hx("#e6f2dc")], 0, .9)
def f_valla(L, det, k):      # valla de obra: explica por qué la calle no sigue
    for s in (-1, 1): caja(L, "liso", W0, (s * .95, 0, 0), (.08, .62, .07), HIERRO); caja(L, "liso", W0, (s * .95, 0, .07), (.08, .08, 1.0), HIERRO)
    for z in (.42, .80):
        for i in range(6): caja(L, "liso", W0, (-.90 + (i + .5) * .30, 0, z), (.30, .06, .22), CORAL if i % 2 else CREMA, sin=("d", "i") if 0 < i < 5 else ())
    torno(L, "farol", W0, (-.95, 0, 1.08), [(.07, 0), (.09, .06), (.07, .16), (0, .19)], 8, hx("#ffc861"), False)
def f_alcorque(L, det, k):   # marco y rejilla al pie de los árboles de acera
    for i in range(4): M = Marco((0, 0, 0), i * 90); caja(L, "liso", M, (0, .62, -.02), (1.34, .10, .045), HIERRO, sin=("b",))
    L.cara("liso", [(-.6, -.6, .012), (.6, -.6, .012), (.6, .6, .012), (-.6, .6, .012)], hx("#6b4a3a"))
    for i in range(7): x = -.48 + i * .16; [caja(L, "liso", W0, (x, s * .38, .0), (.07, .44, .03), hx("#59636c"), sin=("b",)) for s in (-1, 1)]
TRONCO = hx("#7d5b48")
def f_jardinera(L, det, k):
    R = 1.55; torno(L, "liso", W0, (0, 0, 0), [(R, 0), (R, .40), (R + .10, .42), (R + .10, .52), (R - .30, .52), (R - .30, .40)], 24, hx("#ddd0bb"), False); L.cara("liso", [(R - .29) * np.array([math.cos(a), math.sin(a), 0]) + [0, 0, .42] for a in np.linspace(0, 2 * math.pi, 24, endpoint=False)], hx("#6b4a3a"))
    for f in range(2):       # hiladas de ladrillo modeladas a trabajunta
        for i in range(30): a = (i + .5 * f) * 12; q = Marco((0, 0, 0), a); caja(L, "liso", Marco(q.v * (R - .01), a), (0, 0, .05 + f * .165), (.30, .06, .145), var(hx("#c9775a"), .12), sin=("t", "b"))
    for _ in range(int(46 * (.5 + .5 * det))): a, q = rng.uniform(0, 6.28), rng.uniform(.35, 1.18); d = rng.normal(size=3) * [1, 1, 0]; tarjeta(k, np.array([q * math.cos(a), q * math.sin(a), .61]), np.array([0, 0, 1.]), rng.uniform(.38, .55), VERDE[rng.integers(4)] * rng.uniform(.9, 1.15), 2, d, 0, .8)
    for i in range(16): a, q = rng.uniform(0, 6.28), rng.uniform(.7, 1.2); masa(k, [q * math.cos(a), q * math.sin(a), .68], .13, 3, .30, [[hx("#f2c25a"), hx("#fff1d0")], ROSA[:2], [hx("#f6f0ff"), hx("#c7aeea")]][i % 3], 1)
def f_arbol(h, r, cols, celda, seed, forma="copa"):
    """Árbol sin jardinera: tronco ramificado y copa de tarjetas. La versión ligera usa menos tarjetas, más grandes."""
    def fn(L, det, k):
        global rng; g = rng; rng = np.random.default_rng(seed); z0 = -.08; nl = 8 if det == 1 else 5
        def tramo(p0, p1, r0, r1):
            T_ = (p1 - p0) / np.linalg.norm(p1 - p0); S_ = np.cross(T_, [.3, .9, .1]); S_ /= np.linalg.norm(S_); B_ = np.cross(S_, T_)
            for i in range(nl):
                a, b = 2 * math.pi * i / nl, 2 * math.pi * (i + 1) / nl; da, db = math.cos(a) * S_ + math.sin(a) * B_, math.cos(b) * S_ + math.sin(b) * B_; c0, c1 = [TRONCO * (1.06 - .42 * min(1, max(0, p[2] / (h * .75)))) * (1 + .05 * math.sin(i * 2.4)) for p in (p0, p1)]; L.cara("liso", [p0 + db * r0, p0 + da * r0, p1 + da * r1, p1 + db * r1], [c0, c0, c1, c1], None, [db, da, da, db])
        def rama(p, d, L_, ra):
            P = [np.array(p, float)]; d = np.array(d, float); n = 5
            for i in range(n): d = d + rng.normal(size=3) * .10 + [0, 0, .05]; d /= np.linalg.norm(d); P.append(P[-1] + d * L_ / n)
            for i in range(n): tramo(P[i], P[i + 1], ra * (1 - .55 * i / n), ra * (1 - .55 * (i + 1) / n))
            return P
        P = rama((0, 0, z0), (rng.uniform(-.12, .12), rng.uniform(-.12, .12), 1), h * .46, .23 * r / 2.3); top = P[-1]; tramo(np.array([0, 0, z0]), P[1], .34 * r / 2.3, .20 * r / 2.3); C = []
        for i in range(6): a = i * 1.047 + rng.uniform(-.3, .3); C.append(rama(P[3 + i % 3], (math.cos(a) * .85, math.sin(a) * .85, .75), r * rng.uniform(.75, 1.05), .11 * r / 2.3)[-1])
        C.append(top + [0, 0, r * .85]); q_, tm = (34, 1.) if det == 1 else (13, 1.55)
        for c_ in C: q = r * rng.uniform(.42, .56); masa(k, c_ + np.array([0, 0, q * .3]), q, q_, q * 1.12 * tm, cols, celda, .72)
        masa(k, np.mean(C, 0), r * .75, q_, r * .55 * tm, [c_ * .82 for c_ in cols], celda, .6); rng = g
    return fn
def f_cipres(L, det, k):
    torno(L, "liso", W0, (0, 0, -.05), [(.13, 0), (.09, .9)], 6, TRONCO); n = 90 if det == 1 else 36
    for i in range(n): t = (i + .5) / n; z = .55 + 4.3 * t; rr = .62 * math.sin(math.pi * min(1, t * .86 + .14)) ** .8 * (1.05 - .55 * t); a = i * 2.399; d = np.array([math.cos(a), math.sin(a), .35]); tarjeta(k, np.array([rr * math.cos(a) * .72, rr * math.sin(a) * .72, z]), d, (.78 if det == 1 else 1.25) * (1.1 - .45 * t), [hx("#3f7f56"), hx("#4c8f58"), hx("#5a9c5c")][i % 3] * rng.uniform(.9, 1.1), 0, d + rng.normal(size=3) * .25, rng.uniform(0, 6.28), .55 + .45 * rng.random())
pieza("farola", f_farola, 4.2, 1.0, 20); pieza("banco", f_banco, 1., 1.1); pieza("papelera", f_papelera, 1.3, .4); pieza("bolardo", f_bolardo, .95, .2); pieza("maceta", f_maceta, 1.1, .5); pieza("valla", f_valla, 1.3, 1.1); pieza("alcorque", f_alcorque, .1, .9); pieza("jardinera", f_jardinera, 1., 1.7)
pieza("arbol", f_arbol(5.7, 2.55, VERDE, 0, 22), 6.6, 3.6, 17); pieza("jacaranda", f_arbol(6.1, 2.65, LILA, 1, 21), 7.0, 3.8, 17); pieza("cipres", f_cipres, 5., 1., 17)
# ----- edificios de fondo: fachada simplificada, se repiten con distinto tono
def f_fondo(W, D_, pisos, col, techo):
    def fn(L, det, k):
        global E; g, E = E, L; M = Marco((0, 0, 0)); h = 4 + pisos * 3.25; m = CREMA; n = round(W / 2.4)
        caras = ((M, W, n), (Marco(M(0, -D_, 0), -90), D_, 2), (Marco(M(W, 0, 0), 90), D_, 2))
        for K, w, nn in caras:
            [L.cara("liso", [K(0, 0, a), K(w, 0, a), K(w, 0, b), K(0, 0, b)], [q * col for q in (.86, .86, 1., 1.)]) for a, b in ((0, h),)]
            for p in range(pisos + 1):
                z = 0 if p == 0 else 4 + (p - 1) * 3.25
                for i in range(nn): u = (i + .5) * w / nn; a, b = (z + .9, z + 2.6) if p else (.5, 2.9); f_ = .58 if p else .85; caja(L, "liso", K, (u, .03, a - .09), (2 * f_ + .2, .06, b - a + .18), m, sin=("t", "s")); L.cara("vidrio", [K(u - f_, .07, a), K(u + f_, .07, a), K(u + f_, .07, b), K(u - f_, .07, b)], VID[(i + p) % 3], [(0, 0), (1, 0), (1, 1), (0, 1)]); caja(L, "liso", K, (u, .08, a), (.05, .03, b - a), m, sin=("t", "s", "b")); caja(L, "liso", K, (u, .13, a - .12), (2 * f_ + .3, .26, .09), m * .95, sin=("t",))
                if p: caja(L, "liso", K, (w / 2, .05, z - .1), (w, .12, .16), m * .92, sin=("t",))
            caja(L, "liso", K, (w / 2, .14, h - .3), (w + .3, .34, .34), m, sin=("t",))
        if techo == "plano": [caja(L, "liso", M, (W / 2, v, h), (W, .24, .7), col * .95) for v in (-.12, -D_ + .12)]; [caja(L, "liso", M, (u, -D_ / 2, h), (.24, D_, .7), col * .95) for u in (.12, W - .12)]; L.cara("liso", [M(0, 0, h + .1), M(W, 0, h + .1), M(W, -D_, h + .1), M(0, -D_, h + .1)], hx("#a59a92")); caja(L, "liso", M, (W * .3, -D_ * .5, h), (2.4, 2.2, 2.2), col * .9)
        else: tejado(M, W, D_, h + .05, BARRO if techo == "teja" else PIZARRA, 2.6); 
        for q in ("teja", "ladrillo", "revoque", "madera"):      # un único material: menos llamadas de dibujo
            if q in L.m: S, d = L.m.pop(q), L.m["liso"]; b = len(d["V"]); d["F"] += [tuple(i + b for i in f) for f in S["F"]]; [d[c].extend(S[c]) for c in ("V", "UV", "C", "N")]
        E = g
    return fn
BLANCO = hx("#f6f1e6")
pieza("fondo_a", f_fondo(9.0, 8, 4, BLANCO, "plano"), 17.7, 11); pieza("fondo_b", f_fondo(8.0, 8, 2, BLANCO, "teja"), 13.2, 9.5); pieza("fondo_c", f_fondo(9.6, 8, 5, BLANCO, "pizarra"), 23, 13)
def fila(x, y, ang, tipos, sep=0.):          # hilera de edificios de fondo pegados unos a otros
    d = Marco((0, 0, 0), ang).u; an = dict(a=9.0, b=8.0, c=9.6); p = np.array([x, y, H])
    for i, (t, c_) in enumerate(tipos): PON("fondo_" + t, p, ang, 1, c_); p = p + d * (an[t] + sep)
# tonos: 0 blanco, 1 ocre, 2 rosado, 3 azul, 4 salvia, 5 terracota, 6 hueso
fila(28.4, FY, 0, (("b", 1), ("c", 3), ("a", 6), ("b", 5))); fila(34.0 + 25.6, 9.6, 180, (("b", 4), ("a", 2), ("b", 1))); fila(LEJ, 27.0, -90, (("a", 5), ("c", 6)))
fila(-FX, -FY, 180, (("a", 3), ("b", 6), ("c", 2), ("a", 1))); fila(-34.0 - 25.6, -9.6, 0, (("b", 5), ("a", 4), ("b", 2))); fila(-LEJ, -27.0, 90, (("a", 1), ("c", 4)))
fila(-6.4, 42.0, 90, (("b", 1), ("a", 5))); fila(6.4, 42.0 + 17.0, -90, (("a", 3), ("b", 6)))
# segunda línea: asoma por encima de los edificios bajos
for x, y, a, t, c_ in ((-14, 43, 0, "c", 3), (-30, 44, 0, "a", 2), (18, 44, 0, "c", 6), (44, 0, -90, "a", 4), (45, -14, -90, "c", 2), (-46, 2, 90, "c", 1), (-45, 16, 90, "a", 6), (8, -40, 180, "c", 5), (-6, -41, 180, "a", 3), (24, -40, 180, "a", 1), (-22, -40, 180, "c", 4)): PON("fondo_" + t, (x, y, 0), a, 1.0, c_)
# ----- horizonte: cinco torres con remates distintos que la bruma vuelve silueta
def f_torre(cuerpos, remate):
    def fn(L, det, k):
        z = 0
        for w, d, h in cuerpos: caja(L, "lejos", W0, (0, 0, z), (w, d, h), BLANCO, sin=("b",)); z += h; caja(L, "lejos", W0, (0, 0, z), (w + .7, d + .7, .9), hx("#fffaf0"), sin=()); z += .5
        w = cuerpos[-1][0]
        if remate == "aguja": torno(L, "lejos", W0, (0, 0, z), [(w * .5, 0), (w * .3, 4), (.5, 8), (.25, 8.1), (.2, 17)], 8, BLANCO)
        elif remate == "cupula": torno(L, "lejos", W0, (0, 0, z), [(w * .42, 0), (w * .42, 1.6), (w * .38, 3.2), (w * .22, 4.8), (.3, 5.5), (.2, 9)], 12, BLANCO)
        elif remate == "sesgo": P = [np.array([a * w / 2, b * cuerpos[-1][1] / 2, z + (6 if a > 0 else 0)]) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]; Q = [np.array([p[0], p[1], z]) for p in P]; o = np.array([0, 0, z]); [cuad(L, "lejos", c_, BLANCO, o + n) for c_, n in ((P, np.array([-9, 0, 40])), ([Q[1], Q[2], P[2], P[1]], np.array([40, 0, 0])), ([Q[0], Q[1], P[1]], np.array([0, -40, 0])), ([Q[3], Q[2], P[2]], np.array([0, 40, 0])))]
        elif remate == "tanque": torno(L, "lejos", W0, (w * .2, 0, z), [(1.7, 1.2), (1.7, 4.2), (0, 5.6)], 8, BLANCO); caja(L, "lejos", W0, (-w * .22, 0, z), (w * .3, w * .3, 3), BLANCO)
        else: [caja(L, "lejos", W0, (0, 0, z + i * 1.5), (w * q, w * q, 1.5), BLANCO, sin=("b",)) for i, q in enumerate((.7, .45))]; caja(L, "lejos", W0, (w * .1, 0, z + 3), (.4, .4, 9), BLANCO)
    return fn
TORRES = (("torre_a", ((13, 12, 24),), "tanque", 31, 18), ("torre_b", ((15, 13, 20), (10, 9, 13)), "antena", 47, 26), ("torre_c", ((12, 12, 30), (9, 9, 9), (6, 6, 6)), "aguja", 64, 34), ("torre_d", ((14, 11, 30),), "sesgo", 37, 21), ("torre_e", ((16, 14, 16), (9, 9, 6)), "cupula", 32, 19))
for n_, c_, r_, h_, ra in TORRES: pieza(n_, f_torre(c_, r_), h_, ra)
g = rng; rng = np.random.default_rng(12); i = 0
for R0, m in ((74, 26), (102, 24), (136, 22)):   # tres anillos: cada uno más alto y más pálido
    for q in range(m):
        a = 2 * math.pi * (q + .5 * (m % 4 == 0) + rng.uniform(-.22, .22)) / m; R = R0 + rng.uniform(-9, 9); x, y = R * math.sin(a), R * math.cos(a); i += 1
        if abs(x) < 13 and y > 0: continue
        PON(["torre_a", "torre_e", "torre_b", "torre_d", "torre_a", "torre_c", "torre_e", "torre_b"][int(rng.integers(8))], (x, y, 0), [0, 0, 90, 12, -15][int(rng.integers(5))], rng.uniform(.80, 1.12), int(rng.integers(0, 7)))
rng = g

# =============================================================== COLOCACIÓN DEL MOBILIARIO
def farola(x, y, ang=0): PON("farola", (x, y, H), ang); COL["circulos"].append([x, y, .28])
for x, y in ((-6.8, 11.4), (6.8, 11.4), (-6.8, -11.4), (6.8, -11.4), (-14.2, 0), (14.2, 0)): farola(x, y, 90 if abs(x) > 10 else 0)
for x, y, a in ((-9.5, 21.0, 0), (9.5, 21.0, 0), (-20.5, 21.0, 0), (20.5, 21.0, 0), (9.5, -21.0, 0), (-9.5, -21.0, 0), (20.0, -21.0, 0), (-20.0, -21.0, 0), (23.1, 4.6, 90), (23.1, -9.2, 90), (-23.1, 4.6, 90), (-23.1, -6.4, 90), (-5.3, 31, 90), (5.3, 38, 90), (-5.3, 46, 90), (34, 21.0, 0), (46, 21.0, 0), (40, 12.2, 0), (-34, -21.0, 0), (-46, -21.0, 0), (-40, -12.2, 0)): farola(x, y, a)
def banco(x, y, ang):
    PON("banco", (x, y, H), ang); r = math.radians(ang); c_, s_ = abs(math.cos(r)), abs(math.sin(r)); COL["cajas"].append([x - c_ - .3 * s_, y - .3 * c_ - s_, x + c_ + .3 * s_, y + .3 * c_ + s_])
for x, y, a in ((-8.8, 10.6, 0), (8.8, 10.6, 0), (-8.8, -10.6, 180), (8.8, -10.6, 180), (-12.9, 5.6, 90), (12.9, -5.6, -90), (-23.6, 11.6, 90), (23.6, -11.8, -90)): banco(x, y, a)
def papelera(x, y): PON("papelera", (x, y, H), rng.uniform(0, 90)); COL["circulos"].append([x, y, .3])
for x, y in ((-10.9, 10.7), (10.9, -10.7), (10.9, 10.7), (-10.9, -10.7), (-12.9, 3.9), (15.0, 5.6), (-13.0, 21.0), (13.0, 21.0), (23.1, -4.6), (-23.1, 9.6), (13.0, -21.0), (-5.2, -21.0)): papelera(x, y)
def bolardo(x, y): PON("bolardo", (x, y, H)); COL["circulos"].append([x, y, .14])
for x in (-5.2, -4.4, 4.4, 5.2, -11.5, 11.5): [bolardo(x, s * 12.5) for s in (-1, 1)]
for y in (-4.6, -3.8, 3.8, 4.6): [bolardo(s * 15.0, y) for s in (-1, 1)]
for x, y, t, e, tono in ((-8.8, 6.0, "jacaranda", 1, 0), (8.8, 6.0, "arbol", 1, 0), (8.8, -6.0, "jacaranda", .97, 7), (-8.8, -6.0, "arbol", 1.03, 8)): PON("jardinera", (x, y, H), 40 * x); PON(t, (x, y, H + .42), 25 * y + 7 * x, e, tono); COL["circulos"].append([x, y, 1.65])
def arbol_acera(x, y, t="arbol", e=.72, tono=0): PON("alcorque", (x, y, H)); PON(t, (x, y, H), x * 31 + y * 17, e, tono); COL["circulos"].append([x, y, .26])
for x, y, t, e, tono in ((-15.2, 21.2, "arbol", .70, 8), (15.8, 21.2, "arbol", .74, 0), (23.2, 0.6 + 6.4, "jacaranda", .66, 0), (23.2, -7.2, "arbol", .72, 8), (23.2, -15.2, "arbol", .74, 0), (-23.2, 7.0, "arbol", .72, 0), (-23.2, 14.6, "jacaranda", .68, 7), (-15.0, -21.2, "arbol", .72, 0), (4.8 + 10.8, -21.2, "jacaranda", .66, 0),
    (-5.4, 36, "arbol", .60, 0), (5.4, 31, "jacaranda", .58, 7), (5.4, 45, "arbol", .60, 8), (30, 21.2, "arbol", .7, 0), (41, 21.2, "arbol", .66, 8), (34, 12.0, "jacaranda", .64, 0), (-30, -21.2, "arbol", .7, 0), (-41, -21.2, "jacaranda", .66, 0), (-34, -12.0, "arbol", .64, 8)): arbol_acera(x, y, t, e, tono)
for x, y in ((-3.0, -23.0), (3.6, -23.0), (-24.9, -1.2), (24.9, 1.6)): PON("cipres", (x, y, H), x * 9, .62); PON("alcorque", (x, y, H), 0, .62); COL["circulos"].append([x, y, .3])
for i in range(3): PON("valla", (-2.7 + i * 2.7, 24.6, 0), 4 * (i - 1)); PON("valla", (27.2, 13.9 + i * 2.6, 0), 90 + 5 * (i - 1)); PON("valla", (-27.2, -19.2 + i * 2.6, 0), 90 - 4 * (i - 1))
def buzon(x, y, a): M = Marco((x, y, H), a); caja(G, "liso", M, (0, 0, 0), (.5, .42, 1.05), CORAL, .05); caja(G, "liso", M, (0, .215, .78), (.32, .01, .05), TINTA); COL["circulos"].append([x, y, .36])
buzon(-14.4, 12.2, 90)
def kiosco(x, y, a):
    M = Marco((x, y, H), a); caja(G, "madera", M, (0, 0, 0), (3.0, 1.9, 1.05), hx("#2b6a75"), .03); caja(G, "liso", M, (0, .06, 1.05), (3.2, 2.1, .08), CREMA, .02); caja(G, "madera", M, (0, -.88, 1.1), (3.0, .12, 1.5), hx("#235864"))
    for s in (-1, 1): caja(G, "liso", M, (s * 1.42, .86, 1.1), (.09, .09, 1.5), CREMA); caja(G, "madera", M, (s * 1.44, -.3, 1.1), (.08, 1.1, 1.5), hx("#235864"))
    n = 9; w = 3.7 / n
    for i in range(n):
        u, c_ = -1.85 + i * w, CORAL if i % 2 == 0 else CREMA
        for z in (1, -1): G.cara("liso", [M(u, 1.55, 2.45), M(u + w, 1.55, 2.45), M(u + w, 0, 3.15), M(u, 0, 3.15)][::z], c_ if z > 0 else c_ * .6); G.cara("liso", [M(u, 0, 3.15), M(u + w, 0, 3.15), M(u + w, -1.3, 2.55), M(u, -1.3, 2.55)][::z], c_ if z > 0 else c_ * .6); G.cara("liso", [M(u, 1.55, 2.27), M(u + w / 2, 1.55, 2.19), M(u + w, 1.55, 2.27), M(u + w, 1.55, 2.45), M(u, 1.55, 2.45)][::z], c_ if z > 0 else c_ * .6)
    for i in range(4): x0 = i * .25; u = -1.15 + i * .77; G.cara("letreros", [M(u - .3, .96, .28), M(u + .3, .96, .28), M(u + .3, .96, .92), M(u - .3, .96, .92)], (1, 1, 1), [(x0 + .005, .005), (x0 + .245, .005), (x0 + .245, .245), (x0 + .005, .245)])
    for i in range(9): caja(G, "liso", M, (-1.2 + i * .3, .4 + .2 * (i % 2), 1.13), (.20, .24, rng.uniform(.10, .30)), var([CORAL, CREMA, hx("#e0a64c"), PETROL][i % 4], .1), .015)
    r = math.radians(a); c_, s_ = abs(math.cos(r)), abs(math.sin(r)); COL["cajas"].append([x - 1.5 * c_ - s_, y - c_ - 1.5 * s_, x + 1.5 * c_ + s_, y + c_ + 1.5 * s_])
kiosco(-13.2, -8.4, 90)
for x, y in ((13.2, 9.2), (13.0, 2.9)):      # mesas del café
    M = Marco((x, y, H)); torno(G, "liso", M, (0, 0, 0), [(.24, 0), (.24, .03), (.03, .05), (.03, .70), (.42, .71), (.42, .75)], 14, CREMA); varilla(G, "liso", M(0, 0, .7), M(0, 0, 2.35), .022, CREMA); COL["circulos"].append([x, y, .5])
    for i in range(8):
        a, b = i * math.pi / 4, (i + 1) * math.pi / 4; q = lambda t, r_, z: M(r_ * math.cos(t), -r_ * math.sin(t), z); c_ = CORAL if i % 2 else CREMA; [G.cara("liso", [q(a, 1.35, 2.1), q(b, 1.35, 2.1), q(0, 0, 2.62)][::z], c_ if z > 0 else c_ * .62) for z in (1, -1)]; [G.cara("liso", [q(a, 1.35, 1.94), q(b, 1.35, 1.94), q(b, 1.35, 2.1), q(a, 1.35, 2.1)][::z], c_ if z > 0 else c_ * .62) for z in (1, -1)]
    for s in (-1, 1): caja(G, "madera", M, (s * .85, 0, .42), (.42, .42, .05), hx("#a4653f"), .01); caja(G, "madera", M, (s * 1.04, 0, .47), (.05, .42, .42), hx("#a4653f"), .01); [caja(G, "liso", M, (s * .85 + a, b, 0), (.035, .035, .42), HIERRO) for a in (-.17, .17) for b in (-.17, .17)]
# pétalos caídos
for x, y in ((-8.8, 6.0), (8.8, -6.0)):
    for _ in range(230):
        a, q = rng.uniform(0, 6.28), abs(rng.normal(0, 2.6)) + .4; p = np.array([x + q * math.cos(a), y + q * math.sin(a)]); 
        if 1.35 > q > 1.0 or abs(p[0]) > 15: continue
        z = H + (.014 if q > 1.7 else .54); t = rng.uniform(0, 6.28); r_ = rng.uniform(.035, .06); G.cara("liso", [(p[0] + r_ * math.cos(t + k) * (1 if k_ % 2 else .55), p[1] + r_ * math.sin(t + k) * (1 if k_ % 2 else .55), z) for k_, k in enumerate((0, 1.57, 3.14, 4.71))], LILA[rng.integers(4)])

# =============================================================== CONSTRUCCIÓN EN BLENDER
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; MATS = {}
ALB = {"adoquin": "adoquin", "acera": "acera", "asfalto": "asfalto", "ladrillo": "ladrillo", "revoque": "revoque", "mosaico": "mosaico", "letreros": "letreros", "hojas": "hojas", "teja": "teja"}
def imagen(n): return bpy.data.images.get(f"tex_{n}.png") or bpy.data.images.load(f"{AQUI}/datos/tex_{n}.png")
def material(n):
    if n in MATS: return MATS[n]
    m = bpy.data.materials.new(n); m.use_nodes = True; nt = m.node_tree; b = nt.nodes["Principled BSDF"]; b.inputs["Roughness"].default_value = 1
    if n in ALB:
        t = nt.nodes.new("ShaderNodeTexImage"); t.image = imagen(ALB[n]); nt.links.new(t.outputs[0], b.inputs["Base Color"])
        if n == "hojas": nt.links.new(t.outputs[1], b.inputs["Alpha"])
    MATS[n] = m; return m
def objeto(nombre, lote, mats=None):
    V, F, UV, C, N, MI, ms = [], [], [], [], [], [], []
    for k, L in lote.m.items():
        if mats and k not in mats: continue
        b = len(V); V += L["V"]; F += [tuple(i + b for i in f) for f in L["F"]]; UV += L["UV"]; C += L["C"]; N += L["N"]; MI += [len(ms)] * len(L["F"]); ms.append(k)
    me = bpy.data.meshes.new(nombre); me.from_pydata(V, [], F); u = me.uv_layers.new(name="UVMap"); li = [i for f in F for i in f]; u.data.foreach_set("uv", np.array(UV)[li].ravel()); a = me.color_attributes.new("Color", "FLOAT_COLOR", "POINT"); a.data.foreach_set("color", np.c_[np.array(C), np.ones(len(V))].ravel()); me.color_attributes.active_color = a; [me.materials.append(material(k)) for k in ms]; me.polygons.foreach_set("material_index", MI); me.update()
    fn = [p.normal.copy() for p in me.polygons]; NN = [None] * len(V)
    for f, q in zip(F, fn):
        for i in f: NN[i] = tuple(q) if N[i] is None else N[i]
    me.normals_split_custom_set_from_vertices(NN); o = bpy.data.objects.new(nombre, me); sc.collection.objects.link(o); return o
def objeto_tarjetas(nombre, L):
    V = np.array([p for t in L for p in t[0]]); F = [(4 * i, 4 * i + 1, 4 * i + 2, 4 * i + 3) for i in range(len(L))]; me = bpy.data.meshes.new(nombre); me.from_pydata(V.tolist(), [], F); me.uv_layers.new(name="UVMap").data.foreach_set("uv", np.array([q for t in L for q in t[1]]).ravel()); a = me.color_attributes.new("Color", "FLOAT_COLOR", "POINT"); a.data.foreach_set("color", np.array([(*np.clip(t[3], 0, 1), np.clip(t[4], 0, 1)) for t in L for _ in range(4)]).ravel()); me.color_attributes.active_color = a; me.materials.append(material("hojas")); me.normals_split_custom_set_from_vertices([tuple(np.array(t[2]) + 1e-5) for t in L for _ in range(4)]); o = bpy.data.objects.new(nombre, me); sc.collection.objects.link(o); return o
suelo = objeto("suelo", G); edif = objeto("edificios", E); hojas = objeto_tarjetas("hojas", TARJ["hojas"])
# prototipos: oclusión por vértice con trazado de rayos (incluye el suelo) multiplicada en el color
def ocluir(o, d=1.6, n=40):
    me = o.data; c0 = me.color_attributes["Color"]; V = [v.co.copy() for v in me.vertices]; F = [tuple(p.vertices) for p in me.polygons]; b = len(V); arb = BVHTree.FromPolygons(V + [Vector(p) for p in ((-9, -9, 0), (9, -9, 0), (9, 9, 0), (-9, 9, 0))], F + [(b, b + 1, b + 2, b + 3)]); r = np.random.default_rng(1); D = r.normal(size=(n, 3)); D /= np.linalg.norm(D, axis=1)[:, None]; N = [Vector((0, 0, 0)) for _ in V]
    for p in me.polygons:
        for i in p.vertices: N[i] += p.normal
    for i, v in enumerate(V):
        q = np.array(N[i].normalized()); k = 0.
        for w_ in D: w_ = w_ if w_ @ q > 0 else -w_; h = arb.ray_cast(v + Vector(q * .012), Vector(w_ + q * .3).normalized(), d); k += 0 if h[0] is None else 1 - h[3] / d
        c = c0.data[i].color; a = 1 - .62 * min(1, 1.5 * k / n); c0.data[i].color = (c[0] * a, c[1] * a, c[2] * (a * .85 + .15), 1)
PROTO_OBJ, VISTAS = [], {}
for k, P in PROTO.items():
    P["o"] = [objeto("p_" + k, P["L"])] + ([objeto_tarjetas("p_" + k + "_h", TARJ[k])] if k in TARJ else []); PROTO_OBJ += P["o"]
    if not k.startswith(("fondo", "torre", "arbol", "jacaranda", "cipres")): ocluir(P["o"][0])
    for o in P["o"]: o.hide_render = True
co = bpy.data.collections.new("instancias"); sc.collection.children.link(co); DUP = []
for k, l in INST.items():
    for x, y, z, rot, e, tono in l:
        for o in PROTO[k]["o"]: d = bpy.data.objects.new(o.name + "_i", o.data); co.objects.link(d); d.location = (x, y, z); d.rotation_euler = (0, 0, math.radians(rot)); d.scale = (e,) * 3; DUP.append((k, d))
bpy.context.view_layer.update()
# visibilidad del sol: opacos y follaje por separado (el follaje deja pasar algo de luz)
def arbol_rayos(objs):
    V, F = [], []
    for o in objs: b = len(V); m = o.matrix_world; V += [m @ v.co for v in o.data.vertices]; F += [tuple(i + b for i in p.vertices) for p in o.data.polygons]
    return BVHTree.FromPolygons(V, F)
TORRE = lambda k: k.startswith("torre"); arb = [arbol_rayos([suelo, edif]), arbol_rayos([d for k, d in DUP if k.startswith("fondo")])]; hb = arbol_rayos([hojas] + [d for k, d in DUP if d.data.name.endswith("_h")]); DIR = Vector(SOL)
def luz_en(p, follaje=True): p = Vector(p); return 0. if any(b.ray_cast(p, DIR, 90)[0] is not None for b in arb) else 1. if not follaje or hb.ray_cast(p, DIR, 90)[0] is None else .24
TONOS = [(1, 1, 1), OCRE, ROSADO, AZUL, SALV, TERRA, HUESO, (1.10, .98, 1.04), (.98, 1.06, .84)]; INST_JSON = {}
for k, l in INST.items():
    P = PROTO[k]; q = []
    for x, y, z, rot, e, tono in l:
        if k.startswith("torre"): a = b = 1.
        elif k.startswith("fondo"): M = Marco((x, y, z), rot); a = b = 1.      # su cara al sol se decide por orientación; la sombra ajena, abajo
        else:
            s_ = lambda zz, r_: float(np.mean([luz_en((x + r_ * math.cos(t), y + r_ * math.sin(t), z + zz), not (k in ("arbol", "jacaranda", "cipres"))) for t in np.arange(5) * 1.2566])); a, b = s_(.35 * min(P["h"], 2) * e + .05, .35), s_(P["h"] * .8 * e, .5)
        T_ = np.array(TONOS[tono]) if k != "maceta" else [hx("#6fa552"), hx("#ec8d98")][tono]; T_ = T_ * (.42 if k.startswith("torre") else .78) + (.58 if k.startswith("torre") else .22) if k.startswith(("torre", "fondo")) else T_; q.append([round(float(v), 3) for v in (x, z, -y, math.radians(rot), e, a, b, *T_)])
    INST_JSON[k] = dict(h=P["h"], r=P["r"], lod=P["lod"], l=q)
print("instancias", {k: len(v) for k, v in INST.items()}, sum(len(v) for v in INST.values()))
print("caras", {o.name: sum(len(p.vertices) - 2 for p in o.data.polygons) for o in sc.objects if not o.name.split(".")[0].endswith("_i")})
# UV de luz
def uv_luz(o, tam, peso=None):
    me = o.data; bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); bpy.context.view_layer.objects.active = o; me.uv_layers.new(name="Luz"); me.uv_layers.active = me.uv_layers["Luz"]; me.uv_layers["UVMap"].active_render = True
    bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.mesh.remove_doubles(threshold=1e-6) if False else None; bpy.ops.uv.smart_project(angle_limit=math.radians(40), island_margin=0, scale_to_bounds=False); bpy.ops.object.mode_set(mode="OBJECT"); bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.uv.select_all(action="SELECT"); bpy.ops.uv.average_islands_scale(); bpy.ops.uv.pack_islands(margin=1.6 / tam, margin_method="FRACTION", rotate=True, scale=True, shape_method="AABB"); bpy.ops.object.mode_set(mode="OBJECT")
def fusionar_suelos(o):
    """Las losas contiguas comparten borde: una sola isla de luz, sin costuras."""
    bm = bmesh.new(); bm.from_mesh(o.data); mi = {i for i, m in enumerate(o.data.materials) if m.name in ("adoquin", "acera", "asfalto", "mosaico")}; vs = [v for v in bm.verts if v.link_faces and all(f.material_index in mi for f in v.link_faces)]; bmesh.ops.remove_doubles(bm, verts=vs, dist=1e-5); bm.to_mesh(o.data); bm.free()
fusionar_suelos(suelo); TL = 1024 if RAPIDO else 2048
import time; t0 = time.time(); [uv_luz(o, TL) for o in (suelo, edif)]; print("uv luz", round(time.time() - t0, 1), "s")
sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.use_denoising = False; w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (1, 1, 1, 1)
su = bpy.data.lights.new("sol", "SUN"); su.energy = math.pi; su.angle = .006; so = bpy.data.objects.new("sol", su); sc.collection.objects.link(so); so.rotation_euler = Vector(SOL).to_track_quat("Z", "Y").to_euler()
bk = sc.render.bake; bk.margin = 6; bk.use_clear = True
def hornear(o, tipo, spp):
    im = bpy.data.images.new(f"{o.name}_{tipo}", TL, TL, float_buffer=True); im.colorspace_settings.name = "Non-Color"; NOD = []
    for m in o.data.materials: n = m.node_tree.nodes.new("ShaderNodeTexImage"); n.image = im; uvn = m.node_tree.nodes.new("ShaderNodeUVMap"); uvn.uv_map = "Luz"; m.node_tree.links.new(uvn.outputs[0], n.inputs[0]); m.node_tree.nodes.active = n; NOD += [(m, n), (m, uvn)]
    bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); bpy.context.view_layer.objects.active = o; sc.cycles.samples = spp; t = time.time()
    if tipo == "SOL": w.node_tree.nodes["Background"].inputs[1].default_value = 0; so.hide_render = False; bk.use_pass_direct, bk.use_pass_indirect, bk.use_pass_color = True, False, False; bpy.ops.object.bake(type="DIFFUSE")
    elif tipo == "REBOTE": w.node_tree.nodes["Background"].inputs[1].default_value = 0; so.hide_render = False; bk.use_pass_direct, bk.use_pass_indirect, bk.use_pass_color = False, True, False; sc.cycles.max_bounces = 3; bpy.ops.object.bake(type="DIFFUSE")
    else: so.hide_render = True; w.light_settings.distance = 6 if tipo == "AO" else .55; bpy.ops.object.bake(type="AO")
    a = np.zeros(TL * TL * 4, np.float32); im.pixels.foreach_get(a); a = a.reshape(TL, TL, 4)[::-1, :, 0]; [m.node_tree.nodes.remove(n) for m, n in NOD]; print(" ", o.name, tipo, round(time.time() - t, 1), "s", round(float(a.mean()), 3)); return a
from scipy.ndimage import gaussian_filter, median_filter; from PIL import Image; q = 1 if not RAPIDO else .4
for o in (suelo, edif):
    s_, a_, r_, k_ = hornear(o, "SOL", int(8 * q) + 2), hornear(o, "AO", int(40 * q)), hornear(o, "REBOTE", int(24 * q)), hornear(o, "CONTACTO", int(32 * q)); val = a_ > 0
    bl = lambda x, k: np.where(val, gaussian_filter(np.where(val, x, 0), k) / np.maximum(gaussian_filter(val.astype(np.float32), k), 1e-3), 0)
    a_, r_, k_ = bl(median_filter(a_, 3), .8), bl(median_filter(r_, 5), 1.6), bl(median_filter(k_, 3), .7); a_ = a_ * (.45 + .55 * k_)      # el contacto oscurece la oclusión justo donde un objeto toca el suelo
    Image.fromarray((np.clip(np.stack([s_, a_, r_ * 1.6], -1), 0, 1) * 255).astype(np.uint8)).save(f"{SAL}/luz_{o.name}.webp", quality=88, method=4)
# mapa de sol a la altura del héroe: le dice al personaje cuándo entra en la sombra
n, ny, esc, esy = 208, 208, 54.6, 54.6; mapa = np.zeros((ny, n))
for j in range(ny):
    for i in range(n):
        x, y = (i + .5) / n * esc - esc / 2, esy / 2 - (j + .5) / ny * esy; v = 0
        for z in (.7, 1.5): p = Vector((x, y, z)); v += .5 * luz_en(p)
        mapa[j, i] = v
Image.fromarray((gaussian_filter(mapa, .8) * 255).astype(np.uint8)).save(f"{SAL}/mapa_sol.png")
# =============================================================== OBJETOS ROMPIBLES
def nuevo(nombre, L): o = objeto(nombre, L); return o
def fragmentos(nombre, tam, n, col, mat, seed):
    """Fractura de Voronoi real: cada pedazo es un poliedro cerrado con la cara interior marcada."""
    r = np.random.default_rng(seed); P = r.uniform(-.5, .5, (n, 3)) * tam; out = []
    for i in range(n):
        bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1); [setattr(v, "co", Vector(np.array(v.co) * tam)) for v in bm.verts]; [setattr(f, "material_index", 0) for f in bm.faces]
        for j in range(n):
            if i == j: continue
            no = P[j] - P[i]; g = bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=Vector((P[i] + P[j]) / 2), plane_no=Vector(no), clear_outer=True); ed = [e for e in g["geom_cut"] if isinstance(e, bmesh.types.BMEdge)]
            if ed: [setattr(f, "material_index", 1) for f in bmesh.ops.contextual_create(bm, geom=ed)["faces"]]
        if len(bm.faces) < 4: bm.free(); continue
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces); c = np.mean([v.co[:] for v in bm.verts], 0); L = Lote()
        for f in bm.faces: V = np.array([v.co[:] for v in f.verts]) - c; cc = col if f.material_index == 0 else np.array(col) * .74; L.cara(mat, V, var(cc, .04))
        bm.free(); o = nuevo(f"{nombre}_{len(out)}", L); o.location = Vector(c); out.append(o)
    return out
HORM = hx("#b9b7b4"); L = Lote(); M0 = Marco((0, 0, 0)); caja(L, "revoque", M0, (0, 0, -.5), (1., 1., 1.), HORM, .05); [caja(L, "liso", M0, (0, s * .497, -.08), (.62, .01, .16), CORAL) for s in (-1, 1)]; [caja(L, "liso", M0, (s * .497, 0, -.08), (.01, .62, .16), CORAL) for s in (-1, 1)]; ob = [nuevo("bloque", L)]; ob += fragmentos("bloque_roto", np.array([1., 1., 1.]), 15, HORM, "revoque", 2)
L = Lote(); m = hx("#b57a47"); caja(L, "madera", M0, (0, 0, -.42), (.80, .80, .84), m * .82)
for s in (-1, 1):
    for z in (-.43, .30): caja(L, "madera", M0, (0, s * .41, z), (.90, .05, .13), var(m, .06), .012); caja(L, "madera", M0, (s * .41, 0, z), (.05, .80, .13), var(m, .06), .012)
    for u in (-1, 1): caja(L, "madera", M0, (u * .39, s * .41, -.30), (.12, .05, .60), var(m, .06), .012); caja(L, "madera", M0, (s * .41, u * .34, -.30), (.05, .12, .60), var(m, .06), .012)
ob.append(nuevo("caja", L)); ob += fragmentos("caja_rota", np.array([.84, .84, .84]), 12, m, "madera", 5)
L = Lote(); torno(L, "liso", M0, (0, 0, -.45), [(.27, 0), (.29, .02), (.29, .28), (.305, .30), (.29, .32), (.29, .58), (.305, .60), (.29, .62), (.29, .88), (.27, .90), (.25, .87)], 16, PETROL); torno(L, "liso", M0, (0, 0, -.08), [(.293, 0), (.293, .16)], 16, CREMA, False); ob.append(nuevo("barril", L))
L = Lote(); caja(L, "liso", M0, (0, 0, -.35), (.46, .46, .05), hx("#d9583d"), .015); torno(L, "liso", M0, (0, 0, -.30), [(.17, 0), (.135, .18)], 12, CORAL, False); torno(L, "liso", M0, (0, 0, -.12), [(.135, 0), (.095, .20)], 12, CREMA, False); torno(L, "liso", M0, (0, 0, .08), [(.095, 0), (.045, .26), (.03, .27)], 12, CORAL); ob.append(nuevo("cono", L))
L = Lote(); v, f = [], []; bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1); r = np.random.default_rng(8)
for v in bm.verts: v.co *= r.uniform(.72, 1.15); v.co.z *= .78
for f in bm.faces: L.cara("revoque", [v.co[:] for v in f.verts], hx("#b0aba8") * r.uniform(.92, 1.06))
bm.free(); ob.append(nuevo("escombro", L))
# =============================================================== EXPORTACIÓN
def exportar(ruta, objs):
    bpy.ops.object.select_all(action="DESELECT"); [o.select_set(True) for o in objs]; bpy.ops.export_scene.gltf(filepath=ruta, use_selection=True, export_format="GLB", export_image_format="NONE", export_materials="EXPORT", export_vertex_color="ACTIVE", export_all_vertex_colors=False, export_normals=True, export_yup=True, export_animations=False, export_apply=False, export_draco_mesh_compression_enable=False)
    print(os.path.basename(ruta), os.path.getsize(ruta) // 1024, "KB")
for o in (suelo, edif): o.data.uv_layers.active = o.data.uv_layers["UVMap"]
exportar(f"{SAL}/plaza.glb", [suelo, edif, hojas, *PROTO_OBJ]); exportar(f"{SAL}/objetos.glb", ob)
for n, t, ql in (("adoquin", 1024, 92), ("acera", 512, 92), ("asfalto", 512, 90), ("ladrillo", 512, 92), ("revoque", 512, 92), ("mosaico", 1024, 90), ("letreros", 1024, 86), ("teja", 512, 90), ("cielo", 0, 90)): im = Image.open(f"{AQUI}/datos/tex_{n}.png").convert("RGB"); im = im.resize((t, t), Image.LANCZOS) if t else im; im.save(f"{SAL}/{n}.webp", quality=ql, method=6)
Image.open(f"{AQUI}/datos/tex_hojas.png").save(f"{SAL}/hojas.webp", quality=84, method=6, exact=True)
json.dump(dict(sol=[round(float(SOL[0]), 4), round(float(SOL[2]), 4), round(float(-SOL[1]), 4)], suelo=H, limites=[-25.2, -23.4, 25.2, 23.4], mapa_sol=[esc, esy], calzadas=[[a, -d, b, -c] for a, b, c, d in CALZADAS], instancias=INST_JSON, cajas=[[round(float(v), 2) for v in (a, -d, c, -b)] for a, b, c, d in COL["cajas"]], circulos=[[round(float(x), 2), round(float(-y), 2), r] for x, y, r in COL["circulos"]],
    pruebas=[["bloque", 0, 6.6, 0], ["bloque", 1.02, 6.7, 0], ["bloque", .5, 6.62, 1], ["bloque", -3.4, 8.2, 0], ["caja", 4.0, 5.2, 0], ["caja", 4.9, 5.6, 0], ["caja", 4.4, 5.35, 1], ["barril", -4.4, 4.4, 0], ["barril", -5.0, 5.0, 0], ["cono", 2.6, 8.8, 0], ["cono", -1.8, 9.2, 0], ["caja", -5.4, -4.0, 0], ["bloque", 4.8, -4.8, 0], ["barril", 5.2, -2.6, 0]]), open(f"{SAL}/plaza.json", "w"))
sc.view_settings.view_transform = "Standard"; bpy.ops.wm.save_as_mainfile(filepath=f"{AQUI}/plaza.blend", compress=True); print("listo")
