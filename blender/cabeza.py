"""Cabeza del héroe: rostro con párpados, pestañas, cejas, boca y orejas modelados, y pelo por mechones.

El rostro es una sola malla de cuadriláteros con ranuras en ojos y boca. Cada expresión es una función
que mueve los bordes de esas ranuras sobre la superficie de la cara; la diferencia con la cara serena
se exporta como «shape key» (Blender) / «morph target» (GLB): parpadeo, enojo, dientes y grito.
Medidas en metros; el héroe mira a -Y y su izquierda es +X.
"""
import numpy as np
from malla import *

C0 = np.array([0, -.030, 1.70]); Z0 = 1.583
def adelante(z): return curva(z, [1.55, 1.583, 1.598, 1.625, 1.645, 1.668, 1.690, 1.712, 1.745, 1.79, 1.83], [.060, .0925, .0990, .0970, .0975, .0955, .0925, .0985, .097, .080, .045])
def ancho(z):    return curva(z, [1.55, 1.583, 1.592, 1.606, 1.630, 1.660, 1.690, 1.725, 1.77, 1.83], [.010, .0215, .0320, .0465, .0625, .0710, .0745, .0770, .072, .04])
def sdf_cabeza(p):
    x, y, z = np.abs(p[..., 0]), -(p[..., 1] - C0[1]), p[..., 2]
    e = np.sqrt((x / .0800) ** 2 + ((y + .006) / .100) ** 2 + ((z - 1.722) / .0985) ** 2); craneo = (e - 1) * .088
    w_, f = ancho(z), adelante(z); yy = np.where(y > 0, y / f, y / .062)
    n = 2.0 + .45 * smoothstep(1.60, 1.68, z); r = ((x / w_) ** n + np.abs(yy) ** n) ** (1 / n); lado = (r - 1) * np.minimum(w_, .06)
    base = (Z0 + .034 * smoothstep(.085, .0, y) + .010 * smoothstep(0.01, .05, x) * smoothstep(.1, .05, y)) - z
    k = .008; cara = np.log(np.exp(np.clip(lado / k, -60, 60)) + np.exp(np.clip(base / k, -60, 60))) * k
    cara = np.maximum(cara, z - 1.765); k = .016
    return -np.log(np.exp(-craneo / k) + np.exp(-cara / k)) * k
def radial(D):
    lo, hi = np.full(D.shape[:-1], .02), np.full(D.shape[:-1], .20)
    for _ in range(28):
        m = (lo + hi) / 2; q = sdf_cabeza(C0 + D * m[..., None]) < 0; lo, hi = np.where(q, m, lo), np.where(q, hi, m)
    return C0 + D * lo[..., None]
def rasgos(P):
    """Relieve del rostro: cuencas, arco de la ceja, nariz, pómulos, surco y labios."""
    x, z = P[..., 0], P[..., 2]; ax = np.abs(x); fr = smoothstep(-.050, -.085, P[..., 1]); s = np.zeros_like(x)
    s -= .0058 * gauss(ax - .034, .021) * gauss(z - 1.6870, .0135)                                   # cuenca
    s += .0036 * gauss(ax - .032, .026) * gauss(z - 1.7120, .0085)                                   # arco superciliar
    s += .0034 * gauss(ax - .049, .016) * gauss(z - 1.663, .013)                                     # pómulo
    s -= .0022 * gauss(ax - .040, .014) * gauss(z - 1.636, .013)                                     # mejilla hundida
    t = np.clip((1.706 - z) / (1.706 - 1.6555), 0, 1); perfil = np.where(z > 1.6555, .20 * t + .80 * t ** 1.9, np.clip(1 - (1.6555 - z) / .0072, 0, 1) ** .8)
    s += .0205 * perfil * np.exp(-(ax / (.0050 + .0046 * t ** 1.5)) ** 1.8)                          # nariz
    s += .0036 * gauss(ax - .0100, .0042) * gauss(z - 1.6545, .0045)                                 # aletas
    s += .0030 * gauss(ax, .017) * gauss(z - 1.6330, .0036) + .0034 * gauss(ax, .015) * gauss(z - 1.6245, .0042) - .0026 * gauss(ax, .020) * gauss(z - 1.6170, .0042)
    s -= .0012 * gauss(ax, .0028) * gauss(z - 1.6410, .0045); s += .0034 * gauss(ax, .015) * gauss(z - 1.6000, .009)
    Q = P.copy(); Q[..., 1] -= s * fr; return Q
def direc(az, el): return np.stack([np.cos(el) * np.sin(az), -np.cos(el) * np.cos(az), np.sin(el)], -1)

