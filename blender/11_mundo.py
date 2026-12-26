"""Paso 11: el mundo. Terreno, ríos, carreteras, calles y colocación de cada pieza. No usa Blender (numpy, scipy, Pillow).

    python 11_mundo.py            genera assets/mundo: altura.png, sombreado.webp, mapas.png, mundo.json y sectores/s_X_Z.json
    python 11_mundo.py --vista    además dibuja datos/vista.png, el plano del mundo

Coordenadas del juego: x al este, z al sur, y arriba; la plaza está en el origen. El mundo mide 4096 x 4096 m y se
parte en 16 x 16 sectores de 256 m. Cada sector lleva sus instancias, sus aceras y sus marcas viales.
"""
import os, sys, math, json, glob, shutil
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, zoom, distance_transform_edt, map_coordinates
AQUI = os.path.dirname(os.path.abspath(__file__)); SAL = f"{AQUI}/../assets/mundo"; N, PASO, R = 1025, 4., 2048.; AGUA = -6.; SEC = 256; ACERA = .16
rng = np.random.default_rng(77); hx = lambda h: int(h.lstrip("#"), 16)
ax = np.linspace(-R, R, N); X, Z = np.meshgrid(ax, ax); ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
def ruido(cel, sem, oct_=5, g=.5):
    """Ruido fractal: cel = metros de la mancha más grande."""
    r = np.random.default_rng(sem); o = np.zeros((N, N)); a = 1.; t = 0
    for i in range(oct_):
        k = int(math.ceil(2 * R / cel)) + 1; q = r.random((k + 3, k + 3)); c = (ax + R) / cel + 1; o += a * map_coordinates(q, np.meshgrid(c, c, indexing="ij"), order=3, mode="nearest"); t += a; a *= g; cel /= 2
        if cel < 9: break
    return o / t
def caja_suave(x0, x1, z0, z1, m): dx = np.maximum(np.maximum(x0 - X, X - x1), 0); dz = np.maximum(np.maximum(z0 - Z, Z - z1), 0); return 1 - ss(0, m, np.hypot(dx, dz))
def disco(x, z, r, m): return 1 - ss(r, r + m, np.hypot(X - x, Z - z))
mezcla = lambda a, b, t: a * (1 - t) + b * t
# =============================================================== TERRENO
n1, n2, n3 = ruido(700, 1), ruido(260, 2), ruido(90, 3, 4); w1, w2 = ruido(500, 11, 3) - .5, ruido(500, 12, 3) - .5
CIUDAD = (-800, 706, -760, 640); INDUS = (896, 1580, -440, 660)
Hh = 14 + 26 * (n1 - .45) + 12 * (n2 - .5) + 5 * (n3 - .5)                                      # praderas
bosque = ss(-820, -1000, X + 160 * w1) * ss(-1050, -820, Z) * ss(860, 640, Z); Hh += bosque * (26 * n2 + 16 * n1 - 8)
cresta = lambda s: 1 - np.abs(2 * ruido(520, s, 6, .52) - 1); mont = ss(-830, -1450, Z + 220 * w1) * ss(1050, 560, X + 200 * w2); mo = np.clip(cresta(5) - .52, 0, 1) * 2.1; Hh += mont * (60 + 235 * mo ** 1.15 + 20 * (n3 - .5))
rim = np.maximum(ss(1620, 1960, np.abs(X + 60 * w2)) * ss(900, 500, Z), ss(1640, 1950, -Z + 60 * w1)); Hh += rim * (70 + 150 * np.clip(cresta(6) - .45, 0, 1) * 2)
Hh += ss(-950, -1300, X) * ss(620, 800, Z) * (22 + 26 * n2)                                      # colinas del suroeste (molinos)
seco = ss(930, 1090, X + 60 * w1) * ss(-480, -620, Z + 60 * w2) * ss(1800, 1650, X) * ss(-1500, -1360, Z)       # llano del entrenamiento con mesetas
mesa = ss(.56, .60, ruido(230, 21, 3)) * ss(210, 330, np.hypot(X - 1330, Z + 900)); Hh = mezcla(Hh, 15 + 5 * (n2 - .5) + mesa * 26 + mesa * ss(.64, .67, ruido(230, 21, 3)) * 18, seco); arena_ = disco(1330, -900, 205, 70); Hh = mezcla(Hh, 14., arena_)
# costa: la orilla ondula; al este, muelles rectos
orilla = 905 + 40 * np.sin(X / 260 + .6) + 30 * np.sin(X / 97) - 60 * ss(-900, -1100, X); costa = Z - orilla
fondo = np.where(costa < 0, AGUA + np.minimum(-costa * .024, 60), AGUA - costa * .055); t = ss(-330, -150, costa); playa = t * ss(470, 380, X); Hh = mezcla(Hh, np.maximum(fondo, -22), np.maximum(playa, ss(-60, 0, costa)))
cabo = disco(-1010, 975, 60, 95); Hh = np.maximum(Hh, cabo * 24 + (1 - cabo) * -40)              # cabo del faro
muelle_o, muelle_e = caja_suave(430, 742, 600, 858, 3), caja_suave(866, 1330, 600, 858, 3); Hh = mezcla(Hh, 0., np.maximum(muelle_o, muelle_e)); mar = ss(858, 874, Z) * ss(380, 430, X) * ss(1420, 1330, X); Hh = mezcla(Hh, np.minimum(Hh, -13), mar)
for c in (CIUDAD, INDUS): Hh = mezcla(Hh, 0., caja_suave(*c, 130))
Hh = mezcla(Hh, np.minimum(Hh, np.maximum(fondo, -22)), ss(-20, 12, costa) * ss(430, 380, X))
Hh = np.maximum(Hh, AGUA - 9 + cabo * 20 + 2.5 * (n3 - .5) * cabo)      # el cabo sale del agua
# río: del lago de la sierra al mar; un cañón al norte, un cauce ancho junto a la ciudad
xr = lambda z: 800 + 26 * np.sin(z / 170) * ss(-560, -760, z) + 130 * ss(-760, -1000, z) + 40 * np.sin(z / 120) * ss(-1000, -1150, z); dr = np.abs(X - xr(Z)); cau = ss(-1330, -1290, Z); pr = dr - 26; ancho = 24 + 14 * ss(-700, -900, Z); Hr = np.where(pr < 0, AGUA - 3.2, AGUA - 3.2 + (np.maximum(Hh, AGUA + 5) - AGUA + 3.2) * ss(0, ancho, pr)); Hh = np.where((cau > 0) & (Z < 900), mezcla(Hh, np.minimum(Hh, Hr), cau), Hh)
for x, z, r in ((925, -1370, 105), (-1340, -110, 120)): d = np.hypot(X - x + 50 * (n2 - .5) * 2, Z - z + 50 * (n1 - .5) * 2); Hh = np.minimum(Hh, AGUA - 3.6 + np.maximum(d - r, 0) * .34 + .0009 * np.maximum(d - r, 0) ** 2)
PARQUE = (-431.5, -273.5, -461.5, -207.5); LAGO = (-365, -300, 34, -.55); g_ = caja_suave(PARQUE[0] + 30, PARQUE[1] - 30, PARQUE[2] + 30, PARQUE[3] - 30, 22); Hh += g_ * np.clip(6.5 * (ruido(70, 33, 3) - .42), 0, 4) * ss(LAGO[2] + 4, LAGO[2] + 30, np.hypot(X - LAGO[0], Z - LAGO[1])); Hh -= 1.9 * disco(LAGO[0], LAGO[1], LAGO[2] - 7, 9)
FARO, OBS, MOL = (-1010, 985), (-330, -1450), [(-1500, 760), (-1390, 820), (-1610, 850), (-1470, 900), (-1310, 730), (-1580, 700)]
muestra = lambda x, z: map_coordinates(Hh, [[(z + R) / PASO], [(x + R) / PASO]], order=1)[0]
Hh = gaussian_filter(Hh, .6) * (1 - np.maximum(muelle_o, muelle_e)) + Hh * np.maximum(muelle_o, muelle_e)
for x, z, r, m in ((*FARO, 9, 22), (*OBS, 24, 60)): Hh = mezcla(Hh, muestra(x, z) + (8 if (x, z) == OBS else 0), disco(x, z, r, m))
# =============================================================== CARRETERAS Y SENDAS
def curva(P, paso=3.):
    P = np.array(P, float); Q = np.concatenate([[2 * P[0] - P[1]], P, [2 * P[-1] - P[-2]]]); o = []
    for a, b, c, d in zip(Q, Q[1:], Q[2:], Q[3:]):
        n = max(2, int(np.linalg.norm(c - b) / paso)); t = np.linspace(0, 1, n, endpoint=False)[:, None]; o.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3))
    return np.concatenate(o + [P[-1:]])
