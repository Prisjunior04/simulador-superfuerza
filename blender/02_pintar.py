"""Paso 2: desplegado UV, atlas de color 2048 pintado por código (ropa, piel, pelo y ojos)
y oclusión por vértice. Entrada: heroe_partes.pkl. Salida: heroe_pintado.pkl + PNG."""
import os, sys, pickle, math
AQUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, AQUI)
import bpy, numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from PIL import Image, ImageDraw, ImageFilter
from malla import *
D = pickle.load(open(f"{AQUI}/datos/heroe_partes.pkl", "rb")); HU = {h[0]: (np.array(h[2]), np.array(h[3])) for h in D["huesos"]}
TAM = 2048 if os.environ.get('RAPIDO') else 4096      # se pinta al doble y se reduce: bordes de tinta limpios
def hx(h): h = h.lstrip("#"); return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)]) / 255.
def mz(a, b, t): t = np.asarray(t)[..., None]; return a * (1 - t) + b * t
def linea(d, g, suave=.0008): return 1 - smoothstep(g, g + suave, np.abs(d))
def ruido(p, f, semilla=0):
    """Ruido de valor 3D suave."""
    q = p * f + semilla * 17.3; i = np.floor(q).astype(int); t = q - i; t = t * t * (3 - 2 * t); r = 0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                h = np.sin((i[:, 0] + dx) * 127.1 + (i[:, 1] + dy) * 311.7 + (i[:, 2] + dz) * 74.7) * 43758.5453; h -= np.floor(h)
                r = r + h * (t[:, 0] if dx else 1 - t[:, 0]) * (t[:, 1] if dy else 1 - t[:, 1]) * (t[:, 2] if dz else 1 - t[:, 2])
    return r
PIEL, PIELS, RUBOR = hx("#c98a62"), hx("#a9644a"), hx("#cf6f55")
PETROL, PETROL2 = hx("#1f5f6b"), hx("#143f4c"); CREMA, CREMA2 = hx("#efe0c2"), hx("#cdb48c"); CORAL, CORAL2 = hx("#e8573a"), hx("#b23528")
ARENA, ARENA2 = hx("#d8bf92"), hx("#b08f63"); TINTA = hx("#1d2733"); COBRE, COBRE2 = hx("#c9793f"), hx("#8a4a2a"); CUERO = hx("#4b3029"); BOTA, BOTA2 = hx("#38333d"), hx("#25222c")
EY = np.array([0, -.035, 1.595])
def p_mano(p, l):
    a, b = HU[f"hand_{l}"][0], HU[f"middle_01_{l}"][0]; L = np.linalg.norm(b - a); return (p - a) @ ((b - a) / L) / L, a, b
ROSTRO = ("ojo", "tinta", "linea", "ceja", "diente", "lengua")
def pinta_ojo(x, z, lado):
    """Ojo de anime: iris ámbar con degradado, pupila, aro oscuro y brillos siempre hacia el mismo lado."""
    ax = np.abs(x); c = np.tile(hx("#f7f3ee"), (len(x), 1)); c = mz(c, hx("#dcd3dc"), .8 * smoothstep(.0150, .0195, np.abs(ax - .034))); cx, cz, rx, rz = .0338, 1.6872, .0086, .0112
    X, Z = (ax - cx) / rx, (z - cz) / rz; e = np.hypot(X, Z); g = np.clip((1 - Z) / 2, 0, 1); a = np.arctan2(Z, X); borde = lambda r, q=.05: 1 - smoothstep(r - q, r + q, e)
    iris = mz(np.tile(hx("#6d2410"), (len(x), 1)), hx("#e8892c"), smoothstep(.18, .66, g)); iris = mz(iris, hx("#ffd26a"), smoothstep(.62, .98, g) * (e < .86)); iris = mz(iris, hx("#ffe79c"), .55 * smoothstep(.4, .8, np.sin(a * 22)) * smoothstep(.45, .62, e) * smoothstep(.88, .78, e) * smoothstep(.45, .7, g))
    iris = mz(iris, hx("#34110b"), smoothstep(.80, .87, e)); iris = mz(iris, hx("#210a0a"), 1 - smoothstep(.40, .46, np.hypot(X, Z * 1.02))); c = mz(c, iris, borde(1., .035))
    c = mz(c, hx("#5b4668"), .50 * smoothstep(1.6918, 1.6936, z + 60 * (ax - .034) ** 2 * .6))                   # sombra del párpado sobre el globo
    bx = (x - lado * cx) / rx       # brillo grande arriba a la izquierda de la pantalla (x negativa)
    c = mz(c, np.ones(3), 1 - smoothstep(.92, 1.04, np.hypot((bx + .36) / .33, (Z - .36) / .30))); c = mz(c, hx("#fff1cf"), .95 * (1 - smoothstep(.88, 1.08, np.hypot((bx - .40) / .17, (Z + .46) / .16)))); return c