_a, _e = np.meshgrid(np.linspace(-1.75, 1.75, 281), np.linspace(-1.35, 1.2, 221)); _X = rasgos(radial(direc(_a, _e)))
_V, _F, _ = rejilla(_X); _B = bvh(Pieza("denso", _V, _F))
def alt(x, z):
    """Altura (y) de la superficie del rostro en (x,z)."""
    x, z = np.broadcast_arrays(np.asarray(x, float), np.asarray(z, float)); r = np.zeros(x.shape)
    for i in np.ndindex(x.shape):
        h = rayo(_B, (x[i], -.4, z[i]), (0, 1, 0)); r[i] = h[1] if h is not None else -.03
    return r

# ---------------------------------------------------------------- curvas del rostro (x siempre positivo: lado izquierdo)
XI, XO, XM = .0160, .0535, .0205
def sup(x):  return curva(x, [XI, .0195, .0250, .0330, .0420, .0490, XO], [1.6810, 1.6880, 1.6943, 1.6972, 1.6966, 1.6930, 1.6872])
def inf(x):  return curva(x, [XI, .0200, .0270, .0360, .0450, .0500, XO], [1.6810, 1.6780, 1.6757, 1.6752, 1.6778, 1.6816, 1.6872])
def linea_ojo(x): return sup(x) * .12 + inf(x) * .88      # donde se juntan los párpados
def dentro(x): return (x > XI) & (x < XO)
def ojo_bordes(x, e):
    s, i, c = sup(x), inf(x), linea_ojo(x); k = np.clip((x - XI) / (XO - XI), 0, 1); en = e.get("enojo", 0)
    s = s - en * (.0046 * (1 - k) ** .7 + .0008) * smoothstep(0, .12, k) * smoothstep(1, .93, k); i = i + en * .0014 * np.sin(np.pi * k)
    s = np.maximum(s, i); p = e.get("parpadeo", 0); return s + (c - s) * p, i + (c - i) * p
def boca_cierre(x): a = np.abs(x) / XM; return 1.6288 + .0014 * a ** 2 + .0009 * x / XM
def boca_bordes(x, e):
    a = np.clip(np.abs(x) / XM, 0, 1); c = boca_cierre(x); g, d = e.get("grito", 0), e.get("dientes", 0)
    return c + (g * .0050 + d * .0040) * (1 - a ** 2.4) - d * .001 * a, c - g * .0215 * (1 - a ** 2.6) ** .75 - d * .0052 * (1 - a ** 3)
def mandibula(P, e):
    g = e.get("grito", 0)
    if not g: return P
    w = smoothstep(1.634, 1.612, P[..., 2]) * smoothstep(-.030, -.085, P[..., 1]); Q = P.copy(); Q[..., 2] -= .0125 * g * w; Q[..., 1] += .0040 * g * w; return Q

# ---------------------------------------------------------------- malla continua con ranuras
def az_de(x, z): y = alt(x, z); return np.arctan2(x, -(y - C0[1]))
_ai, _ao = az_de(XI, 1.6810), az_de(XO, 1.6872)
AZ = np.concatenate([np.linspace(0, _ai, 6)[:-1], np.linspace(_ai, _ao, 12)[:-1], _ao + (np.pi - _ao) * np.linspace(0, 1, 14) ** 1.25]); AZ = np.concatenate([-AZ[1:-1][::-1], AZ]); NC = len(AZ)
C_0 = int(np.argmin(np.abs(AZ))); JI, JO = C_0 + 5, C_0 + 16
el_z = lambda z: np.arctan2(z - C0[2], -(alt(0.02, z) - C0[1]))
E_M, E_O = float(el_z(1.629)), float(el_z(1.6845)); g_ = np.radians
EL = np.concatenate([g_([-85, -74, -64, -56]), np.linspace(g_(-51), E_M, 7)[:-1], np.linspace(E_M, E_O, 13)[:-1], np.linspace(E_O, g_(24), 12)[:-1], g_([24, 32, 42, 54, 68, 82])])
IM, IO = 4 + 6, 4 + 6 + 12; NR = len(EL)
BASE = rasgos(radial(direc(AZ[None, :] * np.ones((NR, 1)), EL[:, None] * np.ones((1, NC)))))
JM = [j for j in range(NC) if abs(BASE[IM, j, 0]) < XM - .001 and abs(AZ[j]) < 1]; XM = float(np.abs(BASE[IM, [JM[0] - 1, JM[-1] + 1], 0]).mean())
up = np.arange(NR * NC).reshape(NR, NC); lo = up.copy(); V0, LADO_O, LADO_M = list(BASE.reshape(-1, 3)), [], []
ii, jj = np.divmod(np.arange(NR * NC), NC); LADO_O = list(np.sign(ii - IO + .5)); LADO_M = list(np.sign(ii - IM + .5))
def duplica(i, js, lado, otro, vo):
    for j in js: lo[i, j] = len(V0); V0.append(BASE[i, j].copy()); lado.append(-1.); otro.append(vo)