PUENTES = [("puente_colgante", 800., 62., 0, 0.6, 150), ("puente_acero", 800., 610., 0, .6, 120), ("puente_arcos", None, -985., 0, 13., 120)]; PUENTES[2] = ("puente_arcos", float(round(float(xr(np.array(-985.))))), -985., 0, 13., 120)
XG = PUENTES[2][1]
VIAS = [  # nombre, semiancho, puntos; los extremos dentro de la ciudad se fijan a su altura
    ("este", 5.5, [(700, 62), (800, 62), (900, 62)]), ("puerto", 5.5, [(700, 610), (800, 610), (900, 610)]),
    ("industria", 5.5, [(1580, 62), (1660, 40), (1735, -60), (1740, -220), (1660, -380), (1540, -500), (1430, -610), (1350, -700)]),
    ("canon", 5., [(1160, -850), (1090, -900), (XG + 100, -985), (XG + 60, -985), (XG - 60, -985), (XG - 110, -985), (650, -960), (430, -900), (250, -870), (72, -850)]), ("norte", 5.5, [(72, -740), (72, -800), (72, -850)]),
    ("sierra", 5., [(72, -850), (-60, -890), (-240, -900), (-460, -880), (-680, -840), (-880, -740), (-1010, -590), (-1090, -420), (-1120, -260), (-1130, -90), (-1080, 40), (-960, 72), (-800, 62)]),
    ("cumbre", 4.2, [(-240, -900), (-330, -985), (-520, -1040), (-640, -1130), (-560, -1230), (-380, -1200), (-200, -1190), (-90, -1270), (-150, -1370), (-260, -1390), (-330, -1412)]),
    ("oeste", 5., [(-1080, 40), (-1150, 190), (-1240, 330), (-1290, 480), (-1250, 610), (-1130, 690), (-1000, 720), (-880, 690), (-800, 610)]), ("faro", 4., [(-1000, 720), (-1040, 800), (-1000, 890), (-1008, 960)]), ("molinos", 3.6, [(-1290, 480), (-1420, 580), (-1520, 640), (-1530, 730), (-1450, 800), (-1380, 860)])]
SENDAS = [[(-1130, -90), (-1200, -60), (-1210, 20), (-1290, 60), (-1400, 50), (-1490, -20), (-1500, -140), (-1430, -250), (-1310, -270), (-1200, -230), (-1130, -90)], [(-1010, -590), (-1160, -640), (-1330, -590), (-1480, -480), (-1560, -330), (-1500, -140)], [(-1490, -20), (-1620, 90), (-1600, 260), (-1460, 330), (-1240, 330)], [(-1330, -590), (-1400, -760), (-1300, -880), (-1090, -860), (-880, -740)],
    [(-640, -1130), (-820, -1200), (-900, -1340), (-1060, -1420), (-1240, -1380)], [(-90, -1270), (60, -1330), (240, -1290), (420, -1340), (640, -1290), (800, -1330)], [(250, -870), (300, -1010), (420, -1120), (420, -1340)], [(1330, -1095), (1330, -1200), (1420, -1300), (1560, -1290), (1640, -1150), (1600, -1000), (1525, -900)], [(-365, -250), (-405, -300), (-365, -350), (-325, -300), (-365, -250)], [(-365, -209), (-365, -250)], [(-365, -350), (-350, -400), (-365, -460)], [(-430, -335), (-398, -318)], [(-275, -335), (-332, -318)], [(-700, 640), (-690, 720), (-560, 760), (-300, 750), (-60, 762), (180, 752), (400, 740)], [(-700, 720), (-880, 690)]]
PINTA = np.full((N, N), 99.); FIRMA = np.zeros((N, N)); SENDA = np.full((N, N), 99.)
def cercano(C):
    """Distancia (con signo) de cada celda a una curva, e índice del punto más próximo."""
    m = np.zeros((N, N), bool); i = np.clip(((C[:, 1] + R) / PASO).round().astype(int), 0, N - 1); j = np.clip(((C[:, 0] + R) / PASO).round().astype(int), 0, N - 1); idx = np.zeros((N, N), int); m[i, j] = True; idx[i, j] = np.arange(len(C)); _, (a, b) = distance_transform_edt(~m, return_indices=True); k0 = idx[a, b]; D = np.full((N, N), 1e9); S = np.zeros((N, N)); K = k0.copy(); lim = np.hypot((a - np.arange(N)[:, None]), (b - np.arange(N)[None])) * PASO < 70; ii, jj = np.nonzero(lim); px, pz, k = X[ii, jj], Z[ii, jj], k0[ii, jj]; bd = np.full(len(ii), 1e9); bs = np.zeros(len(ii)); bk = k.astype(float)
    for o in range(-4, 5):
        q = np.clip(k + o, 0, len(C) - 2); A, B = C[q], C[q + 1]; v = B - A; t = np.clip(((px - A[:, 0]) * v[:, 0] + (pz - A[:, 1]) * v[:, 1]) / np.maximum((v ** 2).sum(1), 1e-6), 0, 1); dx, dz = px - A[:, 0] - v[:, 0] * t, pz - A[:, 1] - v[:, 1] * t; d = np.hypot(dx, dz); me = d < bd; bd = np.where(me, d, bd); bs = np.where(me, np.sign(v[:, 0] * dz - v[:, 1] * dx), bs); bk = np.where(me, q + t, bk)
    D[ii, jj] = bd; S[ii, jj] = bs; F = K.astype(float); F[ii, jj] = bk; return D, S, F
from scipy.ndimage import gaussian_filter1d
def altura_via(C, fijo=None, s=26, pend=.13):
    y = map_coordinates(Hh, [(C[:, 1] + R) / PASO, (C[:, 0] + R) / PASO], order=1); y0, y1 = y[0], y[-1]; y = np.maximum(y, AGUA + 3); y = gaussian_filter1d(y, s, mode="nearest"); p = np.r_[0, np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]; L = p[-1]
    for _ in range(30):       # pendiente máxima: se recorta por ambos lados
        g = np.diff(p) * pend; a = y.copy()
        for i in range(1, len(y)): a[i] = min(a[i], a[i - 1] + g[i - 1])
        for i in range(len(y) - 2, -1, -1): a[i] = min(a[i], a[i + 1] + g[i])
        if np.abs(a - y).max() < .02: break
        y = gaussian_filter1d(a, 6, mode="nearest")
    m = 70; y = y0 + (y - y0) * ss(0, m, p); y = y1 + (y - y1) * ss(0, m, L - p); return y
for nom, w, P in VIAS:
    C = curva(P); y = altura_via(C); D, S, K = cercano(C); fuera = np.ones(len(C), bool)
    for t, x, z, _, h, l in PUENTES:       # el tablero manda: el terreno sube hasta él y el cauce queda libre
        e = np.where(np.abs(C[:, 1] - z) < 14, np.abs(C[:, 0] - x), 1e9)
        if e.min() < 30: k = 1 - ss(l / 2 + 2, l / 2 + 95, e); y = y * (1 - k) + h * k; fuera &= e > l / 2 - 1
    Y = np.interp(K, np.arange(len(C)), y); f = np.interp(K, np.arange(len(C)), fuera.astype(float)) > .5; b = (1 - ss(w + 3.5, w + 26, D)) * f; Hh = mezcla(Hh, Y, b); m = (D < PINTA) & f; PINTA = np.where(m, D - w + 5, PINTA); FIRMA = np.where(m, S * D, FIRMA)
for P in SENDAS:
    C = curva(P); y = altura_via(C, s=9, pend=.34); D, S, K = cercano(C); Y = np.interp(K, np.arange(len(C)), y); en = caja_suave(-452, -250, -482, -190, 1) > .5; b = (1 - ss(2.2, 9, D)) * .85 * ~en; Hh = mezcla(Hh, Y, b); SENDA = np.minimum(SENDA, D)
# los estribos de los puentes y la arena quedan a nivel exacto
for t, x, z, _, h, l in PUENTES:
    for s in (-1, 1): k = caja_suave(*sorted((x + s * (l / 2 - .5), x + s * (l / 2 + 9))), z - 9, z + 9, 6); Hh = mezcla(Hh, h - .02, k)
urb = np.maximum(caja_suave(*CIUDAD, 3), caja_suave(*INDUS, 3)); dentro_parque = caja_suave(*PARQUE, 1); 
for t, x, z, _, h, l in PUENTES[:2]:      # la ciudad es plana salvo la rampa de cada puente
    pass