def pinta_rostro(parte, mat, q, u, v):
    x, y, z = q.T; ax = np.abs(x); fr = smoothstep(-.05, -.09, y); T_ = lambda h: np.tile(hx(h), (len(x), 1))
    if mat == "ojo": return pinta_ojo(x, z, np.sign(x))
    if mat == "tinta": return mz(T_("#1c1118"), hx("#5a2a20"), .75 * smoothstep(.030, .020, ax) * (z < 1.684))
    if mat == "linea": return T_("#7b3527") if parte == "pliegue" else T_("#5a231d")
    if mat == "ceja": corte = np.abs(ax - (.0470 + .30 * (z - 1.7150))) < .0011; c = mz(T_("#14303a"), hx("#1f4a55"), smoothstep(1.7135, 1.7175, z)); return np.where((corte & (x > 0))[:, None], PIEL, c)
    if mat == "diente": return mz(T_("#fbf6ef"), hx("#d9c6bf"), smoothstep(.010, .019, ax))
    if mat == "lengua": return T_("#cf5f57")
    c = np.tile(PIEL, (len(x), 1)); c = mz(c, RUBOR, .40 * gauss(ax - .046, .017) * gauss(z - 1.6605, .0095) * fr); c = mz(c, RUBOR, .42 * gauss(ax, .009) * gauss(z - 1.6585, .0065) * fr)
    c = mz(c, hx("#b35f49"), .55 * gauss(ax, .013) * gauss(z - 1.6245, .0036) * fr); c = mz(c, PIELS, .45 * gauss(ax, .010) * gauss(z - 1.6150, .0022) * fr)                       # labio y su sombra
    c = mz(c, hx("#e3aa80"), .75 * gauss(ax, .0024) * smoothstep(1.660, 1.668, z) * smoothstep(1.705, 1.690, z) * fr); c = mz(c, hx("#f0c096"), .8 * (1 - smoothstep(.7, 1.1, np.hypot(x / .0030, (z - 1.6600) / .0026))) * fr)   # luz de la nariz
    for a in (.0052,): c = mz(c, hx("#7d3a2b"), .85 * (1 - smoothstep(.7, 1.1, np.hypot((ax - a) / .0024, (z - 1.6512) / .0011))) * fr)                                            # fosas
    c = mz(c, PIELS, .60 * smoothstep(1.738, 1.760, z) * smoothstep(-.02, -.08, y)); c = mz(c, PIELS, .5 * smoothstep(1.607, 1.592, z) * smoothstep(-.100, -.06, y))
    if parte == "cabeza":
        c = mz(c, hx("#5a4a48"), .62 * smoothstep(1.672, 1.715, z) * smoothstep(-.050, -.020, y)); c = np.where((u > .55)[:, None], hx("#8a4434"), c); c = np.where((u > 1.05)[:, None], hx("#6a1c1e"), c)
    if parte == "oreja": c = mz(c, PIELS, .8 * (gauss(v - .60, .07) + smoothstep(.84, .95, v))); c = mz(c, RUBOR, .35 * smoothstep(1.662, 1.650, z))
    return c