duplica(IO, [j for j in range(JI + 1, JO)] + [2 * C_0 - j for j in range(JI + 1, JO)], LADO_O, LADO_M, 1.)
duplica(IM, JM, LADO_M, LADO_O, -1.)
V0, LADO_O, LADO_M = np.array(V0), np.array(LADO_O), np.array(LADO_M)
def _ranura(i, js):       # z de la ranura sin abrir, como función de x
    x = BASE[i, js, 0]; o = np.argsort(x); return lambda q: np.interp(q, x[o], BASE[i, js, 2][o])
_zo = _ranura(IO, list(range(C_0, JO + 3))); _zm = _ranura(IM, list(range(C_0 - 9, C_0 + 10)))
def piel_en(P, lo_, lm, e):
    """Aplica una expresión a puntos de la piel: abre o cierra ranuras deslizando sobre la cara."""
    x, z = P[:, 0], P[:, 2]; ax = np.abs(x); dz = np.zeros(len(P)); fr = P[:, 1] < -.055
    m = fr & (ax > XI + 1e-6) & (ax < XO - 1e-6); zs = _zo(ax); s, i = ojo_bordes(ax, e); t = z - zs; R1, R2 = .034, .024
    dz += np.where(m & (lo_ > 0), (s - zs) * np.clip(1 - np.maximum(t, 0) / R1, 0, 1) ** 2, 0) + np.where(m & (lo_ < 0) & (lm > 0), (i - zs) * np.clip(1 + np.minimum(t, 0) / R2, 0, 1) ** 2, 0)
    c = fr & (np.abs(ax - XI) < 1e-3) | fr & (np.abs(ax - XO) < 1e-3)
    m = fr & (ax < XM - 1e-6); zs = _zm(x); s, i = boca_bordes(x, e); t = z - zs
    dz += np.where(m & (lm > 0) & (lo_ < 0), (s - zs) * np.clip(1 - np.maximum(t, 0) / .016, 0, 1) ** 2, 0) + np.where(m & (lm < 0), (i - zs) * np.clip(1 + np.minimum(t, 0) / .030, 0, 1) ** 1.6, 0)
    Q = P.copy(); q = np.abs(dz) > 1e-7; Q[q, 2] += dz[q]; Q[q, 1] += alt(x[q], np.maximum(Q[q, 2], 1.590)) - alt(x[q], z[q])
    # tensión de la mejilla y del labio al gritar o apretar los dientes
    k = (.0030 * e.get("grito", 0) + .0022 * e.get("dientes", 0)) * gauss(ax - .036, .012) * gauss(z - 1.648, .012) * fr; Q[:, 1] -= k; Q[:, 2] += k * .6
    k = .0022 * e.get("enojo", 0) * gauss(ax, .016) * gauss(z - 1.7075, .006) * fr; Q[:, 1] -= k
    return mandibula(Q, e)
def ciclo(i, js, cerr_a, cerr_b):    # borde de la ranura: por arriba de a hacia b y vuelve por abajo
    return [up[i, cerr_a]] + [up[i, j] for j in js] + [up[i, cerr_b]] + [lo[i, j] for j in js[::-1]]
FC = []
for i in range(NR - 1):
    for j in range(NC): k = (j + 1) % NC; FC.append((up[i, j], up[i, k], lo[i + 1, k], lo[i + 1, j]))
FC += [(up[0, (j + 1) % NC], up[0, j], len(V0)) for j in range(NC)] + [(up[-1, j], up[-1, (j + 1) % NC], len(V0) + 1) for j in range(NC)]
AROS = [ciclo(IO, list(range(JI + 1, JO)), JI, JO), ciclo(IO, [2 * C_0 - j for j in range(JI + 1, JO)][::-1], 2 * C_0 - JO, 2 * C_0 - JI), ciclo(IM, JM, JM[0] - 1, JM[-1] + 1)]
def cabeza(e):
    """Vértices del rostro completo en la expresión e. Orden: piel, polos, grosor de párpados y bolsa de la boca."""
    S = piel_en(V0, LADO_O, LADO_M, e); V = [S, S[up[0]].mean(0)[None], S[up[-1]].mean(0)[None]]
    for a in AROS[:2]:
        A = S[a]; c = A.mean(0); q = A.copy(); q[:, 1] += .0062; q[:, [0, 2]] += (A - c)[:, [0, 2]] * .05; V += [A, q]      # borde propio: su isla UV no pisa la piel
    A = S[AROS[2]]; c = A.mean(0); g = e.get("grito", 0)
    for dy, es, ez in ((0, 1, 1), (.0030, 1.0, 1.0), (.010, .98, 1.08), (.026, .80, .85)):
        q = A.copy(); q[:, 1] += dy; q[:, 0] = c[0] + (A[:, 0] - c[0]) * es; q[:, 2] = c[2] + (A[:, 2] - c[2]) * ez; V.append(q)
    V.append((A.mean(0) + (0, .030, 0))[None]); return np.concatenate(V)