# =============================================================== CIUDAD
import collections
SECT = collections.defaultdict(lambda: dict(i=collections.defaultdict(list), s=[], m=[])); META = {}
for f in sorted(glob.glob(f"{AQUI}/datos/modulos_*.json")): META.update(json.load(open(f)))
sector = lambda x, z: (int(np.clip((x + R) // SEC, 0, 15)), int(np.clip((z + R) // SEC, 0, 15)))
OCUPA = np.zeros((1024, 1024), bool)      # huella de lo construido a 4 m: la vegetación la respeta
for t, x, z, _, h, l in PUENTES:      # bajo el tablero no asoma la ladera ni crece nada
    an = max(META[t]["max"][2], 6); dx, dz = np.abs(X - x), np.maximum(np.abs(Z - z) - an - 1, 0); Hh = np.where(dx < l / 2 - 4.5, np.minimum(Hh, h - 1.7 + dz * .42), Hh); OCUPA[int((z - an - 6 + R) / 4):int((z + an + 6 + R) / 4) + 1, int((x - l / 2 + R) / 4):int((x + l / 2 + R) / 4) + 1] = True
def y_en(x, z):
    """Altura exacta sobre los mismos triángulos que usa el juego."""
    u, v = (x + R) / PASO, (z + R) / PASO; i, j = min(N - 2, max(0, int(u))), min(N - 2, max(0, int(v))); f, g = u - i, v - j; a, b, c, d = Hh[j, i], Hh[j, i + 1], Hh[j + 1, i], Hh[j + 1, i + 1]; return float(a + (b - a) * f + (c - a) * g if f + g <= 1 else d + (c - d) * (1 - f) + (b - d) * (1 - g))
def pon(t, x, z, rot=0, esc=1., tinte=0xffffff, y=None, pinta=False, marca=True):
    """rot en grados: 0 mira al sur (+z), 90 al este, 180 al norte, 270 al oeste."""
    if t not in META: raise SystemExit("falta el módulo " + t)
    sx, sz = sector(x, z); y = y_en(x, z) if y is None else y; SECT[sx, sz]["i"][t].append([round((x + R - sx * SEC) * 100), round(y * 100), round((z + R - sz * SEC) * 100), round(rot % 360 * 10), round(esc * 100) * (-1 if pinta else 1), tinte])
    if marca and META[t]["b"]:
        q = max(abs(v) for v in (*META[t]["min"][::2], *META[t]["max"][::2])) * esc
        if q > 2.5: a = math.radians(rot); c, s = abs(math.cos(a)), abs(math.sin(a)); w = max(abs(META[t]["min"][0]), META[t]["max"][0]) * esc; d = max(abs(META[t]["min"][2]), META[t]["max"][2]) * esc; hw, hd = w * c + d * s, w * s + d * c; OCUPA[max(0, int((z - hd + R) / 4)):int((z + hd + R) / 4) + 1, max(0, int((x - hw + R) / 4)):int((x + hw + R) / 4) + 1] = True
CAPAS = dict(liso=0, revoque=1, adoquin=7, acera=8, asfalto=9)
def losa(x0, z0, x1, z1, y=ACERA, prof=.5, capa="acera", col=0xfaf7f5, bordillo=1): SECT[sector((x0 + x1) / 2, (z0 + z1) / 2)]["s"].append([round(v * 100) for v in (x0, z0, x1, z1, y, prof)] + [CAPAS[capa], col, bordillo])
def marca(x0, z0, x1, z1, y=.012, col=0): SECT[sector((x0 + x1) / 2, (z0 + z1) / 2)]["m"].append([round(v * 100) for v in (min(x0, x1), min(z0, z1), max(x0, x1), max(z0, z1), y)] + [col])
PALIDOS = [0xffffff, 0xfff3e2, 0xeaf4ff, 0xf3ffe8, 0xffe9e4, 0xf4ecff]; AUTOS = [hx(c) for c in ("#d9583d", "#f0e4cd", "#2b6a75", "#e2a13f", "#8fb8cf", "#5b6470", "#c9d3d4", "#7b5a8c", "#3f7a5c", "#f4f1ea")]; CONT = [hx(c) for c in ("#d9583d", "#e2a13f", "#2b6a75", "#8fb8cf", "#3f7a5c", "#b9604a", "#e8e2d4", "#4f6d94")]
el = lambda l, p=None: l[int(rng.choice(len(l), p=p))]
VIEJO, COSTA = [f"viejo_{c}" for c in "abcdefgh"], ["costa_a", "costa_b", "costa_c", "costa_d"]; ANCHO = {t: round(META[t]["b"][0][2] * 2, 2) for t in META if META[t]["b"]}; FONDO = {t: round(META[t]["b"][0][3] * 2, 2) for t in META if META[t]["b"]}
_ult = [None]
def hilera(x, z, rot, largo, tipos, y=ACERA, p=None):
    """Fila de edificios pegados. (x, z) = extremo izquierdo de la línea de fachada visto desde la calle; ajusta la escala para llenar justo."""
    if largo < 7: return
    a = math.radians(rot); u = np.array([math.cos(a), -math.sin(a)]); f = np.array([math.sin(a), math.cos(a)]); mejor = None
    for _ in range(40):
        l = []; s = 0
        while True:
            t = el(tipos, p)
            if l and t == l[-1] and len(tipos) > 1: continue
            if s + ANCHO[t] > largo * 1.05: break
            l.append(t); s += ANCHO[t]
        if l and (mejor is None or abs(largo / s - 1) < abs(largo / mejor[1] - 1)): mejor = (l, s)
    if not mejor: return
    l, s = mejor; e = min(1.09, largo / s); q = np.array([x, z], float) + u * max(0, (largo - s * e) / 2)
    for t in l: c = q + u * ANCHO[t] * e / 2 - f * FONDO[t] * e / 2; pon(t, c[0], c[1], rot, e, el(PALIDOS), y); q = q + u * ANCHO[t] * e
# --- trazado
XS = [-780, -690, -610, -520, -440, -350, -262, -160, -72, 72, 160, 248, 340, 430, 520, 610, 690]; ZS = [-740, -650, -560, -470, -380, -290, -196, -102, 62, 150, 240, 330, 420, 510, 610]; AV_X, AV_Z = {-262, 248}, {-196, 150}
an_x = lambda x: 9. if x in AV_X else 5.5; an_z = lambda z: 9. if z in AV_Z else 5.5
en_parque = lambda x, z: -440 < x < -262 and -470 < z < -196
def hay_v(x, z): return z > ZS[0] - 6 and (x != 0 or not (-102 < z < 62)) and not en_parque(x, z)
def hay_h(z, x): return not en_parque(x, z)
def distrito(x, z):
    if x > 60 and z < -100 and (x > 160 or z < -196): return "centro" if x > 160 and z < -196 and z > -660 else "alto"
    if x < -262 and z < -196: return "casas" if x < -440 or z < -470 else "viejo"
    if x < -440: return "casas" if z < 330 else "costa"
    if z > 330: return "costa"
    if x > 340: return "alto"
    return "viejo"
def mueble_acera(x0, z0, x1, z1, dist):
    """Farolas, árboles, bancos y coches alrededor de una manzana."""
    arb = dict(viejo=["arbol", "jacaranda", "arbol", "cerezo"], centro=["arbol", "abedul"], alto=["arbol", "otono"], casas=["cerezo", "arbol", "otono", "jacaranda"], costa=["palmera"], industria=["arbol"])[dist]
    for lado in range(4):
        l = (x1 - x0) if lado % 2 == 0 else (z1 - z0); rot = (180, 90, 0, 270)[lado]; n = max(2, int(l / 11)); q = lambda t, d: ((x0 + t, z0 + d), (x1 - d, z0 + t), (x1 - t, z1 - d), (x0 + d, z1 - t))[lado]
        for i in range(1, n):
            t = l * i / n; x, z = q(t, .95)
            if i % 2 == 0: pon("farola", x, z, rot + 90, y=ACERA)
            elif dist != "industria" or i % 4 == 1: tp = el(arb); pon("alcorque", x, z, y=ACERA) if tp != "palmera" else None; pon(tp, x, z, rng.uniform(0, 360), rng.uniform(.62, .80) if tp != "palmera" else rng.uniform(.8, 1.05), y=ACERA)
            r = rng.random(); x, z = q(t + 2.6, 1.0)
            if r < .16: pon("banco", x, z, rot + 180, y=ACERA)
            elif r < .30: pon("papelera", x, z, y=ACERA)
            elif r < .35: pon("hidrante", x, z, y=ACERA)
            elif r < .385: pon("buzon", x, z, rot + 180, y=ACERA)
            elif r < .405 and dist != "casas": x, z = q(t + 3, 1.2); pon("parada", x, z, rot, y=ACERA)
        t = 11.
        while t < l - 13:      # coches aparcados junto al bordillo
            if rng.random() < (.42 if dist != "casas" else .22): x, z = q(t, -1.35); r = rng.random(); pon("furgon" if r < .16 else "coche", x, z, rot + 90 + (180 if rng.random() < .5 else 0), tinte=el(AUTOS), y=0, pinta=True, marca=False)
            t += rng.uniform(5.8, 9.5)
def patio(x0, z0, x1, z1):
    if x1 - x0 < 10 or z1 - z0 < 10: return
    CESPED.append((x0 + 2, z0 + 2, x1 - 2, z1 - 2)); cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
    for _ in range(int((x1 - x0) * (z1 - z0) / 130)): pon(el(["arbol", "jacaranda", "cerezo", "arbusto", "arbusto"]), rng.uniform(x0 + 3, x1 - 3), rng.uniform(z0 + 3, z1 - 3), rng.uniform(0, 360), rng.uniform(.6, .85), y=0)
CESPED = []
def aro(x0, z0, x1, z1, w=3.4): losa(x0, z0, x1, z0 + w); losa(x0, z1 - w, x1, z1); losa(x0, z0 + w, x0 + w, z1 - w); losa(x1 - w, z0 + w, x1, z1 - w)
def manzana(x0, z0, x1, z1):
    cx, cz = (x0 + x1) / 2, (z0 + z1) / 2; d = distrito(cx, cz); a = 3.4; W, D_ = x1 - x0, z1 - z0
    if d == "casas":
        aro(x0, z0, x1, z1); CESPED.append((x0 + 1.8, z0 + 1.8, x1 - 1.8, z1 - 1.8)); mueble_acera(x0, z0, x1, z1, d); n = max(2, int((W - 2 * a) / 19)); w = (W - 2 * a) / n
        for s, rot in ((-1, 180), (1, 0)):
            zf = z0 + a if s < 0 else z1 - a
            for i in range(n):
                xx = x0 + a + (i + .5) * w; t = el(["casa_a", "casa_b", "casa_c", "casa_d", "casa_e"]); ent = 11.5 + rng.uniform(0, 2); hz = zf - s * ent; e = min(1, w / 18.5); lado = -1 if rot == 0 else 1; pon(t, xx + lado * 2.0, hz, rot, e, el(PALIDOS), 0); u = 1 if rot == 0 else -1
                cam = xx + lado * 2.0 + u * (ANCHO[t] / 2 + 2.4) * e; losa(cam - 1.7, min(zf, hz + s * 3), cam + 1.7, max(zf, hz + s * 3), .05, .3, "acera", 0xe6dfd4, 0)
                if rng.random() < .55 and t != "casa_c": pon("coche", cam, zf - s * 3.6, rot, tinte=el(AUTOS), y=.05, pinta=True, marca=False)
                valla = el(["cerca", "seto"])
                for k in range(int(w / 4)):
                    vx = xx - w / 2 + 2 + k * 4
                    if abs(vx - cam) > 3.6 and abs(vx - xx - lado * 2) > 2.6: pon(valla, vx, zf - s * .5, rot, y=0, marca=False)
                for k in range(int((D_ / 2 - a) / 4)): pon("seto", xx - w / 2, zf - s * (2.2 + k * 4), 90, y=0, marca=False) if i else None
                for _ in range(2): pon(el(["arbol", "cerezo", "otono", "jacaranda", "abedul"]), xx + rng.uniform(-w * .36, w * .36), zf - s * (ent + rng.uniform(8.5, 13)), rng.uniform(0, 360), rng.uniform(.7, .95), y=0)
                for _ in range(3): pon(el(["flores", "arbusto", "flores"]), xx - lado * 0 + rng.uniform(-w * .4, w * .4), zf - s * rng.uniform(1.8, 5), rng.uniform(0, 360), 1, y=0)
        return
    r = rng.random()
    if (round(cx), round(cz)) in PLAZAS or d == "viejo" and r < .06:
        losa(x0, z0, x1, z1, capa="adoquin"); mueble_acera(x0, z0, x1, z1, d); pon(PLAZAS.get((round(cx), round(cz)), "fuente"), cx, cz, 0, y=ACERA)
        for k in range(8): an = k * math.pi / 4 + .39; q = min(W, D_) * .33; pon(el(["arbol", "jacaranda", "cerezo"]), cx + q * math.cos(an), cz + q * math.sin(an), 40 * k, .95, y=ACERA + .42); pon("jardinera", cx + q * math.cos(an), cz + q * math.sin(an), 40 * k, y=ACERA); an += .39; pon("banco", cx + q * .72 * math.cos(an), cz + q * .72 * math.sin(an), 270 - math.degrees(an) , y=ACERA)
        pon("kiosco", x0 + 14, z0 + 14, 135, y=ACERA); return
    losa(x0, z0, x1, z1); mueble_acera(x0, z0, x1, z1, d)
    if d == "centro":
        k = f"{round(cx)},{round(cz)}"; t = TORRES.get(k)
        if t is None: t = el(["torre_sesgo", "torre_oficina", "torre_hotel", "torre_terrazas", "torre_cilindro", "torre_gemelas", "torre_giro", "torre_deco", "torre_oficina", "torre_terrazas"]) if _ult[0] is None or rng.random() < 2 else 0
        while t == _ult[0]: t = el(["torre_sesgo", "torre_oficina", "torre_hotel", "torre_terrazas", "torre_cilindro", "torre_deco"])
        _ult[0] = t; hd = META[t]["max"][2] if t != "torre_mirador" else 15
        if t in ("torre_mirador", "estacion"):
            pon(t, cx, cz, 0, y=ACERA)
            for s in (-1, 1): [pon(el(["arbol", "abedul"]), cx + s * (W / 2 - 9), z0 + 10 + i * (D_ - 20) / 5, 30 * i, .95, y=ACERA) for i in range(6)]; [pon("banco", cx + s * 9, z1 - 9 - i * 5, 90 * s, y=ACERA) for i in range(2)]
        else:       # torre a un lado y edificio medio al otro, con plazoleta entre ambos
            lado = 1 if rng.random() < .5 else -1; rot = 0 if rng.random() < .5 else 180; f = 1 if rot == 0 else -1; hw = max(META[t]["max"][0], 14); tx = cx + lado * (W / 2 - a - hw - 2.5); pon(t, tx, cz + f * (D_ / 2 - a - META[t]["max"][2] - 5), rot, tinte=el(PALIDOS), y=ACERA); o = el(["alto_a", "alto_b", "alto_b"]); e = 1.0; xb = cx - lado * (W / 2 - a - 7.6); pon(o, xb, cz + f * (D_ / 2 - a - 7.6), rot, e, el(PALIDOS), ACERA); pon(el(["alto_a", "alto_b"]), xb, cz - f * (D_ / 2 - a - 7.6), rot + 180, e, el(PALIDOS), ACERA); hilera(*((x0 + a + 17 if lado > 0 else x0 + a, z1 - a) if f < 0 else (x1 - a if lado > 0 else x1 - a - 17, z0 + a)), 0 if f < 0 else 180, W - 2 * a - 17, VIEJO + ["costa_b", "alto_b"])
            for i in range(5): pon(el(["arbol", "cerezo"]), cx + rng.uniform(-4, 4), cz + (i - 2) * 7, 50 * i, .8, y=ACERA + .42); pon("jardinera", SECT[sector(cx, cz)]["i"]["jardinera"][-1][0] / 100 if False else cx + lado * -8, cz + (i - 2) * 9, y=ACERA) if i % 2 == 0 else None
            [pon("banco", cx - lado * 5, cz + k * 9 + 4, 90, y=ACERA) for k in (-1, 0)]
        return
    tipos = dict(viejo=VIEJO, costa=COSTA, alto=["alto_a", "alto_b"] + VIEJO)[d]; prob = dict(viejo=None, costa=[.24, .28, .2, .28], alto=[.16, .16] + [.085] * 8)[d]; fo = dict(viejo=12, costa=13, alto=15)[d] * 1.05; call = rng.random() < .55; q = rng.uniform(.38, .62) * W; cal = 4.2
    for zf, rot, xi, sg in ((z1 - a, 0, x0 + a, 1), (z0 + a, 180, x1 - a, -1)):
        if call: l1 = (q if sg > 0 else W - q) - a - cal / 2; hilera(xi, zf, rot, l1, tipos, p=prob); hilera(xi + sg * (l1 + cal), zf, rot, W - 2 * a - l1 - cal, tipos, p=prob)
        else: hilera(xi, zf, rot, W - 2 * a, tipos, p=prob)
    lz = D_ - 2 * a - 2 * fo - 3.6
    if lz > 14: hilera(x1 - a, z1 - a - fo - 1.8, 90, lz, tipos, p=prob); hilera(x0 + a, z0 + a + fo + 1.8, 270, lz, tipos, p=prob)
    patio(x0 + a + fo + 1, z0 + a + fo + 1, x1 - a - fo - 1, z1 - a - fo - 1)
    if call: [pon("valla", x0 + q + rng.uniform(-1, 1), z, rng.uniform(-20, 20), y=ACERA) for z in (z0 + a + 5, z1 - a - 5) if rng.random() < .5]; [pon("papelera", x0 + q - 1.6, z, y=ACERA) for z in (z0 + a + 8, z1 - a - 8)]
cols = []; 
for i in range(len(XS) - 1): cols += [(XS[i], XS[i + 1])] if (XS[i], XS[i + 1]) != (-72, 72) else [(-72, 0), (0, 72)]
TORRES = {}; BL = []
for x0, x1 in cols:
    for z0, z1 in zip(ZS, ZS[1:]):
        if en_parque((x0 + x1) / 2, (z0 + z1) / 2) or (x0 >= -72 and x1 <= 72 and z0 == -102): continue
        ax_ = lambda x: 5.5 if x == 0 else an_x(x); BL.append((x0 + ax_(x0), z0 + an_z(z0), x1 - ax_(x1), z1 - an_z(z1)))
cen = [b for b in BL if distrito((b[0] + b[2]) / 2, (b[1] + b[3]) / 2) == "centro"]; k_ = lambda b: f"{round((b[0] + b[2]) / 2)},{round((b[1] + b[3]) / 2)}"
cen.sort(key=lambda b: abs((b[0] + b[2]) / 2 - 390) + abs((b[1] + b[3]) / 2 + 430)); orden = ["torre_mirador", "torre_deco", "torre_sesgo", "torre_gemelas", "torre_giro", "torre_cilindro", "torre_terrazas", "torre_hotel", "torre_deco", "torre_cilindro", "torre_oficina", "torre_sesgo", "torre_terrazas"]; TORRES = {k_(b): t for b, t in zip(cen, orden)}; TORRES[k_(max(cen, key=lambda b: -abs((b[0] + b[2]) / 2 - 204) - abs((b[1] + b[3]) / 2 + 240)))] = "estacion"
cerca_ = lambda x, z: min(BL, key=lambda b: abs((b[0] + b[2]) / 2 - x) + abs((b[1] + b[3]) / 2 - z)); PLAZAS = {}
for x, z, t in ((-36, -240, "estatua"), (120, 280, "fuente"), (-210, 100, "quiosco"), (300, 200, "estatua"), (-390, 280, "fuente"), (480, 460, "fuente")): b = cerca_(x, z); PLAZAS[round((b[0] + b[2]) / 2), round((b[1] + b[3]) / 2)] = t
for b in BL: manzana(*b)
# --- manzana de la plaza: conserva la plaza original y completa sus calles con los módulos nuevos
for q in ((6.4, -96.5, 66.5, -24.2), (-66.5, -96.5, -6.4, -24.2), (26, -9.6, 66.5, 56.5), (-66.5, 24.2, 26, 56.5), (-66.5, -24.2, -26, 9.6), (58, -13, 66.5, -9.6), (58, -24.2, 66.5, -20.2), (-66.5, 9.6, -58, 13), (-66.5, 20.2, -58, 24.2)): losa(*q)
losa(-6.4, -96.5, 6.4, -62, capa="adoquin"); V = VIEJO
hilera(28.6, -24.2, 0, 34.5, V); hilera(63.1, -9.6, 180, 29, V); hilera(-34.1, 9.6 + 0, 0, 0, V); hilera(-63.1, 9.6, 0, 29, V); hilera(-26.1, 24.2, 180, 37, V); hilera(-6.4, -60, 90, 17.8, V) if False else None
hilera(-6.4, -42.2, 90, 17.6, V); hilera(6.4, -59.8, 270, 17.6, V); hilera(-14, -93.1, 180, 49, V); hilera(63.1, -93.1, 180, 49, V); hilera(-63.1, 53.1, 0, 126.2, V); hilera(63.1, 38.6, 90, 35, V); hilera(63.1, -38.4, 90, 40, V); hilera(-63.1, -78.6, 270, 74, V)
for x, z in ((-22, -75), (22, -75), (-20, -52), (24, -50), (44, 20), (-44, -20), (-30, -40), (40, -55)): pon("jacaranda" if x % 4 else "arbol", x, z, x * 7, .85, y=ACERA)
for x in (-9.5, 9.5): [pon("farola", x, z, 90, y=ACERA) for z in (-92, -80, -66)]; pon("banco", x * 1.3, -86, 90, y=ACERA)
mueble_acera(-66.5, -96.5, 66.5, 56.5, "viejo")
# --- calles: marcas viales, pasos de cebra, medianas y semáforos
def cebra(x, z, w, vert):
    n = int(w * 2 / 1.0)
    for i in range(n): t = -w + .5 + i * (2 * w - 1) / max(1, n - 1); marca(x + t - .27, z - 1.5, x + t + .27, z + 1.5) if vert else marca(x - 1.5, z + t - .27, x + 1.5, z + t + .27)
VS = [(x, an_x(x)) for x in XS] + [(0, 5.5)]; HS = [(z, an_z(z)) for z in ZS]
for x, w in VS:
    for (z0, w0), (z1, w1) in zip(HS, HS[1:]):
        if not hay_v(x, (z0 + z1) / 2) or x == 0 and z0 == -102: continue
        a, b = z0 + w0, z1 - w1
        if x in AV_X:
            losa(x - 1.4, a + 6, x + 1.4, b - 6, col=0xe9e4d6); [pon("palmera" if z0 > 200 else "arbol", x, z, z * 9, .8, y=ACERA) for z in np.arange(a + 11, b - 8, 12)]
            for s in (-1, 1): [marca(x + s * 5.2 - .07, z, x + s * 5.2 + .07, z + 2.4) for z in np.arange(a + 6, b - 7, 7)]
        else: [marca(x - .07, z, x + .07, z + 2.4) for z in np.arange(a + 6, b - 7, 7)]
        cebra(x, a + 2.3, w - .4, True); cebra(x, b - 2.3, w - .4, True)
for z, w in HS:
    xs = sorted(v for v in VS if v[0] != 0 or z != 0)
    for (x0, w0), (x1, w1) in zip(xs, xs[1:]):
        if not hay_h(z, (x0 + x1) / 2): continue
        a, b = x0 + w0, x1 - w1
        if z in AV_Z:
            losa(a + 6, z - 1.4, b - 6, z + 1.4, col=0xe9e4d6); [pon("jacaranda" if x0 < 0 else "arbol", x, z, x * 9, .8, y=ACERA) for x in np.arange(a + 11, b - 8, 12)]
            for s in (-1, 1): [marca(x, z + s * 5.2 - .07, x + 2.4, z + s * 5.2 + .07) for x in np.arange(a + 6, b - 7, 7)]
        else: [marca(x, z - .07, x + 2.4, z + .07) for x in np.arange(a + 6, b - 7, 7)]
        cebra(a + 2.3, z, w - .4, False); cebra(b - 2.3, z, w - .4, False)
for x, w in VS:
    for z, v in HS:
        if (x in AV_X or z in AV_Z) and not en_parque(x + 1, z + 1): [pon("semaforo", x + sx * (w + .8), z + sz * (v + .8), 0 if sx < 0 else 180, y=ACERA) for sx, sz in ((-1, 1), (1, -1))]
for _ in range(46):       # autobuses y furgones en las avenidas
    if rng.random() < .5: x = el(sorted(AV_X)); z = rng.uniform(-700, 580); s = el([-1, 1]); (pon("autobus", x + s * 7.3, z, 0, tinte=el([0xd9583d, 0xe2a13f, 0x8fb8cf]), y=0, pinta=True, marca=False) if min(abs(z - q) for q in ZS) > 18 and not en_parque(x + 1, z) else None)
# --- parque central
aro(PARQUE[0], PARQUE[2], PARQUE[1], PARQUE[3]); CESPED.append((PARQUE[0] + 1.8, PARQUE[2] + 1.8, PARQUE[1] - 1.8, PARQUE[3] - 1.8)); mueble_acera(*[PARQUE[i] for i in (0, 2, 1, 3)], "casas")
for t, x, z, r in (("quiosco", -365, -234, 0), ("juegos", -312, -236, 0), ("pergola", -365, -384, 0), ("estatua", -350, -426, 0), ("kiosco", -300, -262, 270), ("pergola", -410, -262, 90)): pon(t, x, z, r)
for a in np.arange(0, 6.28, .52): x, z = LAGO[0] + 44 * math.cos(a), LAGO[1] + 53 * math.sin(a); pon("banco" if int(a * 4) % 2 else "farola", x, z, 270 - math.degrees(a))
# --- paseo marítimo y playa
losa(-790, 619, 420, 644, capa="adoquin", prof=3, col=0xfff4e2)
for x in np.arange(-786, 418, 4.): (pon("baranda", x + 2, 643.6, 0, y=ACERA, marca=False) if not any(abs(x + 2 - q) < 4.5 for q in (-700, -560, -420, -290, -150, -20, 110, 240, 360)) else None)
for x in np.arange(-780, 415, 13.): pon("palmera", x, 640.5, x * 5, rng.uniform(.9, 1.15), y=ACERA); pon("farola", x + 6.5, 640.8, 90, y=ACERA); (pon("banco", x + 3.2, 639.5, 0, y=ACERA) if rng.random() < .5 else None)
for x in (-700, -560, -420, -290, -150, -20, 110, 240, 360): [losa(x - 3, 644 + i * 1.0, x + 3, 645 + i * 1.0, ACERA - .16 * (i + 1), 1.2, "acera", 0xf2e6d2, 0) for i in range(6)]; pon("kiosco", x + 8, 630, 0, y=ACERA)
pon("noria", 300, 676, 0, 1.15); 
for _ in range(420):
    x = rng.uniform(-780, 400); o = 905 + 40 * math.sin(x / 260 + .6) + 30 * math.sin(x / 97); z = rng.uniform(690, o - 12); u = rng.random(); h = y_en(x, z)
    if h < AGUA + .5 or abs(z - 752) < 6 or math.hypot(x - 300, z - 676) < 24: continue
    pon("sombrilla", x, z, rng.uniform(-25, 25), 1, el([0xd9583d, 0x2b8c9c, 0xe2a13f, 0x7fb86a, 0xe87f9a]), h, True) if u < .5 else pon("palmera", x, z, rng.uniform(0, 360), rng.uniform(.8, 1.2)) if u < .62 and z < 760 else pon("roca_a", x, z, rng.uniform(0, 360), rng.uniform(.5, 1.2)) if u < .7 else None
for x in (-640, -330, 40, 250): o = 905 + 40 * math.sin(x / 260 + .6) + 30 * math.sin(x / 97); pon("socorrista", x, o - 34, 0)
for i in range(17): pon("muelle", -170, 868 + i * 8, 0, y=AGUA + 1.5, marca=False)
[pon("muelle", -170 + s * (6 + k * 8), 1000, 90, y=AGUA + 1.5, marca=False) for s in (-1, 1) for k in range(2)]
for x, z, r in ((-162, 930, 0), (-179, 950, 180), (-161, 976, 10), (-60, 965, 70), (90, 980, 120), (-420, 960, 40)): pon("barca", x, z, r, tinte=el(AUTOS[:5]), y=AGUA, pinta=True, marca=False)
for x, z, r in ((-300, 1120, 60), (60, 1200, 130), (-560, 1290, 20), (330, 1080, 200), (-90, 1450, 80), (560, 1240, 300), (-1200, 1300, 45), (900, 1500, 160)): pon("velero", x, z, r, 1.2, el([0xffffff, 0xffd9c9, 0xf6e3b0]), AGUA, True, False)
# --- puerto
losa(430, 646, 742, 858, capa="acera", prof=12, col=0xe6dccb); losa(866, 662, 1330, 858, capa="acera", prof=12, col=0xddd6ca); losa(430, 619, 700, 646, col=0xf2e6d2)
for x in np.arange(440, 740, 9): pon("noray", x, 856.6, y=ACERA)
for x in np.arange(876, 1326, 9): pon("noray", x, 856.6, y=ACERA)
for i, x in enumerate((470, 530, 590, 650, 710)):
    for k in range(6): pon("muelle", x, 862 + k * 8, 0, y=AGUA + 1.7, marca=False)
    for s in (-1, 1): [(pon("velero", x + s * 6.6, 874 + k * 15, 90 + 90 * s, 1, el([0xffffff, 0xffe2d2, 0xd2ecf2]), AGUA, True, False) if (i + k) % 2 == 0 else pon("barca", x + s * 4.6, 872 + k * 15, 90 + 90 * s, 1.1, el(AUTOS[:5]), AGUA, True, False)) for k in range(3)]
    [losa(x - 2, 858 + j * .8, x + 2, 858.8 + j * .8, ACERA - .45 * (j + 1), 1, "acera", 0xd8c9b0, 0) for j in range(9)]
hilera(436, 700, 0, 292, COSTA + ["viejo_b", "viejo_e"]); hilera(728, 668, 180, 292, COSTA + ["viejo_e", "viejo_h"]); mueble_acera(432, 648, 740, 856, "costa"); [pon("sombrilla", x, 712, 0, 1, 0xd9583d, ACERA, True) for x in np.arange(450, 730, 16)]; [pon("palets", x, 838, 30 * i, y=ACERA) for i, x in enumerate(np.arange(450, 730, 30))]; [pon("palmera", x, 728, x, 1, y=ACERA) for x in np.arange(440, 738, 19)]
for x in (930, 1040, 1150, 1260): pon("grua_puerto", x, 838, 0, y=ACERA)
pon("carguero", 990, 880, 90, y=AGUA + 1); pon("carguero", 1180, 880, 270, y=AGUA + 1)
def pila(x, z, nx, nz, alto, rot=0):
    for i in range(nx):
        for j in range(nz):
            k = int(rng.integers(0, alto + 1)); c = el(CONT)
            for q in range(k): u, v = (i * 6.4, j * 2.75) if rot == 0 else (j * 2.75, i * 6.4); pon("contenedor", x + u, z + v, rot, tinte=el(CONT) if rng.random() < .5 else c, y=ACERA + q * 2.6, pinta=True)
for x in np.arange(884, 1290, 56): [pila(x, z, 6, 3, 4) for z in (700, 726, 752, 778)]
pon("almacen", 900, 822, 90, y=ACERA) if False else None
# --- industria
XI = [900, 1046, 1190, 1334, 1478, 1576]; ZI = [-436, -300, -180, -60, 62, 200, 340, 480, 620]
for x in XI: [marca(x - .07, z, x + .07, z + 2.4) for z in np.arange(-425, 610, 7) if min(abs(z - q) for q in ZI) > 11]
for z in ZI: [marca(x, z - .07, x + 2.4, z + .07) for x in np.arange(908, 1570, 7) if min(abs(x - q) for q in XI) > 11]
n_ = 0
for x0, x1 in zip(XI, XI[1:]):
    for z0, z1 in zip(ZI, ZI[1:]):
        a, b, c, d = x0 + 6, z0 + 6, x1 - 6, z1 - 6; losa(a, b, c, d, capa="acera", col=0xd9d3c8); cx, cz, W, D_ = (a + c) / 2, (b + d) / 2, c - a, d - b; mueble_acera(a, b, c, d, "industria"); k = n_ % 7; n_ += 1; amp = W > 100; e = [0xffffff, 0xf2dcc8, 0xd2e4e0, 0xf6ead0, 0xe2d4d0]
        for s in (-1, 1): [pon("reja", a + 6 + i * 4, cz + s * (D_ / 2 - 3.2), 0, y=ACERA, marca=False) for i in range(int((W - 10) / 4)) if abs(a + 6 + i * 4 - cx) > 9]
        if k == 0: pon("fabrica", cx - (22 if amp else 0), cz + 14, 0, y=ACERA); pon("silos", cx + 38, cz - 14, 90, y=ACERA) if amp else None; pon("tuberias", cx - 10, cz - 26, 0, y=ACERA); pila(cx + 22, cz + 22, 3, 3, 3) if amp else None
        elif k == 1: [pon("almacen", cx + u, cz, 0, tinte=el(e), y=ACERA, pinta=True) for u in ((-42, -14, 14, 42) if amp else (-14, 14))]
        elif k == 2: [pon("tanque", cx + u, cz + v, 30 * u, y=ACERA) for u in ((-44, -26, -8, 10) if amp else (-18, 8)) for v in (-22, 0, 22)]; pon("tuberias", cx + 38, cz - 20, 90, y=ACERA) if amp else None; pon("taller_ind", cx + 42, cz + 20, 0, y=ACERA) if amp else None
        elif k == 3: pon("refrigeracion", cx - (34 if amp else 0), cz - 10, y=ACERA); pon("refrigeracion", cx + 2, cz + 14, y=ACERA) if amp else None; pon("fabrica_b", cx + 44, cz - 8, 90, y=ACERA) if amp else None
        elif k == 4: pila(a + 14, b + 14, 5 if amp else 3, 4, 4); pila(a + 14, cz + 8, 5 if amp else 3, 5, 3); pon("grua_torre", cx + 40, cz, 200, y=ACERA) if amp else None; pon("taller_ind", cx + 40, cz + 26, 0, y=ACERA) if amp else None
        elif k == 5: pon("fabrica_b", cx - (30 if amp else 0), cz + 10, 0, y=ACERA); pon("taller_ind", cx + 12, cz + 14, 0, y=ACERA) if amp else None; pon("tanque", cx + 44, cz + 16, y=ACERA) if amp else None; pon("tanque", cx + 44, cz - 6, y=ACERA) if amp else None; pon("tuberias", cx + 6, cz - 24, 0, y=ACERA)
        else: pon("taller_ind", cx - (40 if amp else 0), cz + 16, 0, y=ACERA); [pon("almacen", cx + u, cz - 2, 90, tinte=el(e), y=ACERA, pinta=True) for u in ((30,) if amp else ())]; pila(a + 14, b + 16, 3, 3, 2)
        for _ in range(4): x, z = rng.uniform(a + 6, c - 6), el([b + 7, d - 7]); pon(el(["palets", "palets", "valla"]), x, z, rng.uniform(0, 360), y=ACERA) if not OCUPA[int((z + R) / 4), int((x + R) / 4)] else None
        [pon("furgon", cx + rng.uniform(-W * .4, W * .4), z0 - 3.4, 90, tinte=el(AUTOS), y=0, pinta=True, marca=False) for _ in range(2)]
# --- puentes, faro, observatorio, molinos, cabañas
for t, x, z, r, h, l in PUENTES: pon(t, x, z, r, y=h, marca=False)
pon("faro", *FARO, 0); pon("observatorio", *OBS, 0); [pon("molino", x, z, 235 + 12 * i, rng.uniform(.95, 1.2)) for i, (x, z) in enumerate(MOL)]
CAB = [(-1215, -175, 60), (-1236, 86, 20), (-1470, 72, 340), (-1535, -170, 90), (-1370, -640, 200), (-1560, 230, 100), (-1090, -900, 10), (420, -1088, 0), (-880, -1300, 30), (260, -1255, 0), (-1010, -505, 280)]
def llano(x, z, r, m=9, dy=0): global Hh; Hh = mezcla(Hh, max(AGUA + 1.2, muestra(x, z)) + dy, disco(x, z, r, m))
for x, z, r in CAB: llano(x, z, 7.5)
VIG = [(-1330, -500), (-1610, 60), (-1180, 260), (-640, -1230), (620, -1190)]; [llano(x, z, 5) for x, z in VIG]
for x, z, r in CAB: pon("cabana", x, z, r); [pon("tronco", x + 8 * math.cos(q), z + 8 * math.sin(q), 57 * q) for q in (r * .1, r * .1 + 2)]
for x, z in VIG: pon("vigia", x, z, 15)
# --- campo de entrenamiento
A0 = (1330, -900); Y0 = 14.; PRUEBAS = []
pon("portico", 1348, -712, 0); [pon("grada", A0[0] + 178 * math.sin(a), A0[1] + 178 * math.cos(a), math.degrees(a) + 180, y=Y0) for a in (-1.75, -1.6, -1.45, 1.45, 1.6, 1.75)]
for t, x, z in (("a", -70, -60), ("b", -84, -78), ("b", -66, -98), ("c", -46, -116), ("d", -20, -128), ("e", 10, -132), ("a", 60, -112), ("a", 78, -96), ("b", 94, -78)): pon("plataforma_" + t, A0[0] + x, A0[1] + z, 0, y=Y0)
for i in range(12): a = i * math.pi / 6; pon("columna", A0[0] + 66 * math.cos(a) + 30, A0[1] + 46 * math.sin(a) + 40, 0, y=Y0)
for i in range(7): pon("diana", A0[0] - 96 + i * 9, A0[1] + 128, 180, y=Y0)
for i in range(5): pon("muro_prueba", A0[0] - 100, A0[1] - 10 + i * 13, 90, y=Y0)
for i in range(4):
    for j in range(4): PRUEBAS.append(["bloque", 40 + i * 8, 52 + j * 7, 0])
for i in range(3): PRUEBAS += [["bloque", 12 + i * 1.03, 70, 0], ["caja", -6 + i * .95, 78, 0], ["barril", -30 + i * 1.6, 60, 0], ["cono", -14 + i * 3, 92, 0]]
PRUEBAS += [["bloque", 12.5, 70.02, 1], ["bloque", 13.5, 70.0, 1], ["bloque", 13, 70, 2], ["caja", -5.5, 78, 1], ["caja", -4.6, 78.05, 1], ["caja", -5.05, 78, 2]]
PRUEBAS = [[t, round(A0[0] + x, 2), round(A0[1] + z, 2), k] for t, x, z, k in PRUEBAS]
for x, z, e in ((1130, -1080, 1.0), (1520, -1120, 1.3), (1560, -760, 1.0)): pon("arco_roca", x, z, x % 180, e)
PISTA = [(1160, -760), (1160, -1040)]
# =============================================================== MAPAS PARA EL SOMBREADO Y LA VEGETACIÓN
cesped = np.zeros((N, N))
for x0, z0, x1, z1 in CESPED: cesped = np.maximum(cesped, ((X > x0) & (X < x1) & (Z > z0) & (Z < z1)).astype(float))
asf = np.maximum(caja_suave(*CIUDAD, 2), np.maximum(caja_suave(*INDUS, 2), np.maximum(caja_suave(430, 742, 600, 858, 2), caja_suave(866, 1330, 600, 858, 2)))); asf = np.where(cesped > 0, 0, asf); asf = np.where((Z > 646) & (X < 428), 0, asf)
for q_ in SECT.values():      # bajo un patio enlosado no crece hierba
    for v in q_["s"]: x0, z0, x1, z1 = [c / 100 for c in v[:4]]; asf = np.where((X > x0 - 1) & (X < x1 + 1) & (Z > z0 - 1) & (Z < z1 + 1), 1, asf) if min(x1 - x0, z1 - z0) > 5 else asf
gx, gz = np.gradient(Hh, PASO, axis=1), np.gradient(Hh, PASO, axis=0); pen = np.hypot(gx, gz); aren = np.clip(ss(AGUA + 5.8, AGUA + 3.2, Hh + 2.5 * (n3 - .5)) * (asf < .5) + playa * ss(640, 652, Z) * ss(.55, .3, pen), 0, 1) * (cesped < .5)
den = np.zeros((N, N)); cl = ss(.40, .52, ruido(150, 41, 4)); den = np.maximum(den, bosque * (.25 + .75 * cl)); den = np.maximum(den, mont * ss(210, 130, Hh) * .72 * ss(.42, .58, ruido(210, 42, 4))); pra = (1 - bosque) * (1 - mont) * (1 - seco); den = np.maximum(den, pra * .45 * ss(.54, .68, ruido(230, 43, 4))); den = np.maximum(den, rim * .5 * ss(200, 120, Hh))
libre = (asf < .05) & (cesped < .5) & (Hh > AGUA + 1.2) & (PINTA > 5 + 4.5) & (SENDA > 3.2) & (pen < .85) & (aren < .4) & (seco < .5); den = den * libre * (caja_suave(-452, -250, -482, -190, 1) < .5)
masc = np.clip(np.clip(den, 0, 1) * .5 + .5 - seco * .5, 0, 1)
# =============================================================== VEGETACIÓN Y ROCAS
def en_mapa(M, x, z): return M[int(np.clip((z + R) / PASO + .5, 0, N - 1)), int(np.clip((x + R) / PASO + .5, 0, N - 1))]
paso_ = 8.2; cuenta = collections.Counter()
for i in range(int(2 * R / paso_)):
    for j in range(int(2 * R / paso_)):
        x, z = -R + (i + rng.random()) * paso_, -R + (j + rng.random()) * paso_; d = en_mapa(den, x, z); u = rng.random()
        if OCUPA[min(1023, int((z + R) / 4)), min(1023, int((x + R) / 4))]: continue
        if abs(x) > 2030 or abs(z) > 2030: continue
        if u < d * .92:
            h = en_mapa(Hh, x, z); b, m = en_mapa(bosque, x, z), en_mapa(mont, x, z); v = rng.random(); q = en_mapa(n1, x, z)
            t = ("abeto_nieve" if h > 165 + 25 * v else "pino" if v < .62 else "pino_alto") if m > .35 else (("pino" if v < .36 else "pino_alto" if v < .60 else "roble" if v < .80 else "arbol" if v < .92 else "abedul") if q < .56 else ("roble" if v < .3 else "otono" if v < .52 else "abedul" if v < .74 else "pino" if v < .9 else "arbol")) if b > .4 else ("roble" if v < .34 else "arbol" if v < .55 else "otono" if v < .7 else "cerezo" if v < .84 else "abedul")
            pon(t, x, z, rng.uniform(0, 360), rng.uniform(.78, 1.28), y=y_en(x, z) - .1); cuenta[t] += 1
        elif u < d * .92 + .035 * (d > .05): x2, z2 = x, z; t = el(["arbusto", "helecho", "roca_a", "tronco", "helecho", "arbusto"]); pon(t, x, z, rng.uniform(0, 360), rng.uniform(.8, 1.4)); cuenta[t] += 1
        elif en_mapa(libre, x, z) and u > .985: t = el(["arbusto", "flores", "flores", "roca_a", "arbusto"]); pon(t, x, z, rng.uniform(0, 360), rng.uniform(.8, 1.3)); cuenta[t] += 1
for _ in range(2600):      # rocas: ladera, sierra, orilla y llano seco
    x, z = rng.uniform(-1980, 1980), rng.uniform(-1980, 1000); h = en_mapa(Hh, x, z); m, s, p = en_mapa(mont, x, z), en_mapa(seco, x, z), en_mapa(pen, x, z)
    if h < AGUA + .2 or en_mapa(asf, x, z) > .05 or en_mapa(PINTA, x, z) < 14 or en_mapa(SENDA, x, z) < 7 or en_mapa(arena_, x, z) > .2 or en_mapa(aren, x, z) > .5 and rng.random() < .7 or en_mapa(cesped, x, z) > .5 or OCUPA[int((z + R) / 4), int((x + R) / 4)] or abs(x - 1160) < 16 and -1060 < z < -740: continue
    if s > .5: t = "roca_roja" if rng.random() < .30 else "roca_b" if rng.random() < .2 else None
    elif m > .4: t = el(["roca_c", "roca_b", "penasco", "roca_b"], [.36, .3, .12, .22])
    else: t = el(["roca_b", "roca_c", "roca_a"], [.3, .08, .62]) if rng.random() < .5 else None
    if t: e = rng.uniform(.7, 1.35); y = min(y_en(x + a_, z + b_) for a_ in (-2, 0, 2) for b_ in (-2, 0, 2)) if t != "roca_a" else y_en(x, z); pon(t, x, z, rng.uniform(0, 360), e, y=y - .15); cuenta[t] += 1
x0, z0, x1, z1 = PARQUE[0] + 6, PARQUE[2] + 6, PARQUE[1] - 6, PARQUE[3] - 6
for _ in range(330):
    x, z = rng.uniform(x0, x1), rng.uniform(z0, z1)
    if math.hypot(x - LAGO[0], z - LAGO[1]) < LAGO[2] + 7 or en_mapa(SENDA, x, z) < 4.5 or OCUPA[int((z + R) / 4), int((x + R) / 4)]: continue
    t = el(["arbol", "roble", "cerezo", "jacaranda", "otono", "flores", "flores", "arbusto"]); pon(t, x, z, rng.uniform(0, 360), rng.uniform(.8, 1.2))
for i in range(15): pon("columna", 1152 if i % 2 else 1168, -750 - i * 20, 0)
# =============================================================== SALIDA
os.makedirs(SAL, exist_ok=True); shutil.rmtree(f"{SAL}/sectores", ignore_errors=True); os.makedirs(f"{SAL}/sectores")
q = np.clip(np.round((Hh + 64) * 64), 0, 65535).astype(np.uint16); Image.fromarray(np.stack([q >> 8, q & 255, np.zeros_like(q)], -1).astype(np.uint8)).save(f"{SAL}/altura.png", optimize=True)
nl = 1 / np.sqrt(1 + gx ** 2 + gz ** 2); cav = np.clip(.5 + (Hh - gaussian_filter(Hh, 7)) * .035, 0, 1); Image.fromarray((np.stack([.5 - .5 * gx * nl, .5 - .5 * gz * nl, cav], -1) * 255 + .5).astype(np.uint8)).save(f"{SAL}/sombreado.webp", quality=93, method=6)
u8 = lambda a: np.clip(a * 255 + .5, 0, 255).astype(np.uint8); Image.fromarray(np.stack([u8(PINTA / 32), u8(.5 + FIRMA / 64), u8(SENDA / 32)], -1)).save(f"{SAL}/vias.png", optimize=True); Image.fromarray(np.stack([u8(asf), u8(aren), u8(masc)], -1)).save(f"{SAL}/zonas.png", optimize=True)
# silueta permanente: lo que se ve de lejos cuando su sector no está cargado
LEJ = {}; tot = 0; gr = lambda t: META[t]["max"][1]
ARBOL = {"pino", "pino_alto", "abeto_nieve", "roble", "arbol", "otono", "abedul", "cerezo", "jacaranda"}
for (a, b), s in SECT.items():
    L = {}
    for t, l in s["i"].items():
        if t in ARBOL: q = [[v[0], v[1] - 60, v[2], v[3], round(v[4] * 1.7), v[5]] for v in l[::5]]
        elif gr(t) > 6 and META[t]["lejos"] >= 1200 and t not in ("palmera", "columna") or t == "contenedor" and False: q = l
        else: continue
        if q: L[t] = [w for v in q for w in v]
    if L: LEJ[f"{a}_{b}"] = L
    json.dump(dict(i={t: [w for v in l for w in v] for t, l in s["i"].items()}, s=[w for v in s["s"] for w in v], m=[w for v in s["m"] for w in v]), open(f"{SAL}/sectores/s_{a}_{b}.json", "w"), separators=(",", ":")); tot += sum(map(len, s["i"].values()))
# alturas reales de la plaza original, para poder pisar sus azoteas
PL = [(-26, -33.2, -19.2, -24.2, 20.35, 1), (-19.2, -33.2, -13.6, -24.2, 10.6, 2), (-13.6, -33.2, -6.4, -24.2, 13.85, 3), (6.4, -33.2, 13.4, -24.2, 17.1, 3), (13.4, -33.2, 19.2, -24.2, 10.6, 1), (19.2, -33.2, 28.4, -24.2, 20.35, 1), (26, -9.6, 34, -1.2, 17.1, 3), (26, -1.2, 34, 6.2, 23.6, 1), (26, 6.2, 34, 14.2, 13.85, 1), (26, 14.2, 34, 24.2, 10.6, 2), (-34, .6, -26, 9.6, 10.6, 1), (-34, -6.6, -26, .6, 13.85, 3), (-34, -15, -26, -6.6, 7.35, 2), (-34, -24.2, -26, -15, 13.85, 1), (17.4, 24.2, 26, 31.2, 13.85, 3), (9.2, 24.2, 17.4, 31.2, 10.6, 1), (1.8, 24.2, 9.2, 31.2, 13.85, 3), (-6.2, 24.2, 1.8, 31.2, 7.35, 1), (-15.4, 24.2, -6.2, 31.2, 10.6, 1), (-26, 24.2, -15.4, 31.2, 13.85, 1), (-12.4, -42, -6.4, -33.2, 17.1, 1), (6.4, -42, 12.4, -33.2, 13.85, 3)]
cp = []
for x0, z0, x1, z1, h, t in PL:
    w, d = (x1 - x0) / 2, (z1 - z0) / 2; m = 2 * min(w, d); cp.append([(x0 + x1) / 2, (z0 + z1) / 2, w, d, -1, h + .16 + (.15 if t == 1 else .16 if t == 2 else .14), 0, *((1, .8, 0) if t == 1 else (2, m / 2, m * .34) if t == 2 else (2, 1.15, 2.7))])
cp += [[0, -67, 5.6, 4.6, -1, 6.76, 0, 0, 0, 0], [0, -67, 3.35, 3.35, -1, 26.5, 0, 0, 0, 0], [0, -67, 3.3, 3.3, 26, 30.06, 0, 2, 3.3, 7.6]]
ZONAS = [("Plaza del Sol", -33, -34, 33, 33), ("Casco Antiguo", -262, -196, 160, 330), ("Parque Central", -440, -470, -262, -196), ("Centro Financiero", 160, -660, 706, -100), ("Barrio de los Cerezos", -800, -760, -262, 330), ("Barrio Alto", 60, -760, 706, 330), ("Ensanche Norte", -262, -760, 160, -196), ("Paseo del Mar", -800, 330, 706, 646), ("Puerto Viejo", 425, 600, 760, 1000), ("Puerto de Carga", 850, 660, 1420, 960), ("Playa Larga", -900, 640, 425, 1000), ("Zona Industrial", 880, -450, 1600, 660), ("Campo de Entrenamiento", 1040, -1320, 1720, -640), ("Cabo del Faro", -1130, 860, -900, 1080), ("Colinas del Viento", -1800, 620, -900, 1000), ("Bosque del Lago", -1950, -900, -850, 640), ("Sierra del Observatorio", -1950, -1950, 700, -900), ("Cañón del Río", 700, -1500, 1040, -700), ("Bahía", -2048, 900, 2048, 2048), ("Praderas", -2048, -2048, 2048, 2048)]
IR = [("Plaza del Sol", 0, 2.2, 180), ("Centro Financiero", 340, -372, 180), ("Parque Central", -365, -200, 180), ("Barrio de los Cerezos", -610, -240, 0), ("Playa Larga", -150, 660, 0), ("Puerto de Carga", 1100, 812, 90), ("Zona Industrial", 1118, 62, 90), ("Puente Colgante", 716, 62, 90), ("Campo de Entrenamiento", 1346, -735, 180), ("Bosque del Lago", -1200, 30, 270), ("Observatorio", -330, -1428, 0), ("Cabo del Faro", -1006, 950, 0)]
f3 = lambda l: [round(float(v), 3) for v in l]
json.dump(dict(lado=4096, sector=SEC, agua=AGUA, lagos=[[LAGO[0], LAGO[1], LAGO[2] + 3, LAGO[3]]], tipos=META, lejos=LEJ, sectores=sorted(f"{a}_{b}" for a, b in SECT), plaza=[f3(c) for c in cp], pruebas=PRUEBAS, zonas=[list(z) for z in ZONAS], ir=[list(z) for z in IR]), open(f"{SAL}/mundo.json", "w"), separators=(",", ":"))
print("instancias", tot, "| sectores", len(SECT), "| edificios", sum(len(l) for s in SECT.values() for t, l in s["i"].items() if t.startswith(("viejo", "costa_a", "costa_b", "costa_c", "costa_d", "alto", "torre", "casa_"))), "| árboles", sum(cuenta[t] for t in ARBOL), "| altura máx", round(Hh.max(), 1))
print("KB", {f: os.path.getsize(f"{SAL}/{f}") // 1024 for f in os.listdir(SAL) if os.path.isfile(f"{SAL}/{f}")}, "sectores", sum(os.path.getsize(f) for f in glob.glob(f"{SAL}/sectores/*")) // 1024)
if "--vista" in sys.argv:
    sol = np.array([-.6017, .702, .3811]); l = np.clip((-gx * sol[0] + sol[1] - gz * sol[2]) * nl, 0, 1)[..., None]; c = np.ones((N, N, 3)) * [.50, .66, .34]; k = lambda m, q: c * (1 - np.clip(m, 0, 1)[..., None]) + np.array(q) * np.clip(m, 0, 1)[..., None]
    c = k(den, [.24, .46, .30]); c = k(seco, [.83, .62, .42]); c = k(ss(.6, .9, pen), [.58, .55, .54]); c = k(ss(175, 200, Hh), [.95, .97, 1]); c = k(aren, [.95, .86, .66]); c = k(asf, [.48, .49, .53]); c = k(PINTA < 5, [.35, .36, .40]); c = k(SENDA < 2, [.72, .56, .40]); c = c * (.45 + .75 * l); c = k(Hh < AGUA, [.25, .62, .75]); im = Image.fromarray((np.clip(c, 0, 1) * 255).astype(np.uint8)).resize((2048, 2048)); from PIL import ImageDraw; d = ImageDraw.Draw(im)
    for (a, b), s in SECT.items():
        for t, l_ in s["i"].items():
            if gr(t) < 5 or t in ARBOL: continue
            for v in l_: x, z = (a * SEC + v[0] / 100) / 2, (b * SEC + v[2] / 100) / 2; e = max(1, META[t]["max"][0] / 2); d.rectangle([x - e, z - e, x + e, z + e], fill=(200, 90, 70) if gr(t) > 30 else (232, 214, 190))
    im.save(f"{AQUI}/datos/vista.png")