def pinta(parte, mat, p, n, P):
    x, y, z = p.T; u, v = P.T; ax = np.abs(x); r1 = ruido(p, 26); r2 = ruido(p, 90, 2)
    if mat in ROSTRO or parte in ("cabeza", "oreja"): return pinta_rostro(parte, mat, EY + (p - EY) / 1.13, u, v)
    if mat == "piel":
        c = np.tile(PIEL, (len(p), 1)); c = mz(c, PIELS, .16 * r1)
        if parte == "cuello": return mz(c, PIELS, .55 * smoothstep(.55, .95, v))
        for l in "lr":
            s = 1 if l == "l" else -1; m = x * s > .30; t, a, b = p_mano(p, l)
            codo = HU[f"lowerarm_{l}"][0]; c = mz(c, RUBOR, .35 * m * gauss(np.linalg.norm(p - codo, axis=1), .045) * (y > codo[1]))
            m = x * s > .48
            for f in ("index", "middle", "ring", "pinky"):
                for k in ("01", "02", "03"): c = mz(c, RUBOR, .42 * m * gauss(np.linalg.norm(p - HU[f"{f}_{k}_{l}"][0], axis=1), .0125))
        return c
    if mat == "camiseta":
        c = np.tile(hx("#262f3d"), (len(p), 1)); c = mz(c, hx("#334152"), .7 * smoothstep(.35, .5, np.abs((ax * 1.0 + z * .55) * 14 % 1 - .5) * 2 - .3) * (z < 1.24)); return mz(c, CORAL, linea(z - 1.518 - .10 * y, .0035))
    if mat == "chaqueta":
        c = mz(np.tile(PETROL, (len(p), 1)), PETROL2, .75 * smoothstep(1.38, 1.17, z) + .15 * r1)
        if parte == "solapa": return mz(c, PETROL2, .55 * smoothstep(.45, .0, v))
        if parte == "vivo": return c
        # canesú, costuras y pespuntes
        canesu = z - (1.445 - .06 * ax + .02 * (y > 0)); c = mz(c, hx("#2b7884"), .55 * (canesu > 0)); c = mz(c, TINTA, linea(canesu, .0016)); pes = lambda d, s: linea(d, .0011) * (((s * 95) % 1) < .62)
        c = mz(c, CREMA, .85 * pes(canesu + .008, ax)); lat = ax - (.150 - .10 * np.abs(y) * 0 + .015 * (z - 1.3)); c = mz(c, TINTA, linea(lat, .0014) * (canesu < 0)); c = mz(c, CREMA, .85 * pes(lat + .007, z) * (canesu < 0))
        # solapa cruzada: línea de cierre y broches de cobre
        f = (y < 0) & (z < 1.30); dc = x - (-.050 + .055 * smoothstep(1.22, 1.52, z)); 
        for zb in (1.275, 1.225): d = np.hypot(dc - .024, z - zb); c = mz(c, TINTA, f * (1 - smoothstep(.0105, .0115, d))); c = mz(c, COBRE, f * (1 - smoothstep(.0085, .0095, d))); c = mz(c, hx("#f1bd83"), f * (1 - smoothstep(.0025, .0035, np.hypot(dc - .0215, z - zb - .003))))
        # emblema trasero original: tres bloques en equilibrio, el mayor arriba: cargar lo imposible
        e = np.zeros(len(p), bool); X, Z = x / .088, (z - 1.325) / .088; atras = y > .02
        hexa = np.maximum(np.abs(X) * .866 + np.abs(Z) * .5, np.abs(Z)); aro = (hexa > 1.02) & (hexa < 1.20) & ~((np.abs(X) < .30) & (Z > 0)); aX = np.abs(X)
        for z0, w0 in ((-.74, .22), (-.20, .42), (.34, .62)): e |= (Z > z0) & (Z < z0 + .40) & (aX < w0)
        flecha = (np.abs(Z - (1.42 - .95 * aX)) < .115) & (aX < .34)
        c = np.where(((aro | flecha) & atras)[:, None], CREMA, c); c = np.where((e & atras)[:, None], CORAL, c); return c
    if mat == "guante":
        l = "l" if x.mean() > 0 else "r"; t, a, b = p_mano(p, l); dor = -unit(np.cross(HU[f"index_01_{l}"][0] - a, HU[f"pinky_01_{l}"][0] - a)) * (1 if l == "l" else -1); de = n @ dor
        c = mz(np.tile(hx("#3d2b2c"), (len(p), 1)), hx("#57403a"), .55 * smoothstep(.45, .75, r1)); c = mz(c, hx("#6e5144"), .8 * smoothstep(-.15, -.35, de) * (t > .15)); c = mz(c, TINTA, .9 * linea(de + .22, .05, .05) * (t > .1))
        c = mz(c, CORAL, (de > -.1) * linea(t - .34, .075, .015)); c = mz(c, TINTA, (de > -.1) * linea(np.abs(t - .34) - .088, .010, .01)); lat = (p - a) @ np.cross(unit(b - a), dor); return mz(c, CREMA, .75 * (de > .1) * linea(np.abs(lat) - .019, .0009) * (((t * 14) % 1) < .6) * (t > .44) * (t < .86))
    if mat == "lengueta": c = mz(np.tile(hx("#4a2f35"), (len(p), 1)), hx("#2b1d25"), .6 * smoothstep(.55, 1, np.abs(u - .5) * 2)); return mz(c, CORAL, v > .90)
    if mat == "forro": return mz(np.tile(CORAL, (len(p), 1)), CORAL2, .5 * smoothstep(.6, 0, v))
    if mat == "crema":
        c = mz(np.tile(CREMA, (len(p), 1)), CREMA2, .30 * r1)
        if parte == "vuelta": c = mz(c, CREMA2, .8 * smoothstep(.45, .1, v)); c = mz(c, COBRE2, .7 * linea(v - .62, .015, .02))
        if parte == "hombrera": c = mz(c, CREMA2, .6 * smoothstep(.35, .0, np.abs((v * 4) % 1 - .5) * -1 + .5))
        return c
    if mat == "coral":
        c = mz(np.tile(CORAL, (len(p), 1)), CORAL2, .22 * r1)
        if parte == "faja": k = (v * 4 + u) % 1; c = mz(c, CORAL2, .75 * smoothstep(.72, 1., k)); c = mz(c, hx("#f4a05c"), linea(((v * 4 + u) * 1 % 1) - .30, .035, .02))
        if parte == "cola":
            c = mz(c, CORAL2, .65 * smoothstep(.25, 0, v)); borde = np.minimum(u, 1 - u); c = mz(c, hx("#f4a05c"), linea(borde - .10, .022, .01))
            for a, g in ((.80, .012), (.84, .020), (.89, .012)): c = mz(c, CREMA, linea(v - a, g, .004))
            c = mz(c, CORAL2, (v > .945) * (((u * 9) % 1) < .28))
        if parte == "hombrera": c = mz(c, CORAL2, .5 * smoothstep(.30, .0, 1 - v))
        return c
    if mat == "hombrera":
        c = mz(np.tile(hx("#286f7b"), (len(p), 1)), PETROL2, .75 * smoothstep(.55, .0, v)); c = mz(c, TINTA, .85 * linea(((u - .5) * 5 + v * 3.2) % 1 - .5, .035, .03)); c = mz(c, TINTA, .85 * linea(((u - .5) * 5 - v * 3.2) % 1 - .5, .035, .03))
        X, Z = (u - .5) / .16, (v - .62) / .22; d = np.maximum(np.abs(X) * .866 + np.abs(Z) * .5, np.abs(Z)); c = np.where((d < 1.05)[:, None], TINTA, c); c = np.where((d < .92)[:, None], CREMA, c)
        for z0, w0 in ((.62, .62), (.10, .44), (-.42, .26)): c = np.where(((np.abs(Z - z0 + .16) < .19) & (np.abs(X) < w0) & (d < .95))[:, None], CORAL, c)
        return c
    if mat == "pantalon":
        c = mz(np.tile(ARENA, (len(p), 1)), ARENA2, .18 * r1 + .55 * smoothstep(.50, .34, z)); s = np.where(x > 0, 1, -1); cx = np.interp(z, [.075, .543, .974], [.209, .151, .113]); dx = ax - cx
        lado = (np.abs(y + .015 - .03 * (z - .5)) < .016) & (dx > 0); bl = np.abs(np.abs(y + .015 - .03 * (z - .5)) - .016) < .0016
        c = np.where((lado & (z < .95))[:, None], PETROL, c); c = np.where((bl & (dx > 0) & (z < .95))[:, None], TINTA, c)
        # refuerzo de rodilla
        rx = np.abs(dx) / .062 + 9 * (parte != "rodillera"); rz = np.abs(z - .555) / .098; d = np.maximum(np.maximum(rx, rz), (rx + rz) * .68); f = y < -.02
        c = mz(c, hx("#b7905c"), f * (d < 1)); c = mz(c, TINTA, .85 * f * linea(d - 1, .055, .02)); c = mz(c, CREMA, .8 * f * linea(d - .84, .013, .012) * (((rx * 9 + rz * 9) % 1) < .6))
        for k in (-.4, .4): c = mz(c, ARENA2 * .8, .8 * f * (d < .82) * linea((z - .555) / .105 - k, .02, .02))
        b = np.abs(z - (.90 - .55 * (np.abs(y + .02)))) ; c = mz(c, TINTA, .75 * linea(b, .0015) * (dx > .02) * (y < .0) * (z > .84)); c = mz(c, TINTA, .55 * linea(x, .0016) * (z > .8)); return c
    if mat == "bota":
        c = mz(np.tile(BOTA, (len(p), 1)), hx("#4d4552"), .6 * smoothstep(.45, .8, r1))
        if parte == "empeine": c = np.where((v > .70)[:, None], mz(np.tile(COBRE, (len(p), 1)), COBRE2, .5 * smoothstep(.78, .70, v)), c); c = mz(c, TINTA, linea(v - .70, .010, .006)); c = mz(c, CREMA, .7 * linea(v - .665, .006, .005) * (((u * 40) % 1) < .6));
        else: c = mz(c, CORAL, .95 * linea(z - .245, .006, .001))
        return c
    if mat == "suela": c = mz(np.tile(hx("#cbb18a"), (len(p), 1)), hx("#77603f"), .85 * smoothstep(.016, .009, z)); return mz(c, TINTA, linea(z - .0205, .0014))
    if mat == "cuero": c = mz(np.tile(CUERO, (len(p), 1)), CUERO * 1.5, .5 * r1); return mz(c, CUERO * .6, linea((v * 1.0) - .9, .02, .01)) if parte == "guante" else c
    if mat == "venda": k = (v * 8.5 + u) % 1; c = mz(np.tile(CREMA, (len(p), 1)), CREMA2, .85 * smoothstep(.62, 1.0, k) + .20 * r1); return mz(c, hx("#8d7558"), smoothstep(.955, .985, k))
    if mat == "cobre": c = mz(np.tile(COBRE, (len(p), 1)), COBRE2, .55 * smoothstep(.4, .75, r1)); return mz(mz(c, COBRE2 * .7, linea(np.abs(v - .5) - .20, .02, .02)), hx("#f3c08a"), .8 * linea(v - .62, .05, .05)) if parte == "aro" else c
    if mat == "pelo":     # u = 10 * tono + posición a lo ancho del mechón; v = de raíz a punta
        k = np.floor(u / 10 + 1e-6) / 20; s = np.clip(u - k * 200, 0, 1); cob = (k > 1.5) & (k < 4); base = k > 4; t = v; c = mz(np.tile(hx("#0f2a35"), (len(p), 1)), hx("#1f5560"), np.clip((k - .25) * 1.1, 0, .5) + .5 * smoothstep(.15, .85, t)); c = mz(c, hx("#3c8a8f"), .60 * smoothstep(.72, 1, t))
        cb = mz(np.tile(hx("#a4512a"), (len(p), 1)), hx("#f0a05a"), smoothstep(.05, .7, t)); c = np.where(cob[:, None], cb, c)
        f = np.zeros(len(p))                          # hebras de tinta que siguen el mechón y mueren antes de la punta
        for s0, a, b, g in ((.16, .10, .74, .030), (.32, .34, .90, .036), (.62, .20, .82, .032)): f = np.maximum(f, (1 - smoothstep(g * .4, g, np.abs(s - s0))) * smoothstep(a, a + .12, t) * smoothstep(b, b - .16, t))
        c = mz(c, np.where(cob[:, None], hx("#7c3517"), hx("#0b222c")), .50 * f); return np.where(base[:, None], hx("#12303b"), c)
    return np.tile(np.array([1, 0, 1.]), (len(p), 1))