_n = len(V0) + 2; MARCA = np.zeros(_n)      # 0 piel, 1 borde de párpado, 2 interior de la boca
for a, capas, marca in ((AROS[0], 1, 1.), (AROS[1], 1, 1.), (AROS[2], 3, 2.)):
    m = len(a)
    for v in range(capas): FC += [(_n + m * v + k, _n + m * v + (k + 1) % m, _n + m * (v + 1) + (k + 1) % m, _n + m * (v + 1) + k) for k in range(m)]
    _n += m * (capas + 1); MARCA = np.r_[MARCA, np.full(m * (capas + 1), marca)]
a = [_n - m + k for k in range(m)]
FC += [(a[k], a[(k + 1) % m], _n) for k in range(m)]; MARCA = np.r_[MARCA, 2.]; _n += 1

# ---------------------------------------------------------------- pestañas, pliegue, cejas, dientes, lengua y globo ocular
def tira(x, z0, z1, relieve, fondo=.0022, dy=None):
    """Tira con volumen pegada a la cara entre las curvas z0 (abajo) y z1 (arriba)."""
    zc = (z0 + z1) / 2; y = alt(x, np.clip(zc, 1.60, 1.76)); y = y if dy is None else y + dy
    return np.stack([np.stack([x, y + fondo, z0], 1), np.stack([x, y - relieve * .8, z0], 1), np.stack([x, y - relieve, zc], 1), np.stack([x, y - relieve * .6, z1], 1), np.stack([x, y + fondo, z1], 1)], 1)
def pestana_sup(e):
    n = 20; k = np.linspace(0, 1.17, n); x = XI + (XO - XI) * k - .0008; xx = np.clip(x, XI + 1e-5, XO - 1e-5); s = ojo_bordes(xx, e)[0]; cola = np.clip(k - 1, 0, 1)
    p = e.get("parpadeo", 0); s = s + cola * (.010 - .012 * p); g = np.interp(k, [0, .12, .45, .85, 1.0, 1.17], [.0009, .0023, .0036, .0048, .0040, .0002]) * (1 - .35 * p); return tira(x, s - .0007, s + g, .0021, .0030)
def pestana_inf(e):
    k = np.linspace(.42, 1.02, 9); x = XI + (XO - XI) * k; i = ojo_bordes(np.minimum(x, XO - 1e-5), e)[1]; g = np.interp(k, [.42, .8, 1.02], [.0001, .0011, .0014]); return tira(x, i - g, i + .0002, .0011)
def pliegue(e):
    k = np.linspace(.10, .98, 11); x = XI + (XO - XI) * k; s = ojo_bordes(x, e)[0]; z = s + .0062 + .0016 * np.sin(np.pi * k) + e.get("parpadeo", 0) * .0035; g = .00055 * np.sin(np.pi * np.clip(k, .06, .94)); return tira(x, z - g, z + g, .0007, .0012)
def ceja(e):
    k = np.linspace(0, 1, 14); x = .0125 + .0500 * k; en = e.get("enojo", 0); c = np.interp(k, [0, .3, .66, 1], [1.7105, 1.7142, 1.7178, 1.7110]); c = curva(k, [0, .3, .66, 1], [1.7066, 1.7110, 1.7156, 1.7092])
    c = c - en * .0078 * (1 - k) ** 1.3 + en * .0022 * k * (1 - .4 * k) - .0010 * e.get("parpadeo", 0); g = np.interp(k, [0, .06, .35, .7, 1], [.0020, .0034, .0034, .0024, .0002]); x = x - en * .0020 * (1 - k); return tira(x, c - g, c + g * 1.05, .0030, .0030)
