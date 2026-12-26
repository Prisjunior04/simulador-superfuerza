"""Paso 4: texturas pintadas por código (repetibles), hojas, mosaico, letreros y cielo.
Salida: datos/tex_*.png"""
import os, sys, math
AQUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, AQUI)
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from scipy.ndimage import gaussian_filter, distance_transform_edt, label, zoom
rng = np.random.default_rng(3); T = 1024
hx = lambda h: np.array([int(h.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)]) / 255.
def mz(a, b, t): t = np.asarray(t)[..., None]; return a * (1 - t) + b * t
def ss(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def ruido(n, oct_=5, base=4, s=0):
    """Ruido fractal repetible."""
    r = np.random.default_rng(s); out = np.zeros((n, n)); amp = 1; tot = 0
    for o in range(oct_):
        k = base * 2 ** o
        if k > n: break
        g = r.random((k, k)); g = np.pad(g, 2, mode="wrap"); z = zoom(g, n / k, order=3)[int(2 * n / k):int(2 * n / k) + n, int(2 * n / k):int(2 * n / k) + n]; out += amp * z; tot += amp; amp *= .55
    out /= tot; return (out - out.min()) / (out.max() - out.min())
def guarda(n, a): Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)).save(f"{AQUI}/datos/tex_{n}.png")
Y, X = np.mgrid[0:T, 0:T] / T
def piedras(filas, columnas, junta, colores, desfase=.5, irregular=.0, seed=1, desgaste=.5):
    """Piezas rectangulares con canto iluminado, tono propio y manchas de acuarela."""
    r = np.random.default_rng(seed); w1, w2 = ruido(T, 3, 6, seed) - .5, ruido(T, 3, 6, seed + 1) - .5; x, y = (X + w1 * irregular) % 1, (Y + w2 * irregular) % 1
    fi = np.floor(y * filas).astype(int) % filas; off = np.where(fi % 2, desfase, 0) / columnas; cx = ((x + off) % 1) * columnas; ci = np.floor(cx).astype(int) % columnas
    fx, fy = cx % 1, (y * filas) % 1; ax, ay = 1 / columnas, 1 / filas; dx = np.minimum(fx, 1 - fx) * ax; dy = np.minimum(fy, 1 - fy) * ay; k = .010
    d = np.where((dx < k) & (dy < k), k - np.hypot(k - dx, k - dy), np.minimum(dx, dy)) + (ruido(T, 4, 32, seed + 5) - .5) * .003 * (irregular > 0)
    tono = r.random((filas, columnas)); t2 = r.random((filas, columnas)); C = np.array([hx(c) for c in colores]); idx = (r.random((filas, columnas)) * len(C)).astype(int); c = C[idx[fi, ci]] * (.92 + .16 * tono[fi, ci])[..., None]
    n = ruido(T, 5, 4, seed + 2); c = mz(c, c * .82, desgaste * ss(.45, .75, n)); luz = ss(junta + .0045, junta + .001, d) * ((fy < .5) & (dy <= dx) | (fx < .5) & (dx < dy)); som = ss(junta + .006, junta + .001, d) * (1 - luz)
    c = mz(c, c * 1.18 + .03, .75 * luz * (d > junta)); c = mz(c, c * .78, .7 * som * (d > junta)); jn = ss(junta + .0009, junta - .0004, d); return c, jn, t2[fi, ci]