# ---------- unir partes ----------
cu = D["partes"]
V, F, PA, NO, W, idp, of = [], [], [], [], [], [], 0
for i, p in enumerate(cu):
    q = Pieza("", p["V"], p["F"]); V.append(p["V"]); F += [tuple(a + of for a in f) for f in p["F"]]; idp += [i] * len(p["F"]); PA.append(p["P"]); W.append(p["W"]); n = p["N"] if p["N"] is not None else q.normales(); NO.append(n); of += len(p["V"])
V, PA, W, NO, idp = np.concatenate(V), np.concatenate(PA), np.concatenate(W), np.concatenate(NO), np.array(idp)
vp = np.concatenate([[i] * len(p["V"]) for i, p in enumerate(cu)])
# ---------- UV: proyección por islas y empaquetado en Blender ----------
bpy.ops.wm.read_factory_settings(use_empty=True)
m = bpy.data.meshes.new("h"); m.from_pydata(V.tolist(), [], F); o = bpy.data.objects.new("h", m); bpy.context.scene.collection.objects.link(o); bpy.context.view_layer.objects.active = o; o.select_set(True); m.uv_layers.new(name="UVMap")
bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.uv.smart_project(angle_limit=math.radians(72), island_margin=0, scale_to_bounds=False); bpy.ops.uv.average_islands_scale(); bpy.ops.object.mode_set(mode="OBJECT")
uv = np.zeros(len(m.loops) * 2); m.uv_layers[0].data.foreach_get("uv", uv); uv = uv.reshape(-1, 2)
esc = {"cabeza": 1.8, "oreja": 1.2, "globo": 4.5, "ceja": 1.6, "tinta": .8, "linea": .6, "pliegue": .6, "dientes": .8, "lengua": .5, "pelo": .75, "vivo": .5, "suela": .6, "ribete": .5, "cordones": .5, "ojal": .6, "hebilla": .7, "guante_mano": 1.2, "nudillera": 1.1, "forro": .5, "camiseta": .6, "cordon": .6, "correa": .6, "cana": .8, "chaqueta": 1.35, "pantalon": .85, "cola": 1.1}
nl = np.array([len(f) for f in F]); lp = np.repeat(idp, nl); uv *= np.array([esc.get(cu[i]["nombre"], 1.) for i in lp])[:, None]; m.uv_layers[0].data.foreach_set("uv", uv.ravel())
bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.uv.select_all(action="SELECT"); bpy.ops.uv.pack_islands(margin=.0022, rotate=True, scale=True); bpy.ops.object.mode_set(mode="OBJECT")
m.uv_layers[0].data.foreach_get("uv", uv2 := np.zeros(len(uv) * 2)); uv = uv2.reshape(-1, 2); print("uv", uv.min(0), uv.max(0))
# ---------- rasterizar triángulos en el atlas ----------
ini = np.concatenate([[0], np.cumsum(nl)[:-1]]); T, TL, TP = [], [], []
for f, s, i in zip(F, ini, idp):
    for k in range(1, len(f) - 1): T.append((f[0], f[k], f[k + 1])); TL.append((s, s + k, s + k + 1)); TP.append(i)