def linea_boca(e):
    x = np.linspace(-1, 1, 15) * (XM + .0022); s = boca_bordes(np.clip(x, -XM, XM), e)[0]; g = .0011 * (1 - np.abs(np.linspace(-1, 1, 15)) ** 2.2 * .85); return tira(x, s - g * .75, s + g * .35, .0008, .0016)
def globo(_):
    x, z = np.meshgrid(np.linspace(.0120, .0575, 10), np.linspace(1.6660, 1.7060, 8)); s = x - .034; y0 = alt(x, z); liso = alt(.034, 1.6865) + 6.5 * s ** 2 + 9 * np.maximum(s, 0) ** 2 + 2.2 * (z - 1.6865) ** 2; return np.stack([x, np.maximum(liso + .0036, y0 + .0030), z], -1)
def dientes(e, abajo=False):
    x = np.linspace(-.0185, .0185, 11); y = alt(0, 1.6288) + .0058 + 26 * x ** 2; z = boca_cierre(0); a, b = ((z + .0055, z - .0036) if not abajo else (z - .0030, z - .0085)); X = np.stack([np.stack([x, y + d, np.full(11, h)], 1) for d, h in ((.003, a), (0, a), (0, b), (.003, b))], 1)
    if abajo: X[..., 2] -= .0160 * e.get("grito", 0) + .0012 * e.get("dientes", 0); X[..., 1] += .004 * e.get("grito", 0) + .0006
    return X
def lengua(e):
    a, v = np.meshgrid(np.linspace(0, np.pi, 9), np.linspace(0, 1, 4)); g = e.get("grito", 0); y = alt(0, 1.6288); return np.stack([np.cos(a) * .0115 * (1 - .25 * v), y + .009 + .016 * v, 1.6235 + np.sin(a) * .0045 - .0155 * g + .004 * v * g], -1)

ESTADOS = ("parpadeo", "enojo", "dientes", "grito")
def con_formas(nombre, f, mat, W, cerrado=False, tapas=False, espejo=False, grosor=0., F=None, P=None):
    """Crea la pieza en reposo y guarda en M el desplazamiento de cada expresión."""
    R = []
    for sx in ((1, -1) if espejo else (1,)):
        X = f({}); g = None
        if F is None: V, F_, P_ = rejilla(X, cerrado, tapas, tapas)
        else: V, F_, P_ = X, F, P
        def pos(e):
            Y = f(e); Y = Y if F is not None else rejilla(Y, cerrado, tapas, tapas)[0]; return Y * (sx, 1, 1)
        p = Pieza(nombre, pos({}), F_, P_, W(len(V)), mat, grosor); p.M = {k: pos({k: 1.}) - p.V for k in ESTADOS}
        n = p.normales()
        if F is None and n[:, 1].mean() > 0: p.F = [q[::-1] for q in p.F]
        R.append(p)
    return R
def rostro(W):
    P = np.zeros((_n, 2)); P[:, 0] = MARCA; P[:, 1] = 0
    cab = con_formas("cabeza", cabeza, "piel", W, F=[tuple(int(i) for i in f) for f in FC], P=P, grosor=.75)[0]
    # normales de dibujo: óvalo liso con el plano de la nariz y la mandíbula marcados
    N = cab.normales()
    if (N[:len(V0)] * (cab.V[:len(V0)] - C0)).sum() < 0: cab.F = [f[::-1] for f in cab.F]; N = -N
    # con luz lateral la frontera deja un triángulo claro bajo el ojo y se cierra hacia la boca
    x, y, z = cab.V.T; ax = np.abs(x); E_ = (cab.V - np.array([0, -.015, 1.692])) / np.array([.078, .112, .135]) ** 2
    E_[:, 0] *= np.where(y < -.03, curva(z, [1.575, 1.600, 1.628, 1.648, 1.664, 1.680, 1.700, 1.735, 1.80], [1.05, 1.15, 1.10, .74, .60, .82, .95, .80, .9]), 1); E_ = unit(E_)
    nar = np.clip(gauss(ax, .016) * gauss(z - 1.660, .020) * 1.1, 0, .85); man = smoothstep(1.612, 1.594, z); at = smoothstep(-.02, .01, y); k = np.maximum(np.maximum(nar, man), at)[:, None]; k = np.where(MARCA[:, None] > 0, 1, k)
    cab.N = unit(N * k + E_ * (1 - k)); R = [cab]
    R += con_formas("globo", globo, "ojo", W, espejo=True); R += con_formas("tinta", pestana_sup, "tinta", W, True, True, True); R += con_formas("tinta", pestana_inf, "tinta", W, True, True, True)
    R += con_formas("pliegue", pliegue, "linea", W, True, True, True); R += con_formas("ceja", ceja, "ceja", W, True, True, True, .0); R += con_formas("linea", linea_boca, "linea", W, True, True)
    R += con_formas("dientes", dientes, "diente", W); R += con_formas("dientes", lambda e: dientes(e, True), "diente", W); R += con_formas("lengua", lengua, "lengua", W)
    # orejas: hélix, antihélix, concha y lóbulo
    for sx in (1, -1):
        n = 22; a = np.linspace(0, 2 * np.pi, n, endpoint=False); X = []
        forma = 1 + .10 * np.sin(a) - .16 * gauss(np.angle(np.exp(1j * (a + np.pi / 2))), .75)
        for r, off in ((.62, -.006), (.86, .003), (1.0, .0100), (1.03, .0135), (.95, .0150), (.84, .0112), (.72, .0100), (.60, .0118), (.47, .0085), (.30, .0040)):
            yo, zo = np.cos(a) * .0175 * r * forma, np.sin(a) * .0320 * r * (1 + .05 * np.sin(a)); X.append(np.stack([off + (yo + .012) * .36 + zo * .05, -.012 + yo + zo * .30, 1.6790 + zo], 1))
        X = np.array(X); X[..., 0] = sx * (X[..., 0] + .0675); V, F, P = rejilla(X, True, False, True); o = Pieza("oreja", V, F, P, W(len(V)), "piel", .6)
        if (o.normales()[:, 0] * sx).mean() < 0: o.F = [f[::-1] for f in o.F]
        R.append(o)
    return R