# suelo de la plaza: adoquín grande en tonos piedra fría
c, j, _ = piedras(6, 4, .0035, ["#b9b3ac", "#aeb0b2", "#c3b9ab", "#a8a5a6"], seed=11, irregular=.006); g = ruido(T, 6, 8, 90)
grieta = ss(.012, .0, np.abs(ruido(T, 4, 5, 77) - .5)) * ss(.62, .75, ruido(T, 2, 3, 78)); c = mz(c, c * .55, .55 * grieta); guarda("adoquin", mz(c, hx("#746c70"), j))
c, j, _ = piedras(2, 2, .003, ["#cbc3b7", "#c2bdb5", "#d0c6b6"], desfase=0, seed=21); guarda("acera", mz(c, hx("#857c7c"), j))
n1, n2 = ruido(T, 7, 8, 31), ruido(T, 3, 3, 32); c = mz(np.ones((T, T, 3)) * hx("#6d7079"), hx("#5a5d68"), ss(.3, .7, n2)); pt = rng.random((T, T)); c = mz(c, hx("#8d8f96"), .5 * (gaussian_filter(pt, 1.1, mode="wrap") > .585)); c = mz(c, hx("#44464f"), .7 * ss(.010, 0, np.abs(ruido(T, 5, 4, 34) - .52)) * ss(.55, .7, ruido(T, 2, 3, 35))); guarda("asfalto", c)
c, j, _ = piedras(16, 6, .0022, ["#ffffff", "#ece4df", "#d9cec8", "#fff6ec"], seed=41, desgaste=.35); guarda("ladrillo", mz(c * .95, hx("#d8cfc6") * .74, j))
n1, n2, n3 = ruido(T, 6, 3, 51), ruido(T, 4, 5, 52), ruido(T, 7, 24, 53); c = np.ones((T, T, 3)) * .95; c = mz(c, hx("#dcd3d0"), .55 * ss(.45, .62, n1)); c = mz(c, hx("#ffffff"), .5 * ss(.6, .7, n2)); c = mz(c, hx("#c9bdbb"), .35 * ss(.66, .72, n1)); c *= (.97 + .06 * n3)[..., None]; guarda("revoque", c)
# tejas: hiladas solapadas con borde redondeado (sirve de barro o de pizarra según el tinte)
def teja(fi=8, co=8):
    y, x = Y * fi, X * co; f = np.floor(y).astype(int) % fi; u = (x + .5 * (f % 2)) % co; k = np.floor(u).astype(int) % co; a, b = u % 1, y % 1; r = np.random.default_rng(71); tono = r.random((fi, co))[f, k]; borde = .80 + .18 * np.sqrt(np.clip(1 - (2 * a - 1) ** 2, 0, 1))
    v = .84 + .16 * tono; v = v * (1 + .10 * ss(.35, .8, b) - .10 * ss(.25, 0, b)); v = np.where(b > borde, .52, v); v *= 1 - .20 * ss(.06, .0, np.minimum(a, 1 - a)); v = v * (.96 + .08 * ruido(T, 5, 8, 72)); return np.repeat(v[..., None], 3, 2) * np.array([1., .985, .97])
guarda("teja", teja())
# mosaico circular de la plaza
def mosaico():
    n = 2048; y, x = np.mgrid[0:n, 0:n]; x, y = (x + .5) / n * 2 - 1, (y + .5) / n * 2 - 1; r = np.hypot(x, y); a = np.arctan2(x, -y) / (2 * np.pi) % 1; c = np.ones((n, n, 3)) * hx("#b9b3ac"); jn = np.zeros((n, n)); R = np.random.default_rng(5)
    for i, (r0, r1, m, cols) in enumerate([(.0, .12, 1, ["#d9a066"]), (.12, .24, 8, ["#d5c7ae", "#c9b99f"]), (.24, .30, 24, ["#3d6f78", "#467d84"]), (.30, .47, 16, ["#cfc2ab", "#c4b7a4", "#d8ccb6"]), (.47, .64, 24, ["#c1b6a8", "#cdc1af"]), (.64, .70, 48, ["#b9573f", "#c76549"]), (.70, .86, 32, ["#c6bcae", "#b9b0a6", "#d1c6b5"]), (.86, .97, 40, ["#3d6f78", "#36646e", "#467d84"]), (.97, 1.5, 48, ["#aaa5a3"])]):
        k = (r >= r0) & (r < r1); q = (a * m + .5 * (i % 2)) % m; ci = q.astype(int) % m; C = np.array([hx(v) for v in cols])[R.integers(0, len(cols), m)] * (.93 + .14 * R.random(m))[:, None]; c[k] = C[ci][k]; f = q % 1; d = np.minimum(np.minimum(r - r0, r1 - r), np.minimum(f, 1 - f) * 2 * np.pi * np.maximum(r, .01) / m if m > 1 else 9); jn = np.maximum(jn, k * ss(.0050, .0030, d)); c[k] = mz(c, c * 1.12, .6 * ss(.013, .006, d) * (x + y < 0))[k]
    aX = np.abs(x)      # rosa de ocho puntas
    for g, largo, col in ((np.pi / 4, .40, "#8f4a38"), (0, .58, "#e3d3b4")):
        A = (np.arctan2(x, -y) + (g if g else 0)) % (np.pi / 2); A = np.minimum(A, np.pi / 2 - A); pun = r * np.sin(A) * 1.0 < (largo - r * np.cos(A)) * .20; b = r * np.sin(A) * 1.0 < (largo - .012 - r * np.cos(A)) * .20 - .004; lado = ((np.arctan2(x, -y) + g) % (np.pi / 2)) < np.pi / 4; cc = hx(col); c = np.where((pun & (r > .1))[..., None], hx("#5a4a4c"), c); c = np.where((b & (r > .1))[..., None], np.where(lado[..., None], cc, cc * .72), c); jn = np.where(pun & (r > .1), 0, jn)
    g = ruido(n, 6, 5, 61); c = mz(c, c * .84, .55 * ss(.45, .7, g)); return mz(c, hx("#6d6468"), jn)