T, TL, TP = np.array(T), np.array(TL), np.array(TP); px = np.stack([uv[:, 0] * TAM, (1 - uv[:, 1]) * TAM], 1); tid = -np.ones((TAM, TAM), int); bc = np.zeros((TAM, TAM, 3), np.float32)
for i, l in enumerate(TL):
    a, b, c = px[l]; x0, y0 = np.floor(np.minimum(np.minimum(a, b), c) - 1).astype(int); x1, y1 = np.ceil(np.maximum(np.maximum(a, b), c) + 1).astype(int); x0, y0 = max(x0, 0), max(y0, 0); x1, y1 = min(x1, TAM), min(y1, TAM)
    den = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
    if abs(den) < 1e-9 or x1 <= x0 or y1 <= y0: continue
    X, Y = np.meshgrid(np.arange(x0, x1) + .5, np.arange(y0, y1) + .5); l0 = ((b[1] - c[1]) * (X - c[0]) + (c[0] - b[0]) * (Y - c[1])) / den; l1 = ((c[1] - a[1]) * (X - c[0]) + (a[0] - c[0]) * (Y - c[1])) / den; l2 = 1 - l0 - l1
    ok = np.minimum(np.minimum(l0, l1), l2) > -1e-4; sub = tid[y0:y1, x0:x1]; sub[ok] = i; bc[y0:y1, x0:x1][ok] = np.stack([l0, l1, l2], -1)[ok]