# ---------------------------------------------------------------- PELO
CP = np.array([0, -.026, 1.722])
def cuero(az, el):
    a, e = np.radians(az), np.radians(el); D = np.array([np.cos(e) * np.sin(a), -np.cos(e) * np.cos(a), np.sin(e)]); lo_, hi = .02, .2
    for _ in range(24):
        m = (lo_ + hi) / 2; lo_, hi = (m, hi) if sdf_cabeza((C0 + D * m)[None])[0] < 0 else (lo_, m)
    return C0 + D * lo_, unit((D * lo_ + C0 - CP) / np.array([.08, .1, .098]) ** 2)
SEC = np.array([(-1, -.10), (-.62, .52), (-.14, .92), (.20, .80), (.66, .42), (1, -.10), (.42, -.42), (-.42, -.42)])     # hoja con cresta descentrada
def mechon(C, ancho_, grosor_, n=11, perfil=None, tono=.5, ref=None, W=None, giro=0., nombre="pelo"):
    from scipy.interpolate import CubicSpline
    C = np.asarray(C, float); t = np.linspace(0, 1, n) ** .92; L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]; C = CubicSpline(L / L[-1], C)(t)
    T = unit(np.gradient(C, axis=0)); R = unit(C - CP) if ref is None else np.broadcast_to(np.asarray(ref, float), C.shape); S = unit(np.cross(T, R)); N_ = np.cross(S, T)
    g = np.radians(giro) * t[:, None]; S, N_ = S * np.cos(g) + N_ * np.sin(g), N_ * np.cos(g) - S * np.sin(g)
    pw = np.interp(t, *(perfil or ([0, .10, .32, .58, .80, .93, 1], [.55, .80, 1, .88, .52, .22, 0]))); pw = np.maximum(pw, .006); sec = SEC if ancho_ > 0 else SEC * (-1, 1); m = len(SEC); an = abs(ancho_)
    X = C[:, None] + an * pw[:, None, None] * sec[None, :, 0, None] * S[:, None] + grosor_ * (pw ** .85)[:, None, None] * sec[None, :, 1, None] * N_[:, None]
    V, F, _ = rejilla(X, True); P = np.stack([np.round(tono * 20) * 10 + np.tile(np.arange(m) / (m - 1), n), np.repeat(t, m)], 1)
    p = Pieza(nombre, V, F, P, W(t.repeat(m)), "pelo", .85)
    if (p.normales() * np.repeat(N_, m, 0) * np.tile(sec[:, 1], n)[:, None]).sum() < 0: p.F = [f[::-1] for f in p.F]
    p.N = unit(p.normales() * .60 + unit(p.V - CP) * .40); return p
def ruta(*k):
    """Camino por encima del cráneo: (azimut, elevación, altura en mm). 0 = frente, + = su izquierda."""
    R = []
    for a, e, h in k: q, n = cuero(a, e); R.append(q + n * h / 1000)
    return R