guarda("mosaico", mosaico())
# hojas: racimos con alfa (4 celdas 512) blanco/gris, se tiñen por vértice
def hoja(d, cx, cy, l, w, a, v):
    t = np.linspace(0, 1, 14); an = np.sin(np.pi * t ** .8) * w; p = np.r_[np.c_[t * l, an], np.c_[t * l, -an][::-1]]; c, s = math.cos(a), math.sin(a); q = p @ np.array([[c, s], [-s, c]]) + [cx, cy]; g = int(255 * v); d.polygon([tuple(z) for z in q], fill=(g, g, g, 255)); g2 = int(255 * min(1, v * 1.12)); q = np.r_[np.c_[t * l, an], np.c_[t * l, 0 * an][::-1]] @ np.array([[c, s], [-s, c]]) + [cx, cy]; d.polygon([tuple(z) for z in q], fill=(g2, g2, g2, 255))
def racimo(n, l, w, seed, r0=370):
    r = np.random.default_rng(seed); im = Image.new("RGBA", (1024, 1024), (200, 200, 200, 0)); d = ImageDraw.Draw(im); L = sorted([(r.random() ** .6 * r0, r.random() * 6.28) for _ in range(n)], reverse=True)
    for i, (rr, a) in enumerate(L): v = .62 + .36 * (i / n) + .05 * r.random(); hoja(d, 512 + rr * math.cos(a), 512 + rr * math.sin(a), l * r.uniform(.8, 1.2), w * r.uniform(.8, 1.2), a + r.uniform(-.9, .9), min(v, .98))
    return im.resize((512, 512), Image.LANCZOS)
def pasto():
    r = np.random.default_rng(9); im = Image.new("RGBA", (1024, 1024), (180, 180, 180, 0)); d = ImageDraw.Draw(im)
    for i in range(60): x = r.uniform(140, 880); h = r.uniform(380, 900) * (1 - abs(x - 512) / 900); b = r.uniform(-150, 150); w = r.uniform(13, 24); v = int(255 * (.62 + .36 * i / 60)); t = np.linspace(0, 1, 12); cx = x + b * t ** 2; cy = 1024 - h * t; d.polygon([(a - w * (1 - q), c) for a, c, q in zip(cx, cy, t)] + [(a + w * (1 - q), c) for a, c, q in zip(cx, cy, t)][::-1], fill=(v, v, v, 255))
    return im.resize((512, 512), Image.LANCZOS)
def flores():
    r = np.random.default_rng(12); im = racimo(70, 150, 34, 33, 380).resize((1024, 1024)); d = ImageDraw.Draw(im)
    return im.resize((512, 512), Image.LANCZOS)
