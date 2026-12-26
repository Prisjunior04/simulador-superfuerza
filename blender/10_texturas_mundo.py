"""Paso 10: texturas del mundo abierto. Necesita las de 04_texturas.py en datos/.
capas.webp: diez capas de 512 px apiladas (una sola textura para edificios, objetos y suelo urbano).
detalle.webp: trazo pintado de hierba (rojo), roca (verde) y arena (azul); el color lo pone el sombreador del terreno."""
import os
AQUI = os.path.dirname(os.path.abspath(__file__))
_s = open(f"{AQUI}/04_texturas.py", encoding="utf8").read(); exec(compile(_s[:_s.index("# suelo de la plaza")], "04_texturas.py", "exec"))
SAL = f"{AQUI}/../assets/mundo"; os.makedirs(SAL, exist_ok=True); abre = lambda n: np.array(Image.open(f"{AQUI}/datos/tex_{n}.png").convert("RGB").resize((512, 512) if n != "letreros" else (512, 1024), Image.LANCZOS))
def chapa():
    f = X * 16 % 1; v = .93 + .10 * np.sin(f * 2 * np.pi) - .22 * ss(.86, 1., f) + .06 * ss(.0, .12, f) * ss(.3, .12, f); n = ruido(T, 5, 4, 81); v = v * (1 - .10 * ss(.5, .75, n)); v = v * (1 - .16 * ss(.012, .0, np.minimum(Y * 2 % 1, 1 - Y * 2 % 1))); c = np.repeat(v[..., None], 3, 2); o = ss(.66, .80, ruido(T, 5, 6, 82)) * .45; return mz(c, hx("#c08a68"), o)
L = abre("letreros"); chapa_ = (np.clip(chapa(), 0, 1) * 255).astype(np.uint8); chapa_ = np.array(Image.fromarray(chapa_).resize((512, 512), Image.LANCZOS))
# orden: 0 blanco, 1 revoque, 2 ladrillo, 3 teja, 4 letreros (arriba), 5 letreros (abajo), 6 chapa, 7 adoquín, 8 acera, 9 asfalto
Image.fromarray(np.concatenate([np.full((512, 512, 3), 255, np.uint8), abre("revoque"), abre("ladrillo"), abre("teja"), L[:512], L[512:], chapa_, abre("adoquin"), abre("acera"), abre("asfalto")])).save(f"{SAL}/capas.webp", quality=90, method=6)
# ---- hierba: miles de pinceladas en tres tonos; roca: planos tallados con grietas; arena: ondas suaves y granos
def hierba():
    r = np.random.default_rng(5); im = Image.new("L", (T, T), 118); d = ImageDraw.Draw(im)
    for i in range(9000):
        x, y = r.uniform(0, T, 2); l = r.uniform(16, 40); w = r.uniform(3, 6.5); a = -np.pi / 2 + r.normal(0, .55); v = int(np.clip(96 + 84 * i / 9000 + r.normal(0, 20), 60, 230)); q = np.array([np.cos(a), np.sin(a)]); s = np.array([-q[1], q[0]]); P = [s * w / 2, q * l * .6 + s * w * .35, q * l, q * l * .6 - s * w * .35, -s * w / 2]
        for ox in (-T, 0, T):
            for oy in (-T, 0, T):
                if -50 < x + ox < T + 50 and -50 < y + oy < T + 50: d.polygon([(x + ox + p[0], y + oy + p[1]) for p in P], fill=v)
    v = np.array(im) / 255.; return np.clip(.5 + (v - v.mean()) * 1.0 + .10 * (ruido(T, 3, 4, 6) - .5), 0, 1)
def roca_():
    r = np.random.default_rng(8); P = r.random((90, 2)); w = np.stack([ruido(T, 4, 5, 91), ruido(T, 4, 5, 92)], -1) * .10; d1 = np.full((T, T), 9.); d2 = d1.copy(); i1 = np.zeros((T, T), int); XY = np.stack([X, Y * 1.0], -1) + w
    for i, p in enumerate(P): q = np.abs((XY - p) % 1); q = np.minimum(q, 1 - q); e = np.hypot(q[..., 0], q[..., 1] * 1.7); m = e < d1; d2 = np.where(m, d1, np.minimum(d2, e)); i1 = np.where(m, i, i1); d1 = np.where(m, e, d1)
    v = .40 + .24 * r.random(90)[i1]; b = d2 - d1; v = v * (1 - .55 * ss(.012, .002, b)); v = v + .12 * ss(.030, .012, b) * ss(.008, .014, b); return np.clip(v + .10 * (ruido(T, 6, 8, 93) - .5), 0, 1)
def arena():
    w = ruido(T, 4, 3, 95); v = .5 + .10 * np.sin((Y * 9 + w * 1.6) * 2 * np.pi) + .16 * (ruido(T, 5, 6, 96) - .5); r = np.random.default_rng(2).random((T, T)); return np.clip(v + .22 * (gaussian_filter(r, 1.1, mode="wrap") > .60) - .22 * (gaussian_filter(r, 1.1, mode="wrap") < .40), 0, 1)
Image.fromarray((np.stack([hierba(), roca_(), arena()], -1) * 255).astype(np.uint8)).resize((512, 512), Image.LANCZOS).save(f"{SAL}/detalle.webp", quality=92, method=6); print("texturas del mundo listas")