def pelo(W, Wc, nudo_pts):
    R = []; add = lambda *a, **k: R.append(mechon(*a, W=W, **k))
    # casquete: da el color de fondo entre mechones y la línea del pelo rapada en los lados
    el_, az_ = np.linspace(8, 89, 11), np.linspace(-180, 180, 34, endpoint=False); X = []
    for e in el_:
        fila = []
        for a in az_:
            fr = .5 + .5 * np.cos(np.radians(a)); e0 = 41 * fr ** 1.5 - 20 * (1 - fr) + 8 * gauss(abs(a) - 60, 20) - 10 * gauss(abs(a) - 84, 9); p_, n_ = cuero(a, e0 + (89 - e0) * (e - 8) / 81); fila.append(p_ + n_ * (.0008 + .0062 * smoothstep(8, 26, e)))
        X.append(fila)
    V, F, P = rejilla(np.array(X), True, False, True); P[:, 0] = 1000 + P[:, 0] * 0; c = orientar(Pieza("pelo", V, F, P, W(np.zeros(len(V))), "pelo", .5), CP); c.N = unit(c.V - CP); R.append(c)
    # nuca y lados: capa corta, peinada hacia atrás y abajo, con puntas
    for sx in (1, -1):
        for a, e, a2, e2, h, w, to in [(82, 26, 108, -10, 9, 11, .30), (96, 24, 124, -16, 10, 12, .36), (112, 20, 138, -22, 11, 12.5, .30), (130, 18, 152, -28, 11, 13, .38), (150, 16, 168, -33, 11, 13, .32)]:
            add(ruta((sx * a, e, 1), (sx * (a * .6 + a2 * .4), e * .5 + e2 * .3 + 6, h), (sx * (a * .2 + a2 * .8), e * .1 + e2 * .7, h * .9), (sx * a2, e2, h * .75)), w / 1000 * sx, .0072, 9, tono=to)
    add(ruta((180, 14, 1), (180, 0, 11), (178, -20, 10), (176, -36, 9)), .0135, .0075, 9, tono=.34)
    # patillas: mechón largo y afilado delante de cada oreja
    for sx, l in ((1, 1.0), (-1, .82)):
        add(ruta((sx * 58, 34, 4), (sx * 66, 18, 14), (sx * 70, 0, 12), (sx * 70, -16 * l, 9), (sx * 64, -31 * l, 8)), .0118 * sx, .0072, 11, tono=.46, giro=10 * sx)
        add(ruta((sx * 70, 32, 3), (sx * 78, 14, 11), (sx * 82, -2, 8), (sx * 80, -17 * l, 7)), .0100 * sx, .0065, 9, tono=.36)
    # masa trasera: puntas que salen hacia atrás y arriba, silueta de llama
    for a, e, a2, e2, h1, h2, w, to in [(74, 46, 112, 22, 22, 40, 17, .42), (100, 48, 134, 16, 24, 44, 19, .50), (128, 46, 156, 12, 24, 42, 19, .40), (158, 44, 176, 8, 22, 34, 19, .48),
                                         (-74, 46, -112, 24, 20, 34, 16, .44), (-100, 48, -136, 16, 22, 40, 18, .38), (-130, 46, -158, 10, 24, 42, 19, .50)]:
        add(ruta((a, e, 2), (a * .72 + a2 * .28, e * .85 + e2 * .15 + 3, h1 * .85), (a * .35 + a2 * .65, e * .42 + e2 * .58, h1 * 1.12), (a2, e2, h2)), w / 1000 * np.sign(a), .0135, 12, tono=to)
    for a, e, a2, e2, h1, h2, w, to in [(52, 62, 98, 44, 26, 50, 19, .54), (96, 70, 134, 38, 28, 56, 21, .46), (168, 72, 172, 34, 28, 54, 21, .56), (-58, 62, -104, 42, 24, 44, 18, .48), (-112, 68, -142, 36, 28, 54, 20, .54)]:
        add(ruta((a, e, 3), (a * .7 + a2 * .3, e * .85 + e2 * .15 + 4, h1 * .8), (a * .3 + a2 * .7, e * .4 + e2 * .6 + 3, h1 * 1.2), (a2, e2, h2)), w / 1000 * np.sign(a), .0150, 12, tono=to)
    # coronilla: remolino que cierra la parte alta de atrás
    for a, e, a2, e2, h1, h2, w, to in [(-150, 82, 178, 30, 30, 52, 23, .50), (-120, 80, -160, 30, 29, 50, 22, .44), (150, 80, 152, 28, 28, 48, 22, .52), (-90, 76, -124, 28, 27, 50, 20, .50), (-175, 56, 172, 14, 24, 34, 20, .42), (-150, 58, -172, 16, 24, 40, 19, .46)]:
        add(ruta((a, e, 4), (a, e * .78 + e2 * .22, h1), (a * .45 + a2 * .55 if a * a2 > 0 else a, e * .4 + e2 * .6, h1 * 1.15), (a2 if a * a2 > 0 else -a2 - 360 * (a2 < 0) if a < 0 else a2, e2, h2)) if a * a2 > 0 else ruta((a, e, 4), (a, e * .7 + e2 * .3, h1), (-180, e * .35 + e2 * .65, h1 * 1.15), (a2 - 360, e2, h2)), w / 1000, .0150, 11, tono=to)
    # cresta: nace en la raya (su derecha) y barre hacia su izquierda y atrás
    for C, w, g, to in [([(-26, 50, 4), (-14, 66, 26), (30, 76, 36), (76, 62, 38), (88, 42, 50)], 23, 17, .56), ([(-40, 56, 4), (-46, 74, 28), (-150, 84, 36), (170, 62, 44), (166, 46, 62)], 24, 17, .60),
                        ([(-14, 46, 4), (8, 58, 25), (40, 58, 32), (66, 44, 34), (76, 26, 44)], 21, 15, .50), ([(-48, 50, 3), (-62, 62, 22), (-92, 66, 28), (-116, 54, 34), (-122, 40, 50)], 20, 14, .50),
                        ([(-30, 62, 6), (-10, 80, 34), (120, 78, 40), (138, 56, 48), (142, 42, 66)], 22, 16, .64)]:
        add(ruta(*C), w / 1000, g / 1000, 16, tono=to)
    # flequillo: mechones grandes que caen sobre la frente hacia su izquierda; el corto abre la mirada
    for C, w, g, to in [([(-24, 48, 3), (-32, 44, 21), (-42, 30, 23), (-46, 14, 17), (-41, 2, 14)], 14, 9, .44), ([(-20, 48, 4), (-22, 45, 24), (-26, 31, 25), (-27, 17, 18), (-21, 6, 15)], 14.5, 10, .52),
                        ([(-16, 48, 5), (-10, 47, 27), (-7, 33, 28), (-5, 18, 20), (3, 5.5, 17)], 15.5, 11, .46), ([(-14, 49, 6), (2, 50, 29), (14, 37, 30), (20, 21, 22), (28, 8, 17)], 16.5, 11.5, .56),
                        ([(-12, 50, 6), (14, 52, 29), (32, 40, 29), (42, 23, 22), (48, 4, 16)], 16.5, 11, .48), ([(-8, 52, 5), (26, 53, 27), (47, 40, 26), (57, 22, 20), (60, -4, 14)], 15.5, 10, .40),
                        ([(-34, 48, 3), (-46, 44, 18), (-56, 30, 19), (-60, 14, 14), (-57, 0, 12)], 13, 9, .38)]:
        add(ruta(*C), w / 1000, g / 1000, 16, tono=to)
    # mechas finas sueltas: rompen la silueta; y la mecha cobriza, seña de identidad
    add(ruta((-10, 47, 14), (-14, 44, 33), (-16, 28, 32), (-12, 14, 24)), .0046, .0040, 9, tono=.62)
    add(ruta((36, 60, 20), (60, 58, 42), (86, 44, 50), (96, 34, 66)), .0060, .0050, 9, tono=.60); add(ruta((-60, 60, 16), (-84, 60, 36), (-104, 52, 48), (-110, 48, 62)), .0055, .0045, 9, tono=.58)
    add(ruta((-13, 49, 12), (6, 51, 38.5), (22, 38, 39), (30, 22, 30), (39, 9, 23)), .0074, .0058, 14, tono=3., perfil=([0, .2, .45, .75, .93, 1], [.02, .75, 1, .72, .25, 0]))
    add(ruta((-20, 56, 12), (4, 71, 43), (44, 74, 52), (80, 58, 53), (92, 44, 62)), .0070, .0056, 14, tono=3., perfil=([0, .2, .45, .75, .93, 1], [.02, .75, 1, .72, .25, 0]))
    # coleta con huesos propios
    for dx, an, to, lz in [(0, .0200, .5, 1.05), (1.0, .0150, .58, .86), (-1.0, .0150, .44, .95), (.35, .0110, .62, 1.2)]:
        q = [p + np.array([dx * .012 * k / 3, .004 * abs(dx) * k / 3, (1 - lz) * .02 * k]) for k, p in enumerate(nudo_pts)]
        R.append(mechon(q, an, .0135, 12, ref=(0, 1, .25), W=Wc, tono=to, perfil=([0, .15, .3, .55, .8, 1], [.50, .46, .72, 1, .62, 0])))
    return R