print("ocupación", (tid >= 0).mean()); img = np.zeros((TAM, TAM, 3)); yy, xx = np.nonzero(tid >= 0); t = tid[yy, xx]; b = bc[yy, xx][..., None]
pos = (V[T[t]] * b).sum(1); nor = unit((NO[T[t]] * b).sum(1)); par = (PA[T[t]] * b).sum(1); col = np.zeros_like(pos)
for i, p in enumerate(cu):
    k = TP[t] == i
    if k.any(): col[k] = pinta(p["nombre"], p["mat"], pos[k], nor[k], par[k])
img[yy, xx] = np.clip(col, 0, 1); from scipy.ndimage import distance_transform_edt
ii = distance_transform_edt(tid < 0, return_distances=False, return_indices=True); img = img[ii[0], ii[1]]; Image.fromarray((img * 255).astype(np.uint8)).resize((2048, 2048), Image.LANCZOS).save(f"{AQUI}/datos/heroe_color.png")
# ---------- oclusión por vértice ----------
B = BVHTree.FromPolygons([Vector(v) for v in V], F); rng = np.random.default_rng(1); D_ = unit(rng.normal(size=(40, 3))); ao = np.zeros(len(V))
for i in range(len(V)):
    n = NO[i]; o_ = Vector(V[i] + n * .004); d = D_ * np.sign(D_ @ n)[:, None]; w_ = d @ n; w_ = w_ / w_.sum(); h = 0
    for k in range(40):
        q = B.ray_cast(o_, Vector(d[k]), .22)
        if q[3] is not None: h += w_[k] * (1 - (q[3] / .22) ** .6)
    ao[i] = 1 - h