at = Image.new("RGBA", (1024, 1024), (200, 200, 200, 0)); at.paste(racimo(95, 150, 34, 1), (0, 0)); at.paste(racimo(170, 74, 27, 2, 420), (512, 0)); at.paste(pasto(), (0, 512)); at.paste(flores(), (512, 512))
a = np.array(at).astype(float); m = a[..., 3] > 128; i = distance_transform_edt(~m, return_distances=False, return_indices=True); a[..., :3] = a[i[0], i[1]][..., :3]; Image.fromarray(a.astype(np.uint8)).save(f"{AQUI}/datos/tex_hojas.png")
# letreros (nombres inventados) y carteles: atlas 1024x1024, 8 franjas de 128
F_ = [f for f in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf") if os.path.exists(f)]
import glob; F_ += glob.glob("/usr/share/fonts/**/*Bold*.ttf", recursive=True)
im = Image.new("RGB", (1024, 1024), "#222"); d = ImageDraw.Draw(im)
LET = [("CAFÉ NUBE", "#17424d", "#f3e4c6", "taza"), ("PAN LUMA", "#e9d7b1", "#8c3b27", "pan"), ("TALLER NUEVE", "#c9502f", "#fff0d6", "llave"), ("FLORES IDA", "#335c46", "#f7dfe3", "flor"), ("LIBROS MAREA", "#2c3a5c", "#f2d9a0", "libro"), ("RADIO SOLAR", "#f0b44c", "#33262b", "sol")]
def icono(d, k, x, y, s, c):
    if k == "taza": d.rounded_rectangle([x - s, y - s * .6, x + s * .5, y + s * .8], s * .3, fill=c); d.arc([x + s * .1, y - s * .4, x + s * 1.1, y + s * .5], -90, 90, fill=c, width=int(s * .22))
    elif k == "pan": d.ellipse([x - s, y - s * .6, x + s, y + s * .7], fill=c); [d.line([x + q * s - s * .2, y + s * .3, x + q * s + s * .15, y - s * .4], fill="#e9d7b1", width=int(s * .16)) for q in (-.4, 0, .4)]
    elif k == "llave": d.line([x - s * .6, y + s * .6, x + s * .4, y - s * .4], fill=c, width=int(s * .4)); d.arc([x, y - s, x + s, y], 0, 360, fill=c, width=int(s * .3))
    elif k == "flor": [d.ellipse([x + math.cos(a) * s * .55 - s * .42, y + math.sin(a) * s * .55 - s * .42, x + math.cos(a) * s * .55 + s * .42, y + math.sin(a) * s * .55 + s * .42], fill=c) for a in np.arange(5) * 1.2566]; d.ellipse([x - s * .3, y - s * .3, x + s * .3, y + s * .3], fill="#e8a13a")
    elif k == "libro": d.polygon([(x - s, y - s * .6), (x, y - s * .3), (x + s, y - s * .6), (x + s, y + s * .5), (x, y + s * .8), (x - s, y + s * .5)], fill=c); d.line([x, y - s * .3, x, y + s * .8], fill="#2c3a5c", width=5)
    elif k == "sol": d.ellipse([x - s * .5, y - s * .5, x + s * .5, y + s * .5], fill=c); [d.line([x + math.cos(a) * s * .7, y + math.sin(a) * s * .7, x + math.cos(a) * s * 1.05, y + math.sin(a) * s * 1.05], fill=c, width=6) for a in np.arange(8) * .7854]
for i, (t, f, c, k) in enumerate(LET):
    y = i * 128; d.rectangle([0, y, 1024, y + 128], fill=f); d.rounded_rectangle([12, y + 10, 1012, y + 118], 14, outline=c, width=5); fo = ImageFont.truetype(F_[0], 74); w = d.textlength(t, font=fo); d.text((560 - w / 2, y + 64), t, font=fo, fill=c, anchor="lm"); icono(d, k, 560 - w / 2 - 66, y + 64, 34, c)
# carteles verticales y vidrio de escaparate
for i, (f, c1, c2) in enumerate([("#e8573a", "#f6e2bd", "#1f5f6b"), ("#1f5f6b", "#f0b44c", "#f6e2bd"), ("#f0d9a8", "#c9502f", "#2c3a5c"), ("#6d5a9c", "#f7dfe3", "#f0b44c")]):
    x = i * 256; d.rectangle([x, 768, x + 256, 1024], fill=f); d.ellipse([x + 60, 800, x + 196, 936], fill=c1); d.polygon([(x, 1024), (x + 90, 880), (x + 150, 960), (x + 200, 900), (x + 256, 1024)], fill=c2); d.rectangle([x + 6, 774, x + 249, 1017], outline="#f6efe0", width=5); [d.line([x + 40, 976 + q * 14, x + 216 - q * 40, 976 + q * 14], fill="#f6efe0", width=6) for q in range(3)]
im.save(f"{AQUI}/datos/tex_letreros.png")
# cielo: panorama 3072x1152, cúmulos suaves por ruido con luz direccional; repetible en horizontal
def ruido_c(h, w, k, oct_, seed, est=1.6):
    """Ruido fractal que se repite en x; k = celdas a lo ancho."""
    r = np.random.default_rng(seed); out = np.zeros((h, w)); amp = 1.
    for o in range(oct_):
        kx = k * 2 ** o; ky = max(2, round(kx * h / w * est)); g = np.pad(r.random((ky + 5, kx)), ((0, 0), (3, 3)), mode="wrap"); x_ = np.arange(w) / w * kx + 3; y_ = np.arange(h) / h * ky + 1; x0, y0 = x_.astype(int), y_.astype(int); fx, fy = x_ - x0, (y_ - y0)[:, None]; fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
        out += amp * ((g[y0][:, x0] * (1 - fx) + g[y0][:, x0 + 1] * fx) * (1 - fy) + (g[y0 + 1][:, x0] * (1 - fx) + g[y0 + 1][:, x0 + 1] * fx) * fy); amp *= .5
    return out / (2 - 2 * .5 ** oct_)
def cielo():
    e = 1.5; V, U_ = 2048, 768; W, Hh = int(V * e), int(U_ * e); y, x = np.mgrid[0:Hh, 0:W].astype(np.float32) / e; el = 1 - (y + .5) / U_        # 0 horizonte, 1 = 70 grados
    top, mid, hor = hx("#2a72cc"), hx("#5fb0ec"), hx("#cfeaf4"); c = mz(np.ones((Hh, W, 3)) * hor, mid, ss(-.04, .24, el)); c = mz(c, top, ss(.16, .90, el)); c = mz(c, hx("#ffeccb"), .38 * ss(.12, 0, el))
    r = np.random.default_rng(23); vel = ruido_c(Hh, W, 8, 6, 5, 4.); c = mz(c, hx("#f3f9fd"), .42 * ss(.56, .80, vel) * ss(.42, .62, el))       # cirros
    fino, medio = ruido_c(Hh, W, 56, 5, 1, .52), ruido_c(Hh, W, 20, 4, 2, .52)      # el panorama tiene el doble de píxeles por grado en vertical: aquí se compensa
    def capa(nubes, bruma, blando):
        """Cada nube es una unión suave de lóbulos con base plana; el ruido recorta el borde y el volumen da la luz."""
        nonlocal c; D = np.full((Hh, W), -.6)
        for cx, base, an, al, seed in nubes:
            q = np.random.default_rng(seed); S = np.zeros((Hh, W))
            for i in range(16):
                u = np.clip(q.normal(0, .42), -1, 1); t = (1 - abs(u) ** 1.7) * al; bx, ra = cx + u * an * .62, al * q.uniform(.24, .42) * (1.12 - .5 * abs(u)); by = base - max(ra * .55, q.random() ** .7 * (t - ra)); dx = np.abs(x - bx); dx = np.minimum(dx, V - dx); S += np.exp(9 * np.maximum(1 - np.hypot(dx * 1.75, y - by) / ra, -.6))
            S = np.log(np.maximum(S / 1.6, 1e-3)) / 9; S = np.roll(S, W // 2 - int(cx * e), 1); g, _ = label(S > -.06); S = np.roll(np.where((g == np.bincount(g.ravel())[1:].argmax() + 1), S, -.6), int(cx * e) - W // 2, 1)      # sin bolitas sueltas
            D = np.maximum(D, np.where(S > -.3, S - .9 * ss(base - 6, base + 12, y + (medio - .5) * 40), -.6))
        D = D + (fino - .5) * .66 + (medio - .5) * .34; A = ss(.18, .18 + blando, D); vol = gaussian_filter(np.clip(D, 0, 1.2) ** .6, 5 * e, mode=("nearest", "wrap")); gy, gx = np.gradient(gaussian_filter(vol, 7 * e, mode=("nearest", "wrap"))); luz = (gy * .80 + gx * .55) * 26 * e + .30 * (vol - .5); luz = luz + (fino - .5) * .9
        col = mz(np.ones((Hh, W, 3)) * hx("#a9c6e2"), hx("#d6e6f3"), ss(-.30, -.02, luz)); col = mz(col, hx("#fff8ea"), ss(.02, .16, luz)); col = mz(col, hx("#ffffff"), ss(.30, .55, luz)); col = mz(col, hx("#d8edf5"), bruma); c = mz(c, col, A * (1 - .25 * bruma))
    r = np.random.default_rng(8); capa([((i + r.uniform(-.25, .25)) * V / 11 % V, r.uniform(700, 716), r.uniform(130, 220), r.uniform(80, 150), 60 + i) for i in range(11)], .42, .16)
    capa([(130, 600, 210, 190, 41), (520, 640, 170, 130, 42), (900, 585, 230, 220, 43), (1290, 630, 180, 150, 46), (1610, 600, 220, 200, 44), (1880, 648, 140, 110, 47)], .08, .12)
    capa([(330, 400, 130, 80, 51), (1090, 330, 150, 90, 52), (1760, 390, 120, 70, 53)], .0, .20)
    return c
guarda("cielo", cielo())