br = {"ojo": .5, "tinta": .6, "linea": .6, "ceja": .6, "diente": .4, "lengua": .4, "pelo": .8, "cobre": 1., "cuero": .45, "bota": .45, "piel": .18, "hombrera": .35, "guante": .4, "coral": .1}; gl = np.array([br.get(cu[i]["mat"], .0) for i in vp]); gr = np.array([cu[i]["grosor"] for i in vp])
E = vecinos(F, len(V)); g = np.maximum(np.bincount(E.ravel(), minlength=len(V)), 1); ao = np.nan_to_num(ao, nan=.7)
for _ in range(5): m_ = np.bincount(E[:, 0], ao[E[:, 1]], len(V)) + np.bincount(E[:, 1], ao[E[:, 0]], len(V)); ao = ao * .5 + m_ / g * .5       # sin ruido de muestreo: manchas limpias
color = np.stack([ao, gl, gr], 1); print("oclusión media", ao.mean())

ao_ = color[:, 0]; pe = np.array([p["mat"] == "pelo" for p in cu])[vp]; ao_[pe] = np.maximum(ao_[pe], .30 + .7 * PA[pe, 1])      # el pelo solo se oscurece en la raíz
ao_[np.isin(vp, [i for i, p in enumerate(cu) if p["mat"] in ROSTRO])] = 1
MF = {k: np.concatenate([p["M"][k] if "M" in p else np.zeros_like(p["V"]) for p in cu]) for k in ("parpadeo", "enojo", "dientes", "grito")}
cara = np.array(["M" in p or p["nombre"] == "oreja" for p in cu])[vp]
pickle.dump(dict(V=V, F=F, uv=uv, N=NO, W=W, color=color, formas=MF, cara=cara, huesos=D["huesos"]), open(f"{AQUI}/datos/heroe_pintado.pkl", "wb"))
