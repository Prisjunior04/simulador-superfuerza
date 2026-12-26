"""Paso 9: módulos del mundo abierto (edificios, rascacielos, casas, industria, puerto, puentes, naturaleza y mobiliario).

    python 09_modulos.py                 todos los paquetes
    python 09_modulos.py ciudad natura   solo esos paquetes

Usa las mismas herramientas de modelado que la plaza (05_plaza.py): misma escala, paleta y nivel de detalle.
Cada módulo se modela en el origen, con la fachada hacia -Y, y sale con hasta tres niveles de detalle:
"nombre", "nombre_1" (media distancia) y "nombre_2" (silueta lejana). El sufijo "_h" es el follaje.
Salida: assets/mundo/mod_<paquete>.glb y datos/modulos_<paquete>.json (tamaño, distancias y colisiones; los reúne 11_mundo.py).
"""
import os, sys, math, json
AQUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, AQUI)
_s = open(f"{AQUI}/05_plaza.py", encoding="utf8").read(); _c = lambda a, b: _s[(_s.index(a) if a else 0):_s.index(b)]
# de 05_plaza.py se toman las definiciones, no la plaza: herramientas, fachadas, mobiliario y paso a Blender
_g = globals(); exec(compile(_c(None, "# =============================================================== SUELOS"), "05_plaza.py", "exec"), _g)
H = 0.; BORDE = hx("#c9c3bb")
exec(compile(_c("# =============================================================== FACHADAS", "# norte (la fachada mira a -Y)"), "05_plaza.py", "exec"), _g)
exec(compile(_c("PROTO = {} ", "# tonos: 0 blanco"), "05_plaza.py", "exec"), _g)
exec(compile(_c("# =============================================================== CONSTRUCCIÓN EN BLENDER", "suelo = objeto("), "05_plaza.py", "exec"), _g)
SAL = f"{AQUI}/../assets/mundo"; os.makedirs(SAL, exist_ok=True)
PEDIDO = [a for a in sys.argv[1:] if not a.startswith("-")]
# una sola textura en capas para todo: el número de capa viaja en el alfa del color de vértice
CAPA = dict(liso=0, revoque=1, ladrillo=2, teja=3, madera=4, letreros=5, vidrio=7, farol=8, chapa=9, cortina=10, lejos=11, adoquin=12)
BLANCO = hx("#f6f1e6"); GRISH = hx("#b9b7b4"); OSC = hx("#3a4450")
MOD = {}; DETALLE = 0
def modulo(paquete, nombre, fn, col=(), lod=(60, 190), lejos=9e9, niveles=2, semilla=3, ao=True, uno=None):
    """fn(L, d) modela en el origen para el nivel d; col = colisiones o función; lod = cambios de nivel; lejos = distancia a la que deja de dibujarse."""
    MOD[nombre] = dict(p=paquete, fn=fn, col=col, lod=lod, lejos=lejos, n=niveles, s=semilla, ao=ao)
def cj(x, y, w, d, z0, z1, tipo=0, a=0, b=0, rot=0): return [x, y, w / 2, d / 2, z0, z1, rot, tipo, a, b]      # caja transitable; tipo 1 = pretil, 2 = cubierta inclinada, 3 = rampa
def cc(x, y, r, z0, z1, pisa=1): return [x, y, r, z0, z1, pisa]
# ------------------------------------------------------------------ versiones ligeras de las piezas de fachada
_det = {k: _g[k] for k in ("ventana", "muro", "balcon", "toldo", "cornisa", "fronton", "persianas", "letrero", "aire", "maceta", "masa", "ropa", "banderola", "varilla", "caja", "torno")}
def _ventana1(L, M, u0, u1, z0, z1, muro, cm, marco, prof=.2, estilo=None, arco=False):
    L.cara("liso", [M(u0 - .08, .03, z0 - .08), M(u1 + .08, .03, z0 - .08), M(u1 + .08, .03, z1 + .06), M(u0 - .08, .03, z1 + .06)], np.asarray(marco) * .97); m = (u0 + u1) / 2
    for a, b in ((u0 + .05, m - .03), (m + .03, u1 - .05)): L.cara("vidrio", [M(a, .06, z0 + .05), M(b, .06, z0 + .05), M(b, .06, z1 - .05), M(a, .06, z1 - .05)], VID[rng.integers(3)], [(0, 0), (.5, 0), (.5, 1), (0, 1)])
def _muro1(L, M, W, z0, z1, huecos, mat, col):
    for a, b in ((z0, min(z1, z0 + 2.4)), (min(z1, z0 + 2.4), z1)):
        if b - a < .05: continue
        k = lambda z: np.array(col) * (.84 + .16 * min(1, max(0, (z - .2) / 2.2))); L.cara(mat, [M(0, 0, a), M(W, 0, a), M(W, 0, b), M(0, 0, b)], [k(a), k(a), k(b), k(b)], np.array([(0, a), (W, a), (W, b), (0, b)]) / (1.55 if mat == "ladrillo" else 4.))
def _balcon1(M, u, z, an, col):
    _det["caja"](E, "liso", M, (u, .45, z - .14), (an, .90, .14), col * .95); _det["caja"](E, "liso", M, (u, .84, z + .1), (an, .04, .84), HIERRO * 1.5, sin=("t",)); [_det["caja"](E, "liso", M, (u + s * an / 2, .43, z + .1), (.04, .86, .84), HIERRO * 1.5) for s in (-1, 1)]
def _toldo1(M, u, z, an, c1, c2, sal=1.25, cai=.55):
    n = 7; w = an / n
    for i in range(n):
        a = u - an / 2 + i * w; c_ = c1 if i % 2 == 0 else c2; E.cara("liso", [M(a, sal, z - cai), M(a + w, sal, z - cai), M(a + w, .02, z), M(a, .02, z)], c_); E.cara("liso", [M(a, sal, z - cai - .2), M(a + w, sal, z - cai - .2), M(a + w, sal, z - cai), M(a, sal, z - cai)], c_ * .95)
    E.cara("liso", [M(u - an / 2, .02, z - .02), M(u + an / 2, .02, z - .02), M(u + an / 2, sal, z - cai - .02), M(u - an / 2, sal, z - cai - .02)], c1 * .6)
def _cornisa1(M, W, z, marco, tipo="clasica"): _det["caja"](E, "liso", M, (W / 2, .16, z - .30), (W + .6, .46, .42), marco, sin=("t",))
def _nada(*a, **k): pass
def _caja1(L, mat, M, c, t, col, bisel=0, sin=(), uvk=1.):
    if max(t) < .55: return
    _det["caja"](L, mat, M, c, t, col, 0, sin)
def _varilla1(L, mat, p0, p1, r, col, n=5): _det["varilla"](L, mat, p0, p1, r, col, 3) if r >= .045 else None
def _torno1(L, mat, M, c, perfil, n, col, tapa=True): _det["torno"](L, mat, M, c, perfil, max(6, n // 2), col, tapa)
def _masa1(k, c, r, n, tam, cols, celda=0, achata=1.): _det["masa"](k, c, r, max(2, n // 4), tam * 1.7, cols, celda, achata) if r > .5 else None
def nivel(d):
    global DETALLE; DETALLE = d; _g.update(_det)
    if d: _g.update(ventana=_ventana1, muro=_muro1, balcon=_balcon1, toldo=_toldo1, cornisa=_cornisa1, fronton=_nada, persianas=_nada, letrero=_det["letrero"] if d < 2 else _nada, aire=_nada, maceta=_nada, ropa=_nada, banderola=_nada, caja=_caja1, varilla=_varilla1, torno=_torno1, masa=_masa1)
# ------------------------------------------------------------------ EDIFICIOS DE CALLE: los de la plaza, como módulos
def silueta(L, W, D_, h, col, nv, pb, alto, techo="plano", atico=0, marco=CREMA, base=None):
    """Nivel 2: un volumen con las ventanas dibujadas por el sombreador, y la cubierta que da la silueta."""
    M = Marco((-W / 2, -D_ / 2, 0)); lados = ((M, W, nv), (Marco(M(W, 0, 0), 90), D_, max(1, int(D_ / 3.2))), (Marco(M(W, -D_, 0), 180), W, nv), (Marco(M(0, -D_, 0), -90), D_, max(1, int(D_ / 3.2))))
    def cuerpo(LL, z0, z1, off):
        for K, w, n_ in LL: L.cara("lejos", [K(0, 0, z0), K(w, 0, z0), K(w, 0, z1), K(0, 0, z1)], col, [(0, (z0 - off) / alto), (n_, (z0 - off) / alto), (n_, (z1 - off) / alto), (0, (z1 - off) / alto)])
    if pb: [L.cara("liso", [K(0, 0, 0), K(w, 0, 0), K(w, 0, pb), K(0, 0, pb)], (np.array(base) if base is not None else np.array(col) * .8) * (.8 if K is not M else 1)) for K, w, _ in lados]
    cuerpo(lados, pb, h, pb); E0 = _g["E"]; _g["E"] = L
    if techo == "mansarda": mansarda(M, W, D_, h, 0, 1, PIZARRA, marco)
    elif techo == "tejado": tejado(M, W, D_, h, BARRO)
    else:
        _det["caja"](L, "liso", M, (W / 2, -D_ / 2, h), (W + .5, D_ + .5, .8), np.array(marco) * .92, sin=("b",))
        if atico: A = Marco(M(1.1, -1.7, 0)); wa = W - 2.2; da = D_ - 1.7; za = h + atico * alto; L.cara("lejos", [A(0, 0, h), A(wa, 0, h), A(wa, 0, za), A(0, 0, za)], col, [(0, 0), (nv - 1, 0), (nv - 1, atico), (0, atico)]); _det["caja"](L, "liso", A, (wa / 2, -da / 2, h), (wa, da, za - h + .7), np.array(col) * .95, sin=("f",))
    _g["E"] = E0
def calle(nombre, W, D_, pisos, col, paquete="ciudad", semilla=1, **K):
    alto, pb = K.get("alto", 3.25), K.get("pb", 4.1); tope = pb + pisos * alto; techo = K.get("techo", "agua"); at = K.get("atico", 0); nv = K.get("vanos") or max(2, round(W / 2.3))
    def fn(L, d):
        if d == 2: return silueta(L, W, D_, tope, col, nv, pb, alto, techo, at, base=K["tienda"][1] if K.get("tienda") else None)
        g, _g["E"] = _g["E"], L; k = dict(K); k["laterales"] = K.get("laterales", 1); k["sillares"] = K.get("sillares", True) and d == 0; edificio((-W / 2, -D_ / 2), 0, W, D_, pisos, col, **k); _g["E"] = g
    c = [cj(0, 0, W, D_, 0, tope + .14, 2, 1.15, 2.7) if techo == "mansarda" else cj(0, 0, W, D_, 0, tope + .16, 2, min(W, D_) / 2, min(W, D_) * .34) if techo == "tejado" else cj(0, 0, W, D_, 0, tope + .15, 1, .8)]
    if at: c.append(cj(0, .85, W - 2.2, D_ - 1.7, 0, tope + .25 + at * alto, 1, .7))
    modulo(paquete, nombre, fn, c, (55, 170), semilla=semilla)
T_ = dict(cafe=(0, hx("#1f4b56"), PETROL), pan=(1, hx("#8c4030"), CORAL), taller=(2, VINO, CORAL), flor=(3, hx("#38604c"), hx("#4c8a66")), libro=(4, hx("#33426a"), hx("#41588f")), radio=(5, hx("#6d4420"), MIEL))
# casco antiguo
calle("viejo_a", 9, 12, 4, OCRE, semilla=11, tienda=T_["pan"], balc={(1, 0), (1, 2), (3, 1)}, techo="agua", acento=PETROL, front="tri", bandera=1)
calle("viejo_b", 8, 12, 2, ROSADO, semilla=12, tienda=T_["flor"], balc={(1, 0)}, techo="tejado", acento=VDE, postigos=1)
calle("viejo_c", 9.6, 12, 5, AZUL, semilla=13, tienda=T_["cafe"], mira=(1,), techo="mansarda", acento=MAR, front="recto", bandera=0)
calle("viejo_d", 8, 12, 3, LADR, semilla=14, mat="ladrillo", tienda=T_["libro"], balc={(0, 1), (2, 1)}, techo="mansarda", acento=PETROL, corn="dentada", front="arco")
calle("viejo_e", 9, 12, 1, HUESO, semilla=15, tienda=T_["radio"], balc={(1, 0), (2, 0)}, techo="jardin", acento=CORAL, postigos=1)
calle("viejo_f", 9.6, 12, 3, SALV, semilla=16, corrido={1}, techo="caseta", acento=CORAL, front="arco", atico=1)
calle("viejo_g", 8, 12, 4, TERRA, semilla=17, tienda=T_["taller"], balc={(1, 1), (1, 2), (2, 0)}, techo="cartel", acento=hx("#f0d9a8"), front="tri", bandera=2)
calle("viejo_h", 9, 12, 1, LADR, semilla=18, mat="ladrillo", tienda=T_["cafe"], techo="agua", acento=VDE, corn="dentada", front="arco")
# barrio moderno (paseo de la costa)
calle("costa_a", 13, 13, 5, BLANCO, semilla=21, corrido={0, 1, 2, 3, 4}, techo="jardin", acento=PETROL, corn="simple", sillares=False, postigos=0, tienda=T_["cafe"])
calle("costa_b", 12, 13, 3, hx("#f3d9c9"), semilla=22, corrido={0, 2}, techo="caseta", acento=CORAL, corn="simple", sillares=False, atico=1, tienda=T_["radio"])
calle("costa_c", 14, 13, 7, hx("#d7e8ea"), semilla=23, corrido={1, 3, 5}, balc={(0, 2), (5, 2), (0, 4), (5, 4)}, techo="agua", acento=MAR, corn="simple", sillares=False, atico=2)
calle("costa_d", 12, 12, 1, hx("#f6e3b0"), semilla=24, corrido={0}, techo="jardin", acento=PETROL, corn="simple", sillares=False, tienda=T_["flor"])
# ladrillo alto, transición al centro
calle("alto_a", 15, 15, 9, hx("#b9604a"), "centro", 31, mat="ladrillo", tienda=T_["libro"], corrido={8}, balc={(1, 3), (5, 3), (1, 6), (5, 6)}, techo="agua", corn="dentada", front="recto", atico=1, postigos=0)
calle("alto_b", 14, 15, 7, hx("#e6cfa6"), "centro", 32, tienda=T_["taller"], corrido={0, 6}, mira=(1, 4), techo="caseta", acento=PETROL, front="tri", atico=2, postigos=0)
# ------------------------------------------------------------------ RASCACIELOS
def fachada(L, K, w, z0, z1, alto, paso, d, vid, pil, est="cortina", sal=.35):
    """Paño de torre: vidrio con montantes (cortina) o pilares de piedra con ventanas (piedra)."""
    n, f = max(1, round(w / paso)), max(1, round((z1 - z0) / alto)); pil = np.array(pil); h = (z1 - z0) / f
    if d == 2: L.cara("cortina" if est == "cortina" else "lejos", [K(0, 0, z0), K(w, 0, z0), K(w, 0, z1), K(0, 0, z1)], vid if est == "cortina" else pil, [(0, 0), (n, 0), (n, f), (0, f)]); return
    if est == "cortina":
        L.cara("cortina", [K(0, 0, z0), K(w, 0, z0), K(w, 0, z1), K(0, 0, z1)], vid, [(0, 0), (n, 0), (n, f), (0, f)])
        if d == 0:
            for i in range(f + 1): _det["caja"](L, "liso", K, (w / 2, .10, z0 + i * h - .28), (w, .20, .56), pil * .96, sin=("t",))
            for i in range(n + 1): _det["caja"](L, "liso", K, (i * w / n, .16, z0), (.14 if i % 3 else .30, .32, z1 - z0), pil, sin=("t", "b"))
    else:
        L.cara("revoque", [K(0, 0, z0), K(w, 0, z0), K(w, 0, z1), K(0, 0, z1)], pil * .90, np.array([(0, z0), (w, z0), (w, z1), (0, z1)]) / 4); a = w / n
        for i in range(n):
            u = (i + .5) * a
            for p in range(f):
                z = z0 + p * h; q = VID[(i * 7 + p * 3) % 3] * (.8 + .25 * ((i * 5 + p * 11) % 4) / 3); L.cara("vidrio", [K(u - a * .30, .05, z + h * .24), K(u + a * .30, .05, z + h * .24), K(u + a * .30, .05, z + h * .86), K(u - a * .30, .05, z + h * .86)], q, [(0, 0), (1, 0), (1, 1), (0, 1)])
                if d == 0: _det["caja"](L, "liso", K, (u, .12, z + h * .12), (a * .70, .22, h * .10), pil * 1.05, sin=("t",)); _det["caja"](L, "liso", K, (u, .08, z + h * .24), (.07, .06, h * .62), pil, sin=("t", "s", "b"))
        for i in range(n + 1): _det["caja"](L, "liso" if d else "revoque", K, (min(w - .2, max(.2, i * a)), sal / 2, z0), (a * .24, sal, z1 - z0 + .3), pil * 1.04, sin=("t", "b") if d == 0 else ("t", "b", "s"))
def cuerpo(L, x, y, w, d_, z0, z1, d, alto=3.6, paso=2.4, vid=hx("#8fc6d8"), pil=BLANCO, est="cortina", rot=0, techo=True):
    M = Marco((x, y, 0), rot); O_ = Marco(M(-w / 2, d_ / 2, 0), rot)
    for K, l in ((O_, w), (Marco(M(w / 2, d_ / 2, 0), rot + 90), d_), (Marco(M(w / 2, -d_ / 2, 0), rot + 180), w), (Marco(M(-w / 2, -d_ / 2, 0), rot - 90), d_)): fachada(L, K, l, z0, z1, alto, paso, d, vid, pil, est)
    if techo:
        L.cara("revoque", [M(-w / 2, -d_ / 2, z1), M(w / 2, -d_ / 2, z1), M(w / 2, d_ / 2, z1), M(-w / 2, d_ / 2, z1)][::-1], hx("#a59a92"))
        for u, v, a, b in ((0, d_ / 2, w + .7, .5), (0, -d_ / 2, w + .7, .5), (w / 2, 0, .5, d_ + .7), (-w / 2, 0, .5, d_ + .7)): _det["caja"](L, "liso", M, (u, v, z1 - .5), (a, b, 1.4), np.array(pil) * .94)
def vestibulo(L, w, d_, d, h=6.2, pil=BLANCO, vid=hx("#7fb7c6"), ac=PETROL):
    """Planta baja alta y transparente con pórtico: es lo que se ve de una torre desde la acera."""
    cuerpo(L, 0, 0, w - 2.4, d_ - 2.4, 0, h, d, h / 2, 2.0, vid, np.array(pil) * .9, techo=False); W0_ = Marco((0, 0, 0)); _det["caja"](L, "revoque", W0_, (0, 0, h - .5), (w + .4, d_ + .4, .9), np.array(pil))
    if d < 2:
        nx, ny = max(2, round(w / 6)), max(2, round(d_ / 6)); P = {(-w / 2 + .6 + i * (w - 1.2) / nx, s * (d_ / 2 - .6)) for i in range(nx + 1) for s in (-1, 1)} | {(s * (w / 2 - .6), -d_ / 2 + .6 + i * (d_ - 1.2) / ny) for i in range(ny + 1) for s in (-1, 1)}
        for x, y in sorted(P): _det["caja"](L, "revoque", W0_, (x, -y, 0), (.9, .9, h - .5), np.array(pil) * 1.02, .06 if d == 0 else 0, sin=("t", "b"))
    if d == 0:
        _det["caja"](L, "liso", W0_, (0, d_ / 2 + 1.2, 3.2), (7, 3.4, .22), np.array(ac)); _det["caja"](L, "liso", W0_, (0, d_ / 2 + 1.2, 3.42), (7.2, 3.6, .08), CREMA)
        for s in (-1, 1): _det["varilla"](L, "liso", (s * 3.2, -d_ / 2 - 2.7, 0), (s * 3.2, -d_ / 2 - 2.7, 3.2), .07, HIERRO, 6); _det["torno"](L, "liso", W0_, (s * 4.6, d_ / 2 + 1.6, 0), [(.55, 0), (.75, .8), (.62, .8), (.6, .7)], 12, CREMA); masa("hojas", (s * 4.6, -d_ / 2 - 1.6, 1.25), .7, 16, .9, VERDE, 0, .9)
        for s in (-.9, .9): L.cara("vidrio", [(s - .8, -d_ / 2 + 1.12, .05), (s + .8, -d_ / 2 + 1.12, .05), (s + .8, -d_ / 2 + 1.12, 2.7), (s - .8, -d_ / 2 + 1.12, 2.7)], VID[2], [(0, 0), (1, 0), (1, 1), (0, 1)]); _det["caja"](L, "liso", W0_, (s, d_ / 2 - 1.08, 2.7), (1.8, .12, .12), HIERRO)
def maquinas(L, x, y, z, d, w=5):
    if d == 2: return
    M = Marco((x, y, z)); _det["caja"](L, "chapa", M, (0, 0, 0), (w, w * .6, 1.9), hx("#c8ccca")); _det["caja"](L, "liso", M, (w * .1, w * .55, 0), (w * .5, w * .4, 1.3), hx("#98a2a6")); [_det["torno"](L, "liso", M, (u, 0, 1.9), [(.6, 0), (.6, .3), (.5, .32)], 10, HIERRO) for u in (-w * .25, w * .25)] if d == 0 else None
CIELO, HUMO, AMBAR, NOCHE = hx("#9fd0e0"), hx("#7ba6bb"), hx("#e0b27c"), hx("#5f87a6")
def t_deco(L, d):
    p, W0_ = hx("#efdcb8"), Marco((0, 0, 0)); vestibulo(L, 30, 28, d, 6.5, p, ac=VINO); cuerpo(L, 0, 0, 30, 28, 6.5, 53.3, d, 3.6, 2.7, pil=p, est="piedra"); cuerpo(L, 0, 0, 23, 21, 53.3, 96.5, d, 3.6, 2.7, pil=p, est="piedra"); cuerpo(L, 0, 0, 15, 14, 96.5, 125.3, d, 3.6, 2.7, pil=p, est="piedra")
    for i, (w, h) in enumerate(((12, 3), (9, 3.4), (6, 4), (3.4, 5))): z = 125.3 + sum((3, 3.4, 4, 5)[:i]); _det["caja"](L, "liso", W0_, (0, 0, z), (w, w, h), p * (1.05 - i * .03)); [_det["caja"](L, "liso", Marco((0, 0, 0), a), (0, w / 2, z), (w * .3, .3, h + .9), hx("#d9a441")) for a in (0, 90, 180, 270)]
    _det["torno"](L, "liso", W0_, (0, 0, 140.7), [(1.2, 0), (.5, 6), (.25, 14), (.05, 24)], 8, hx("#d9a441"))
    if d < 2: [_det["caja"](L, "liso", Marco((0, 0, 0), a), (u, 11.2 if z > 60 else 14.6, z), (1.2, .9, 4.2), hx("#d9a441")) for a in (0, 180) for u in (-7, 0, 7) for z in (50.5, 93.6)]
modulo("centro", "torre_deco", t_deco, [cj(0, 0, 30, 28, 0, 53.3, 1, .9), cj(0, 0, 23, 21, 0, 96.5, 1, .9), cj(0, 0, 15, 14, 0, 125.3), cj(0, 0, 9, 9, 0, 131.7), cj(0, 0, 3.4, 3.4, 0, 140.7)], (110, 330))
def t_sesgo(L, d):
    vestibulo(L, 27, 27, d, 6.4, BLANCO); cuerpo(L, 0, 0, 27, 27, 6.4, 85.6, d, 3.6, 2.25, CIELO, BLANCO, techo=False); a, z, t = 13.5, 85.6, 24; P = [np.array(p, float) for p in ((-a, -a, z), (a, -a, z), (a, a, z), (-a, a, z))]; Q = [P[0] + [0, 0, 2], P[1] + [0, 0, t], P[2] + [0, 0, t], P[3] + [0, 0, 2]]; o = np.array([0, 0, z]); f = t / 3.6
    cuad(L, "cortina", [Q[0], Q[1], Q[2], Q[3]], CIELO * 1.05, o + [-30, 0, 90], [(0, 0), (12, 0), (12, 12), (0, 12)]); cuad(L, "cortina", [P[1], P[2], Q[2], Q[1]], CIELO, o + [90, 0, 0], [(0, 0), (12, 0), (12, f), (0, f)]); cuad(L, "cortina", [P[0], P[1], Q[1], Q[0]], CIELO, o + [0, -90, 0], [(0, 0), (12, 0), (12, f), (0, .55)]); cuad(L, "cortina", [P[3], P[2], Q[2], Q[3]], CIELO, o + [0, 90, 0], [(0, 0), (12, 0), (12, f), (0, .55)]); cuad(L, "cortina", [P[0], P[3], Q[3], Q[0]], CIELO, o + [-90, 0, 0], [(0, 0), (12, 0), (12, .55), (0, .55)])
    if d < 2: [_det["varilla"](L, "liso", p, q, .32, BLANCO, 4) for p, q in ((Q[0], Q[1]), (Q[1], Q[2]), (Q[2], Q[3]), (Q[3], Q[0]), (P[1], Q[1]), (P[2], Q[2]))]
    _det["varilla"](L, "liso", Q[1] * [.9, 0, 1], Q[1] * [.9, 0, 1] + [0, 0, 16], .22, HIERRO, 5)
modulo("centro", "torre_sesgo", t_sesgo, [cj(0, 0, 27, 27, 0, 87.6, 3, 22, 1)], (110, 330))
def t_cilindro(L, d):
    n = 20 if d < 2 else 12; R = 14; M0_ = Marco((0, 0, 0)); la = 2 * R * math.tan(math.pi / n)
    for i in range(n):
        a = 360 * i / n; Q = Marco((0, 0, 0), a); K = Marco(Q.v * R - Q.u * la / 2, a); fachada(L, K, la, 7, 75.4, 3.8, la / 2, d if d != 1 else 1, hx("#8fd0c8"), BLANCO); fachada(L, Marco(Q.v * (R - 2) - Q.u * la * .43, a), la * .86, 0, 7, 3.5, la / 2, d, hx("#7fb7c6"), BLANCO)
        if d < 2 and i % 2 == 0: p = Q.v * (R - .3); _det["varilla"](L, "liso", p, p + [0, 0, 7], .45, BLANCO, 8 if d == 0 else 4)
    for z, r, h in ((6.2, R + .5, 1.0), (75.4, R + .8, 1.4), (30, R + .5, .8), (52.6, R + .5, .8)): _det["torno"](L, "liso", M0_, (0, 0, z), [(r - .8, 0), (r, .05), (r, h), (r - .8, h)], n, BLANCO, True)
    _det["torno"](L, "cortina", M0_, (0, 0, 76.6), [(9, 0), (9, 6)], n, CIELO, False); _det["torno"](L, "liso", M0_, (0, 0, 82.6), [(9.8, 0), (9.8, .8), (6, 2.2), (0, 2.6)], n, PETROL, False); _det["torno"](L, "liso", M0_, (0, 0, 85), [(.4, 0), (.2, 10), (0, 14)], 6, HIERRO, False)
modulo("centro", "torre_cilindro", t_cilindro, dict(b=[], c=[cc(0, 0, 14.2, 0, 76.8), cc(0, 0, 9.4, 0, 84)]), (110, 330))
def t_terrazas(L, d):
    M0_ = Marco((0, 0, 0)); vestibulo(L, 34, 30, d, 6, hx("#f1e7d6"), ac=VDE); z = 6
    for i, (w, e, x, y) in enumerate(((34, 30, 0, 0), (28, 25, -3, 2.5), (22, 20, -6, 5), (17, 15, -8.5, 7.5), (12, 11, -11, 9.5))):
        cuerpo(L, x, y, w, e, z, z + 7.2, d, 3.6, 2.4, hx("#9ccfc4"), hx("#f1e7d6")); z += 7.2
        if d < 2:
            for k in range(int(w / 2.6)): u = x - w / 2 + 1.6 + k * 2.6; _det["caja"](L, "madera", M0_, (u, -(y - e / 2 + .75), z), (2.1, .8, .8), hx("#8a5a40")); masa("hojas", (u, y - e / 2 + .75, z + 1.15), .8, 12, .95, VERDE if k % 3 else ROSA, 0, .8)
            for k in range(int(e / 2.8)): v = y - e / 2 + 2.6 + k * 2.8; _det["caja"](L, "madera", M0_, (x + w / 2 - .75, -v, z), (.8, 2.2, .8), hx("#8a5a40")) if v < y + e / 2 - 1 else None; masa("hojas", (x + w / 2 - .75, v, z + 1.15), .8, 12, .95, VERDE, 0, .8) if v < y + e / 2 - 1 else None
    maquinas(L, -11, 10, z, d, 4)
modulo("centro", "torre_terrazas", t_terrazas, [cj(x, y, w, e, 0, 13.2 + i * 7.2, 1, .8) for i, (w, e, x, y) in enumerate(((34, 30, 0, 0), (28, 25, -3, 2.5), (22, 20, -6, 5), (17, 15, -8.5, 7.5), (12, 11, -11, 9.5)))], (90, 280))
def t_gemelas(L, d):
    for s, h in ((-1, 78.6), (1, 92.4)):
        cuerpo(L, s * 13, 0, 17, 22, 6, h, d, 3.45, 2.4, HUMO, hx("#e9e4da")); cuerpo(L, s * 13, 0, 15, 20, 0, 6, d, 3, 2.1, hx("#7fb7c6"), hx("#d8d2c6"), techo=False); cuerpo(L, s * 13, 0, 11, 14, h, h + 6.9, d, 3.45, 2.4, HUMO, hx("#e9e4da")); _det["varilla"](L, "liso", (s * 13, 0, h + 6), (s * 13, 0, h + 22), .3, HIERRO, 5)
    cuerpo(L, 0, 0, 9, 8, 44, 51, d, 3.5, 2.2, CIELO, BLANCO); _det["caja"](L, "liso", Marco((0, 0, 0)), (0, 0, 43.2), (9, 8.6, .9), BLANCO)
    if d < 2: [_det["varilla"](L, "liso", (s * 4.5, y, 38), (0, y, 43.3), .28, BLANCO, 5) for s in (-1, 1) for y in (-3, 3)]
modulo("centro", "torre_gemelas", t_gemelas, [cj(-13, 0, 17, 22, 0, 78.6, 1, .9), cj(13, 0, 17, 22, 0, 92.4, 1, .9), cj(-13, 0, 11, 14, 0, 85.5), cj(13, 0, 11, 14, 0, 99.3), cj(0, 0, 9, 8, 43.2, 51, 1, .9)], (110, 330))
def t_hotel(L, d):
    M0_ = Marco((0, 0, 0)); vestibulo(L, 30, 17, d, 6, BLANCO, ac=CORAL); cuerpo(L, 0, 0, 27, 14, 6, 51, d, 3.0, 2.25, hx("#8fc6d8"), hx("#f4e7dc"))
    for p in range(15):
        z = 6 + p * 3.0; w = 30 - (.9 if p % 2 else 0); _det["caja"](L, "liso", M0_, (0, 0, z - .1), (w, 17, .28), BLANCO)
        if d < 2: [_det["caja"](L, "liso", M0_, (0, s * 8.4, z + .16), (w, .08, .92), BLANCO if p % 3 else hx("#f0b9a2"), sin=("b",)) for s in (-1, 1)]
        if d == 0: [_det["caja"](L, "liso", M0_, (u, s * 7.7, z + .1), (.12, 1.4, 2.8), hx("#f4e7dc"), sin=("t", "b", "s")) for u in np.arange(-13.5, 14, 4.5) for s in (-1, 1)]
    _det["caja"](L, "liso", M0_, (0, 0, 52), (20, 9, 3), hx("#f0b9a2")); _det["torno"](L, "vidrio", M0_, (9.5, 0, 52), [(3, 0), (3, .4)], 14, hx("#7fd3e0")); _det["caja"](L, "liso", M0_, (0, 5.2, 54.2), (14, .3, 3.2), CORAL)
modulo("centro", "torre_hotel", t_hotel, [cj(0, 0, 30, 17, 0, 6.2), cj(0, 0, 27.6, 15, 0, 52, 1, .7), cj(0, 0, 20, 9, 0, 55)], (100, 300))
def t_oficina(L, d):
    vestibulo(L, 26, 22, d, 6, hx("#d9c7ae"), ac=MIEL); cuerpo(L, 0, 0, 26, 22, 6, 38.4, d, 3.6, 2.9, pil=hx("#d6b48f"), est="piedra"); maquinas(L, -5, 2, 38.4, d, 7); maquinas(L, 6, -3, 38.4, d, 4); _det["torno"](L, "liso", Marco((8, 6, 38.4)), (0, 0, 0), [(1.8, .2), (1.8, 3.4), (0, 4.4)], 10, hx("#a8674a"))
modulo("centro", "torre_oficina", t_oficina, [cj(0, 0, 26, 22, 0, 38.4, 1, .9)], (100, 300))
def t_giro(L, d):
    M0_ = Marco((0, 0, 0)); vestibulo(L, 25, 25, d, 6, BLANCO); z = 6
    for i in range(12): cuerpo(L, 0, 0, 22, 22, z, z + 7.6, d, 3.8, 2.2, NOCHE * (1 + .012 * i), hx("#dfe7ea"), rot=i * 7.5, techo=i == 11); _det["caja"](L, "liso", Marco((0, 0, 0), i * 7.5), (0, 0, z + 7.3), (23, 23, .5), BLANCO); z += 7.8
    _det["torno"](L, "liso", M0_, (0, 0, z), [(6, 0), (5, 3), (2, 6), (.4, 9), (.1, 22)], 10, BLANCO)
modulo("centro", "torre_giro", t_giro, [cj(0, 0, 25, 25, 0, 6.4)] + [cj(0, 0, 22.6, 22.6, 6 + i * 7.8, 13.8 + i * 7.8, 0, 0, 0, i * 7.5) for i in range(12)], (110, 330))
def t_mirador(L, d):
    M0_ = Marco((0, 0, 0)); n = 20 if d == 0 else 12 if d == 1 else 8; _det["torno"](L, "revoque", M0_, (0, 0, 0), [(15, 0), (15, 5), (13.6, 5.6), (13.6, 6)], n, hx("#e9dcc6")); _det["torno"](L, "cortina", M0_, (0, 0, 1), [(15.06, 0), (15.06, 3.2)], n, CIELO, False)
    for i in range(3): a = i * 2.0944; p = [np.array([r * math.cos(a), r * math.sin(a), z]) for r, z in ((12, 6), (6, 50), (3.4, 112))]; [_det["varilla"](L, "liso", u, v, 1.1, BLANCO, 8 if d == 0 else 5) for u, v in zip(p, p[1:])]
    _det["torno"](L, "revoque", M0_, (0, 0, 6), [(3.2, 0), (2.4, 60), (2.2, 116)], n, BLANCO * .96, False)
    for z in (30, 54, 78): _det["torno"](L, "liso", M0_, (0, 0, z), [(5 - z * .02, 0), (9.2 - z * .06, .6), (9.2 - z * .06, 1.5), (4 - z * .02, 2)], n, CORAL)
    _det["torno"](L, "liso", M0_, (0, 0, 108), [(3, 0), (13, 5), (15, 6.4), (15, 7.2)], n, BLANCO, False); _det["torno"](L, "cortina", M0_, (0, 0, 115.2), [(14.2, 0), (13.6, 4.4)], n, CIELO, False); _det["torno"](L, "liso", M0_, (0, 0, 119.6), [(15.2, 0), (15.4, .8), (12, 2)], n, CORAL); _det["torno"](L, "cortina", M0_, (0, 0, 121.6), [(8, 0), (7.6, 4)], n, CIELO, False); _det["torno"](L, "liso", M0_, (0, 0, 125.6), [(8.6, 0), (8.6, .6), (3, 5), (1.2, 12), (.9, 30), (.4, 31), (.3, 48), (0, 60)], n, BLANCO)
modulo("centro", "torre_mirador", t_mirador, dict(b=[], c=[cc(0, 0, 15.1, 0, 6), cc(0, 0, 4.2, 0, 112), cc(0, 0, 15.2, 110, 121.6), cc(0, 0, 8.6, 110, 126.2), cc(0, 0, 3, 110, 131)]), (130, 420))
def t_estacion(L, d):
    M0_ = Marco((0, 0, 0)); p = hx("#e8d2ac"); g, _g["E"] = _g["E"], L; W, D_ = 54, 24; M = Marco((-W / 2, -D_ / 2, 0)); hu = [(2.2 + i * 5.2, 5.4 + i * 5.2, .1, 7.2) for i in range(10)]
    for K, w in ((M, W), (Marco(M(W, -D_, 0), 180), W)):
        muro(L, K, w, 0, 11, hu, "revoque", p); [ventana(L, K, *h, "revoque", p, hx("#7d4a34"), .5) for h in hu]; [_det["caja"](L, "revoque", K, (u, .3, 0), (.9, .6, 9.6), p * 1.05) for u in np.arange(1.2, 54, 5.2)] if d < 2 else None
    for K in (Marco(M(W, 0, 0), 90), Marco(M(0, -D_, 0), -90)): muro(L, K, D_, 0, 11, [], "revoque", p)
    cornisa(M, W, 11, CREMA); n = 12 if d < 2 else 6; A = [(-D_ / 2 * math.cos(math.pi * i / n), 9 * math.sin(math.pi * i / n)) for i in range(n + 1)]
    for (y0, z0), (y1, z1) in zip(A, A[1:]): cuad(L, "cortina" if abs((y0 + y1) / 2) < 7 else "chapa", [(-W / 2, y0, 11 + z0), (W / 2, y0, 11 + z0), (W / 2, y1, 11 + z1), (-W / 2, y1, 11 + z1)], CIELO if abs((y0 + y1) / 2) < 7 else hx("#6f9a94"), (0, (y0 + y1) * 5, 80), [(0, 0), (22, 0), (22, 1), (0, 1)])
    for s in (-1, 1): L.cara("cortina", [(s * W / 2, y, 11 + z) for y, z in A][::s], CIELO, [(y / 2.4, z / 3) for y, z in A][::s])
    _det["torno"](L, "liso", M0_, (0, D_ / 2 + .5, 0), [(0, 0)], 6, p) if False else None; _det["caja"](L, "revoque", M0_, (0, D_ / 2 + .2, 0), (11, 2.4, 15), p); q = [(math.cos(t), math.sin(t)) for t in np.linspace(0, 2 * math.pi, 20, endpoint=False)]; L.cara("liso", [(2.6 * a, -D_ / 2 - 1.42, 11.4 + 2.6 * b) for a, b in q], hx("#a8452f")); L.cara("liso", [(2.2 * a, -D_ / 2 - 1.46, 11.4 + 2.2 * b) for a, b in q], hx("#fff4dc")); [_det["varilla"](L, "liso", (0, -D_ / 2 - 1.5, 11.4), (a, -D_ / 2 - 1.5, 11.4 + b), .08, TINTA, 4) for a, b in ((1.1, .9), (-.5, 1.7))]
    L.cara("cortina", [(-3, -D_ / 2 - 1.42, .1), (3, -D_ / 2 - 1.42, .1), (3, -D_ / 2 - 1.42, 6.6), (-3, -D_ / 2 - 1.42, 6.6)], CIELO * .9, [(0, 0), (4, 0), (4, 3), (0, 3)]); _g["E"] = g
modulo("centro", "estacion", t_estacion, [cj(0, 0, 54, 24, 0, 11, 2, 9, 8.4), cj(0, -12.2, 11, 2.4, 0, 15)], (100, 300))
# ------------------------------------------------------------------ BARRIO RESIDENCIAL
def casa(nombre, W, D_, pisos, col, tj, seed, porche=True, gar=True, mat="revoque", ac=PETROL):
    alto, h = 3.0, .4 + pisos * 3.0; xg = W / 2 + 2.4
    def fn(L, d):
        g, _g["E"] = _g["E"], L; M = Marco((-W / 2, -D_ / 2, 0)); M0_ = Marco((0, 0, 0)); c_ = np.array(col)
        if d == 2: silueta(L, W, D_, h, c_, 3, 0, 3.0, "tejado", marco=CREMA); _det["caja"](L, "liso", M0_, (xg, .2, 0), (4.6, 6.6, 3.1), c_ * .92) if gar else None; _g["E"] = g; return
        _det["caja"](L, "revoque", M0_, (0, 0, 0), (W + .3, D_ + .3, .4), BORDE); nv = max(2, round(W / 2.8)); aw = W / nv; pu = nv // 2
        for K, w, n_, fr in ((M, W, nv, 1), (Marco(M(W, 0, 0), 90), D_, 2, 0), (Marco(M(W, -D_, 0), 180), W, nv, 0), (Marco(M(0, -D_, 0), -90), D_, 2, 0)):
            a = w / n_; hu = [((i + .5) * a - .62, (i + .5) * a + .62, .42 if fr and i == pu and p == 0 else .4 + p * alto + .9, .4 + p * alto + 2.35) for p in range(pisos) for i in range(n_)]; muro(L, K, w, .4, h, hu, mat, c_)
            for i, q in enumerate(hu): puerta = fr and i == pu; ventana(L, K, *q, mat, c_, CREMA if not puerta else np.array(ac)); persianas(K, q, ac) if not puerta and (i + seed) % 2 == 0 else None; (_det["caja"](L, "madera", K, ((q[0] + q[1]) / 2, .2, q[2] - .05), (1.2, .28, .24), hx("#8a5a40")), masa("hojas", K((q[0] + q[1]) / 2, .22, q[2] + .28), .34, 9, .42, ROSA, 0, .6)) if not puerta and d == 0 and (i + seed) % 3 == 0 else None
            if pisos > 1: caja(L, "liso", K, (w / 2, .04, .4 + alto - .08), (w, .1, .16), CREMA, sin=("t",))
        tejado(M, W, D_, h, tj, vuelo=.7)
        if porche:
            u = (pu + .5) * aw; _det["caja"](L, "revoque", M, (u, 1.1, 0), (3.4, 2.2, .36), BORDE); _det["caja"](L, "revoque", M, (u, 2.45, 0), (1.8, .5, .18), BORDE); [_det["caja"](L, "liso", M, (u + s * 1.5, 2.0, .36), (.18, .18, 2.5), CREMA) for s in (-1, 1)]; cuad(L, "teja", [M(u - 1.9, 2.4, 2.8), M(u + 1.9, 2.4, 2.8), M(u + 1.9, 0, 3.5), M(u - 1.9, 0, 3.5)], tj, M(u, 5, 30), [(0, 0), (2.4, 0), (2.4, 1.5), (0, 1.5)]); _det["caja"](L, "liso", M, (u, 2.35, 2.62), (3.7, .14, .2), CREMA)
        if gar:
            G_ = Marco((xg, -.2, 0)); _det["caja"](L, mat, G_, (0, 0, 0), (4.6, 6.6, 2.9), c_ * .96); _det["caja"](L, "liso", G_, (0, 0, 2.9), (5, 7, .22), CREMA); _det["caja"](L, "chapa", G_, (0, 3.3, .05), (3.4, .1, 2.35), np.array(ac) * 1.15); _det["caja"](L, "liso", G_, (0, 3.32, 2.4), (3.7, .14, .16), CREMA)
        _g["E"] = g
    c = [cj(0, 0, W, D_, 0, h, 2, min(W, D_) / 2, min(W, D_) * .34)] + ([cj(xg, -.2, 4.6, 6.6, 0, 3.12)] if gar else []) + ([cj((max(2, round(W / 2.8)) // 2 + .5) * W / max(2, round(W / 2.8)) - W / 2, -D_ / 2 - 1.1, 3.4, 2.2, 0, .36)] if porche else [])
    modulo("casas", nombre, fn, c, (55, 170), 1500, semilla=seed)
casa("casa_a", 9, 8.4, 2, hx("#f2dfb4"), BARRO, 41); casa("casa_b", 11, 8, 1, hx("#cfe0d2"), PIZARRA, 42, ac=CORAL); casa("casa_c", 8.4, 9, 2, LADR, PIZARRA, 43, mat="ladrillo", gar=False, ac=MAR); casa("casa_d", 10, 8.4, 2, hx("#c5dbe8"), hx("#a8574a"), 44, ac=hx("#e9e2d2")); casa("casa_e", 12, 9, 1, hx("#f0c9b8"), BARRO, 45, ac=VDE)
def f_seto(L, d):
    n = 26 if d == 0 else 9; [tarjeta("hojas", np.array([rng.uniform(-1.9, 1.9), rng.uniform(-.28, .28), rng.uniform(.25, 1.0)]), np.array([0, rng.choice([-.7, .7]), .5]), (.75 if d == 0 else 1.25), VERDE[i % 4] * rng.uniform(.8, 1.05), 0, [rng.normal(0, .3), rng.choice([-1, 1]), .3], rng.uniform(0, 6), .7) for i in range(n)]; _det["caja"](L, "liso", Marco((0, 0, 0)), (0, 0, 0), (3.9, .5, .95), hx("#3f6b3d"))
modulo("casas", "seto", f_seto, [cj(0, 0, 4, .7, 0, 1.15)], (30,), 260, 1)
def f_cerca(L, d):
    M = Marco((0, 0, 0)); [_det["caja"](L, "liso", M, (-1.85 + i * .335, 0, 0), (.13, .05, 1.0 + .06 * (i % 2)), CREMA) for i in range(12)] if d == 0 else _det["caja"](L, "liso", M, (0, 0, .2), (4, .04, .75), CREMA * .95); [_det["caja"](L, "liso", M, (0, -.05, z), (4, .05, .1), CREMA * .92) for z in (.3, .72)]
modulo("casas", "cerca", f_cerca, [cj(0, 0, 4, .2, 0, 1.0)], (30,), 200, 1)
# ------------------------------------------------------------------ MOBILIARIO Y CALLE
def rueda(L, x, y, z, r, an, d):
    n = 14 if d == 0 else 7; A = [2 * math.pi * i / n for i in range(n)]; P = lambda q, u, k=1.: np.array([u, y + q[0] * r * k, z + q[1] * r * k]); C = [(math.cos(a), math.sin(a)) for a in A]
    for i in range(n): a, b = C[i], C[(i + 1) % n]; cuad(L, "liso", [P(a, x - an / 2), P(b, x - an / 2), P(b, x + an / 2), P(a, x + an / 2)], hx("#33363d"), np.array([x, y, z]) + np.array([0, a[0] + b[0], a[1] + b[1]]) * 9)
    for s in (-1, 1): u = x + s * an / 2; cuad(L, "liso", [P(c, u) for c in C], hx("#2a2d34"), (u + s, y, z)); cuad(L, "liso", [P(c, u + s * .01, .62) for c in C], hx("#cfd3d6"), (u + s, y, z))
def auto(L, d, largo=4.3, an=1.82, h=1.46, cab=(-.34, .30), morro=.80, techo_col=None):
    """Carrocería por perfil lateral extruido con cantos redondeados; el color lo pone cada instancia."""
    l = largo / 2; b = np.array([1., 1, 1]); a, c = cab[0] * largo, cab[1] * largo; hb = morro
    per = [(-l + .05, .34), (-l, .55), (-l + .10, hb), (a - .25, hb + .08), (c + .45, hb + .10), (l - .10, hb + .02), (l, .60), (l - .05, .34)]; w = an / 2
    q = lambda p, s, k=1.: np.array([s * w * k, p[0], p[1]])
    for i in range(len(per)): p0, p1 = per[i], per[(i + 1) % len(per)]; m = np.array([0, (p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2]); cuad(L, "liso", [q(p0, -1, .95), q(p1, -1, .95), q(p1, 1, .95), q(p0, 1, .95)], b, m + (m - [0, 0, .55]) * 9)
    for s in (-1, 1):
        cuad(L, "liso", [q(p, s) for p in [(y * .985, z if z > .5 else z + .02) for y, z in per]], b, (s * 99, 0, .6)); cuad(L, "liso", [np.array([s * (w + .012), y, z]) for y, z in ((-l + .2, .40), (l - .2, .40), (l - .2, .50), (-l + .2, .50))], hx("#3a4048"), (s * 99, 0, .5))
    B = [(a, hb + .06), (c, hb + .08)]; T = [(a + .42, h), (c - .62, h)]; k = .80
    for s in (-1, 1): cuad(L, "vidrio", [np.array([s * w * .95, B[0][0], B[0][1]]), np.array([s * w * .95, B[1][0], B[1][1]]), np.array([s * w * k, T[1][0], h]), np.array([s * w * k, T[0][0], h])], VID[1], (s * 99, 0, 1.2), [(0, 0), (1.6, 0), (1.3, 1), (.3, 1)]); m = (T[0][0] + T[1][0]) / 2; cuad(L, "liso", [np.array([s * (w * .955), m - .06, hb]), np.array([s * (w * .955), m + .06, hb]), np.array([s * (w * k + .012), m + .06, h]), np.array([s * (w * k + .012), m - .06, h])], b * .95, (s * 99, 0, 1.2))
    for i, s in ((0, -1), (1, 1)): cuad(L, "vidrio", [np.array([-w * .95, *B[i]]), np.array([w * .95, *B[i]]), np.array([w * k, *T[i]]), np.array([-w * k, *T[i]])], VID[1], (0, s * 99, 9), [(0, 0), (1, 0), (1, 1), (0, 1)])
    _det["caja"](L, "liso", Marco((0, (T[0][0] + T[1][0]) / 2, h - .02)), (0, 0, 0), (an * k + .02, T[1][0] - T[0][0] + .06, .09), b if techo_col is None else techo_col, .03 if d == 0 else 0)
    for y in (-l * .62, l * .62): [rueda(L, s * (w - .10), y, .33, .33, .22, d) for s in (-1, 1)]
    if d == 0:
        for s in (-1, 1): _det["caja"](L, "farol", Marco((s * w * .66, -l - .005, .60)), (0, 0, 0), (.36, .08, .16), hx("#fff3cf")); _det["caja"](L, "liso", Marco((s * w * .68, l + .0, .62)), (0, 0, 0), (.32, .08, .15), hx("#d2402f")); _det["caja"](L, "liso", Marco((s * (w + .10), a + .55, hb + .10)), (0, 0, 0), (.20, .12, .14), b)
        for y in (-l - .02, l + .02): _det["caja"](L, "liso", Marco((0, y, .32)), (0, 0, 0), (an * .92, .12, .18), hx("#59616b"))
        _det["caja"](L, "liso", Marco((0, -l - .05, .52)), (0, 0, 0), (.5, .04, .12), CREMA)
modulo("calle", "coche", lambda L, d: auto(L, d), [cj(0, 0, 1.8, 4.3, 0, 1.0), cj(0, .1, 1.5, 1.9, 0, 1.48)], (38,), 330, 1); modulo("calle", "furgon", lambda L, d: auto(L, d, 5.0, 2.0, 2.15, (-.36, .48), 1.0), [cj(0, 0, 2.0, 5.0, 0, 2.18)], (38,), 330, 1)
def f_bus(L, d):
    b, M = np.array([1., 1, 1]), Marco((0, 0, 0), 90); _det["caja"](L, "liso", M, (0, 0, .35), (11, 2.5, 2.75), b, .16 if d == 0 else 0); _det["caja"](L, "liso", M, (0, 0, .34), (11.03, 2.53, .35), PETROL)
    for s in (-1, 1):
        for i in range(8 if d == 0 else 1): w, u = (1.18, -4.75 + i * 1.32) if d == 0 else (10.4, 0); cuad(L, "vidrio", [M(u - w / 2, s * 1.262, 1.55), M(u + w / 2, s * 1.262, 1.55), M(u + w / 2, s * 1.262, 2.7), M(u - w / 2, s * 1.262, 2.7)], VID[1], M(u, s * 99, 2), [(0, 0), (1, 0), (1, 1), (0, 1)])
        cuad(L, "vidrio", [M(s * 5.512, -1.1, 1.3), M(s * 5.512, 1.1, 1.3), M(s * 5.512, 1.1, 2.75), M(s * 5.512, -1.1, 2.75)], VID[2], M(s * 99, 0, 2), [(0, 0), (1, 0), (1, 1), (0, 1)])
    for y in (-3.4, 3.4): [rueda(L, s * 1.1, y, .48, .48, .3, d) for s in (-1, 1)]
modulo("calle", "autobus", f_bus, [cj(0, 0, 2.5, 11, 0, 3.1)], (45,), 400, 1)
def f_semaforo(L, d):
    M = Marco((0, 0, 0)); c_ = hx("#2f4a55"); torno(L, "liso", M, (0, 0, 0), [(.2, 0), (.2, .1), (.09, .2), (.07, 4.6)], 8, c_); _det["varilla"](L, "liso", (0, 0, 4.5), (3.4, 0, 4.9), .055, c_, 5)
    for x, z in ((3.3, 3.85), (0, 2.6)): _det["caja"](L, "liso", M, (x, .12, z), (.34, .26, .96), TINTA, .04 if d == 0 else 0); [_det["caja"](L, "farol", M, (x, .26, z + .1 + i * .28), (.2, .04, .2), k) for i, k in enumerate((hx("#4fd08a"), hx("#5a4a30"), hx("#5a2a2a")))]
modulo("calle", "semaforo", f_semaforo, dict(b=[], c=[cc(0, 0, .16, 0, 4.4, 0)]), (35,), 170, 1)
def f_parada(L, d):
    M = Marco((0, 0, 0)); c_ = PETROL; [_det["caja"](L, "liso", M, (s * 1.9, v, 0), (.1, .1, 2.5), c_) for s in (-1, 1) for v in (-.6, .6)]; _det["caja"](L, "liso", M, (0, .1, 2.5), (4.3, 1.8, .14), CREMA, .03); _det["caja"](L, "liso", M, (0, .1, 2.64), (4.1, 1.6, .06), CORAL)
    cuad(L, "vidrio", [M(-1.85, -.6, .3), M(1.85, -.6, .3), M(1.85, -.6, 2.3), M(-1.85, -.6, 2.3)], VID[2], M(0, 9, 1), [(0, 0), (1.6, 0), (1.6, 1), (0, 1)]); cuad(L, "vidrio", [M(-1.85, -.62, .3), M(1.85, -.62, .3), M(1.85, -.62, 2.3), M(-1.85, -.62, 2.3)], VID[2], M(0, -9, 1), [(0, 0), (1.6, 0), (1.6, 1), (0, 1)]); _det["caja"](L, "madera", M, (-.4, -.25, .42), (2.4, .42, .07), hx("#b06b40")); [_det["caja"](L, "liso", M, (u, -.25, 0), (.08, .36, .42), HIERRO) for u in (-1.4, .6)]
    cuad(L, "letreros", [M(1.96, .5, .5), M(1.96, -.5, .5), M(1.96, -.5, 2.1), M(1.96, .5, 2.1)], (1, 1, 1), M(9, 0, 1), [(.26, .01), (.49, .01), (.49, .24), (.26, .24)])
modulo("calle", "parada", f_parada, [cj(0, 0, 4.1, 1.5, 2.4, 2.72), cj(0, .6, 4, .15, 0, 2.5), cj(-.4, .25, 2.4, .5, 0, .49)], (35,), 220, 1)
def f_hidrante(L, d): torno(L, "liso", W0, (0, 0, 0), [(.17, 0), (.17, .06), (.12, .1), (.12, .52), (.16, .55), (.16, .6), (.12, .66), (.05, .78), (0, .82)], 10, CORAL, False); [_det["varilla"](L, "liso", (0, 0, .42), (s * .22, 0, .42), .055, CREMA, 6) for s in (-1, 1)]
modulo("calle", "hidrante", f_hidrante, dict(b=[], c=[cc(0, 0, .2, 0, .82, 0)]), (), 90, 0)
def f_buzon(L, d): caja(L, "liso", W0, (0, 0, .12), (.5, .42, 1.0), CORAL, .05); caja(L, "liso", W0, (0, .215, .86), (.32, .02, .05), TINTA); [caja(L, "liso", W0, (a, b, 0), (.06, .06, .14), HIERRO) for a in (-.18, .18) for b in (-.14, .14)]
modulo("calle", "buzon", f_buzon, dict(b=[], c=[cc(0, 0, .3, 0, 1.12, 0)]), (), 90, 0)
def f_valla_pub(L, d): M = Marco((0, 0, 0)); [_det["caja"](L, "liso", M, (s * 2.4, -.1, 0), (.24, .24, 4.4), HIERRO) for s in (-1, 1)]; _det["caja"](L, "liso", M, (0, 0, 4.0), (8.4, .3, 4.4), TINTA); cuad(L, "letreros", [M(-4, .17, 4.2), M(4, .17, 4.2), M(4, .17, 8.2), M(-4, .17, 8.2)], (1, 1, 1), M(0, 9, 6), [(.255, .035), (.495, .035), (.495, .20), (.255, .20)]); [_det["varilla"](L, "liso", (u, 0, 4.0), (u, -1.2, 3.7), .05, HIERRO, 4) for u in (-3, 0, 3)]
modulo("calle", "cartelera", f_valla_pub, [cj(0, 0, 8.4, .3, 4, 8.4), cj(-2.4, .1, .3, .3, 0, 4), cj(2.4, .1, .3, .3, 0, 4)], (60,), 600, 1)
def f_pergola(L, d):
    M, m = Marco((0, 0, 0)), hx("#b57a4d"); [_det["caja"](L, "madera", M, (a, b, 0), (.2, .2, 2.7), m) for a in (-2.8, 0, 2.8) for b in (-1.5, 1.5)]; [_det["caja"](L, "madera", M, (0, b, 2.7), (6.6, .16, .2), m) for b in (-1.5, 1.5)]; [_det["caja"](L, "madera", M, (u, 0, 2.9), (.1, 3.8, .14), m * 1.05) for u in np.arange(-3, 3.1, .6 if d == 0 else 1.2)]
    for i in range(5): masa("hojas", (-2.6 + i * 1.3, (-1) ** i * .8, 3.1), .9, 20, .75, VERDE if i % 2 else LILA, i % 2, .35)
modulo("calle", "pergola", f_pergola, dict(b=[cj(0, 0, 6.6, 3.8, 2.85, 3.05)], c=[cc(a, b, .16, 0, 2.8, 0) for a in (-2.8, 0, 2.8) for b in (-1.5, 1.5)]), (40,), 260, 1)
def f_fuente(L, d):
    M = Marco((0, 0, 0)); n = 32 if d == 0 else 14; p = hx("#e0d3bd"); torno(L, "revoque", M, (0, 0, 0), [(5.4, 0), (5.4, .16), (5.0, .18), (5.0, .55), (5.2, .6), (5.2, .74), (4.6, .74), (4.6, .3)], n, p, False); _det["torno"](L, "vidrio", M, (0, 0, .52), [(4.6, 0), (4.6, .001)], n, hx("#8fe0ea")); torno(L, "revoque", M, (0, 0, .3), [(1.1, 0), (.8, .5), (.42, .9), (.38, 1.7), (.9, 2.0), (2.1, 2.35), (2.2, 2.5), (2.0, 2.5)], n, p, False); _det["torno"](L, "vidrio", M, (0, 0, 2.76), [(2.0, 0), (2.0, .001)], n, hx("#8fe0ea")); torno(L, "revoque", M, (0, 0, 2.6), [(.3, 0), (.22, 1.0), (.5, 1.2), (1.0, 1.4), (1.05, 1.5), (.2, 1.5), (.12, 2.2), (.3, 2.5), (0, 2.9)], n // 2, p, False)
    if d == 0: [_det["varilla"](L, "farol", (2.1 * math.cos(a), 2.1 * math.sin(a), 2.72), (2.7 * math.cos(a), 2.7 * math.sin(a), .55), .035, hx("#dff6f8"), 4) for a in np.arange(12) * .5236]
modulo("calle", "fuente", f_fuente, dict(b=[], c=[cc(0, 0, 5.2, 0, .74), cc(0, 0, 2.1, 0, 2.8), cc(0, 0, .4, 0, 5.2, 0)]), (50,), 500, 1)
def f_estatua(L, d):
    M, p, b = Marco((0, 0, 0)), hx("#d9cbb4"), hx("#5f9a8a"); [_det["caja"](L, "revoque", M, (0, 0, z), (w, w, h), p, .06 if d == 0 else 0) for z, w, h in ((0, 5, .4), (.4, 4, .4), (.8, 2.8, 3.2), (4, 3.3, .4))]; g = lambda *q, r=.3: [_det["varilla"](L, "liso", np.array(u) + [0, 0, 4.4], np.array(v) + [0, 0, 4.4], r * 1.4, b * k, 8 if d == 0 else 5) for (u, v), k in zip(zip(q, q[1:]), (1, 1.05, .97, 1))]
    g((-.5, 0, 0), (-.55, -.3, 1.4), (-.25, 0, 2.7), r=.27); g((.6, .3, 0), (.55, .1, 1.4), (.25, 0, 2.7), r=.27); g((0, 0, 2.6), (0, -.1, 3.6), (0, 0, 4.4), r=.46); g((.45, 0, 4.2), (1.0, -.3, 4.9), (1.1, -.7, 6.0), r=.2); g((-.45, 0, 4.2), (-1.0, .1, 3.5), (-.7, -.5, 2.9), r=.2); _det["torno"](L, "liso", M, (0, .05, 8.9), [(.2, 0), (.42, .3), (.44, .6), (.25, .95), (0, 1.05)], 10, b); cuad(L, "liso", [(-.6, .3, 8.5), (.6, .3, 8.5), (1.2, 1.7, 5.4), (-1.2, 1.7, 5.4)], b * .85, (0, 99, 7)); cuad(L, "liso", [(-.6, .29, 8.5), (.6, .29, 8.5), (1.2, 1.69, 5.4), (-1.2, 1.69, 5.4)], b * .7, (0, -99, 7))
modulo("calle", "estatua", f_estatua, [cj(0, 0, 5, 5, 0, .4), cj(0, 0, 4, 4, 0, .8), cj(0, 0, 3.3, 3.3, 0, 4.4)], (60,), 700, 1)
def f_kiosco(L, d):
    M = Marco((0, 0, 0)); caja(L, "madera", M, (0, 0, 0), (3.0, 1.9, 1.05), hx("#2b6a75"), .03); _det["caja"](L, "liso", M, (0, .06, 1.05), (3.2, 2.1, .08), CREMA); _det["caja"](L, "madera", M, (0, -.88, 1.1), (3.0, .12, 1.5), hx("#235864")); [_det["caja"](L, "liso", M, (s * 1.42, .86, 1.1), (.09, .09, 1.5), CREMA) for s in (-1, 1)]; n = 9; w = 3.7 / n
    for i in range(n):
        u, c_ = -1.85 + i * w, CORAL if i % 2 == 0 else CREMA
        for z in (1, -1): L.cara("liso", [M(u, 1.55, 2.45), M(u + w, 1.55, 2.45), M(u + w, 0, 3.15), M(u, 0, 3.15)][::z], c_ if z > 0 else c_ * .6); L.cara("liso", [M(u, 0, 3.15), M(u + w, 0, 3.15), M(u + w, -1.3, 2.55), M(u, -1.3, 2.55)][::z], c_ if z > 0 else c_ * .6)
    for i in range(9 if d == 0 else 0): caja(L, "liso", M, (-1.2 + i * .3, .4 + .2 * (i % 2), 1.13), (.20, .24, rng.uniform(.10, .30)), var([CORAL, CREMA, hx("#e0a64c"), PETROL][i % 4], .1), .015)
modulo("calle", "kiosco", f_kiosco, [cj(0, 0, 3.2, 2.1, 0, 3.1)], (40,), 260, 1)
def f_quiosco(L, d):
    M = Marco((0, 0, 0)); n = 8; torno(L, "revoque", M, (0, 0, 0), [(5, 0), (5, .7), (4.8, .8)], n, hx("#e0d3bd")); _det["torno"](L, "revoque", M, (0, 0, 0), [(5.7, 0), (5.7, .35)], n, BORDE); K = [(4.5 * math.cos(i * math.pi / 4), 4.5 * math.sin(i * math.pi / 4)) for i in range(8)]; [_det["varilla"](L, "liso", (x, y, .8), (x, y, 4.2), .1, CREMA, 6) for x, y in K]; _det["torno"](L, "teja", M, (0, 0, 4.2), [(5.6, 0), (3.6, 1.2), (1.4, 2.2), (.9, 3.2), (0, 4.6)], n, hx("#4f8a8c")); _det["torno"](L, "liso", M, (0, 0, 4.0), [(5.2, 0), (5.2, .3)], n, CREMA)
    for i in range(1, 8): a, b = K[i], K[(i + 1) % 8]; [_det["varilla"](L, "liso", (*a, z), (*b, z), .04, HIERRO, 4) for z in (1.3, 1.75)] if i != 5 else None
modulo("calle", "quiosco", f_quiosco, dict(b=[], c=[cc(0, 0, 5.5, 0, .35), cc(0, 0, 4.9, 0, .8), cc(0, 0, 4.6, 4.1, 5.0)] + [cc(4.5 * math.cos(i * math.pi / 4), 4.5 * math.sin(i * math.pi / 4), .14, 0, 4.2, 0) for i in range(8)]), (50,), 500, 1)
def f_juegos(L, d):
    M = Marco((0, 0, 0)); [_det["varilla"](L, "liso", (s * 2.4, y, 0), (s * 2.2, 0, 2.8), .07, CORAL, 5) for s in (-1, 1) for y in (-1, 1)]; _det["varilla"](L, "liso", (-2.3, 0, 2.8), (2.3, 0, 2.8), .07, CORAL, 5); [(_det["varilla"](L, "liso", (x + s * .25, 0, 2.8), (x + s * .25, 0, .55), .03, HIERRO, 3), _det["caja"](L, "madera", M, (x, 0, .5), (.6, .3, .06), PETROL)) for x in (-1.1, 1.1) for s in (-1, 1)]
    T = Marco((5, 0, 0)); [_det["caja"](L, "liso", T, (a, b, 0), (.12, .12, 2.9), PETROL) for a in (-.7, .7) for b in (-.7, .7)]; _det["caja"](L, "madera", T, (0, 0, 1.6), (1.6, 1.6, .1), hx("#b57a4d")); _det["torno"](L, "liso", T, (0, 0, 2.9), [(1.3, 0), (0, 1.0)], 4, MIEL); [cuad(L, "liso", [(4.6, -.8 - 2.8 * a, 1.6 - 1.5 * a), (5.4, -.8 - 2.8 * a, 1.6 - 1.5 * a), (5.4, -.8 - 2.8 * b, 1.6 - 1.5 * b), (4.6, -.8 - 2.8 * b, 1.6 - 1.5 * b)], MIEL * k, (5, -2, 99 * s)) for a, b in ((0, .5), (.5, 1)) for s, k in ((1, 1), (-1, .6))]
modulo("calle", "juegos", f_juegos, dict(b=[cj(5, 0, 1.6, 1.6, 0, 1.7)], c=[cc(s * 2.4, y, .12, 0, 2.6, 0) for s in (-1, 1) for y in (-1, 1)]), (40,), 260, 1)
# los de la plaza que se repiten en todo el mundo
for k, h_, r_, col_ in (("farola", 4.2, 1, dict(b=[], c=[cc(0, 0, .2, 0, 4.0, 0)])), ("banco", 1, 1.1, [cj(0, 0, 2, .6, 0, .46)]), ("papelera", 1.3, .4, dict(b=[], c=[cc(0, 0, .3, 0, 1.1, 0)])), ("bolardo", .95, .2, dict(b=[], c=[cc(0, 0, .12, 0, .92, 0)])), ("valla", 1.3, 1.1, [cj(0, 0, 2, .3, 0, 1.1)]), ("alcorque", .1, .9, []), ("jardinera", 1, 1.7, dict(b=[], c=[cc(0, 0, 1.6, 0, .52)]))):
    def _f(L, d, k=k): globals()["f_" + k](L, .4 if d else 1., "hojas")
    modulo("calle", k, _f, col_, (22,) if k in ("farola", "jardinera") else (), dict(farola=240, banco=110, papelera=80, bolardo=60, valla=140, alcorque=50, jardinera=200)[k], 1 if k in ("farola", "jardinera") else 0)
# ------------------------------------------------------------------ INDUSTRIA
CH = hx("#9db4b8"); OXI = hx("#c06a43")
def nave(nombre, W, D_, h, col, dientes, seed, ch=0):
    def fn(L, d):
        g, _g["E"] = _g["E"], L; M = Marco((-W / 2, -D_ / 2, 0)); c_ = np.array(col); mt = "ladrillo" if seed % 2 else "chapa"; n = max(3, round(W / 5)); s_ = W / dientes
        for K, w, fr in ((M, W, 1), (Marco(M(W, 0, 0), 90), D_, 0), (Marco(M(W, -D_, 0), 180), W, 0), (Marco(M(0, -D_, 0), -90), D_, 0)):
            m = max(2, round(w / 5)); a = w / m; hu = [((i + .5) * a - 1.5, (i + .5) * a + 1.5, h * .48, h * .80) for i in range(m)]; muro(L, K, w, 0, h, hu if d < 2 else [], mt, c_)
            if d < 2:
                for u0, u1, z0, z1 in hu: L.cara("cortina", [K(u0, .02 - (.2 if d == 0 else 0), z0), K(u1, .02 - (.2 if d == 0 else 0), z0), K(u1, .02 - (.2 if d == 0 else 0), z1), K(u0, .02 - (.2 if d == 0 else 0), z1)], HUMO, [(0, 0), (4, 0), (4, 2), (0, 2)]); _det["caja"](L, "liso", K, ((u0 + u1) / 2, .08, z0 - .16), (3.3, .24, .16), BORDE)
                for i in range(m + 1): _det["caja"](L, mt if mt == "ladrillo" else "liso", K, (min(w - .25, max(.25, i * a)), .14, 0), (.5, .3, h), c_ * .92, sin=("t", "b"))
            else: L.cara("cortina", [K(1, .05, h * .48), K(w - 1, .05, h * .48), K(w - 1, .05, h * .8), K(1, .05, h * .8)], HUMO, [(0, 0), (m * 3, 0), (m * 3, 2), (0, 2)])
            if fr and d < 2:
                for u in np.arange(W / 6, W, W / 3): _det["caja"](L, "chapa", K, (u, .20, 0), (4.2, .16, h * .42), [CORAL, PETROL, MIEL][int(u) % 3]); _det["caja"](L, "liso", K, (u, .9, h * .42 + .2), (5, 1.8, .16), HIERRO); [_det["caja"](L, "liso", K, (u + s * 2.5, .35, 0), (.22, .5, 1.1), MIEL) for s in (-1, 1)] if d == 0 else None
        for i in range(dientes):          # cubierta en dientes de sierra: lucernario vertical y faldón
            u0, u1 = i * s_, (i + 1) * s_; t = h + s_ * .42; cuad(L, "chapa", [M(u0, .3, h), M(u1, .3, t), M(u1, -D_ - .3, t), M(u0, -D_ - .3, h)], CH, M(u0, -D_ / 2, 99), np.array([(0, 0), (0, s_), (D_, s_), (D_, 0)]) / 1.); cuad(L, "cortina", [M(u1, 0, h), M(u1, -D_, h), M(u1, -D_, t), M(u1, 0, t)], CIELO, M(u1 + 99, 0, h), [(0, 0), (D_ / 2, 0), (D_ / 2, 1), (0, 1)]); [cuad(L, mt, [M(u0, v, h), M(u1, v, h), M(u1, v, t)], c_ * .95, M(u0, v * 9 + 9 * (1 if v == 0 else -1), h)) for v in (0, -D_)]
        for i in range(ch):
            x, y = -W * .3 + i * 6.5, D_ * .28; K = Marco((x, y, 0)); _det["torno"](L, "ladrillo", K, (0, 0, h * .6), [(1.7, 0), (1.15, 19 + i * 4), (1.35, 19.6 + i * 4), (1.35, 20.6 + i * 4), (1.0, 20.6 + i * 4)], 14 if d == 0 else 8, hx("#c4775c")); [_det["torno"](L, "liso", K, (0, 0, h * .6 + z), [(1.34, 0), (1.3, 1.3)], 14 if d == 0 else 8, CREMA) for z in (14 + i * 4,)]
        _g["E"] = g
    s_ = W / dientes; modulo("industria", nombre, fn, dict(b=[cj(-W / 2 + (i + .5) * s_, 0, s_, D_, 0, h, 4, s_ * .42) for i in range(dientes)], c=[cc(-W * .3 + i * 6.5, D_ * .28, 1.5, 0, h * .6 + 20.6 + i * 4) for i in range(ch)]), (80, 230), semilla=seed)
nave("fabrica", 36, 24, 8, hx("#c4735a"), 5, 51, 2); nave("taller_ind", 24, 18, 6.4, hx("#a9bfb6"), 4, 52); nave("fabrica_b", 30, 26, 9, hx("#b0654f"), 3, 53, 1)
def f_almacen(L, d, W=22, D_=34, h=6.5, col=None):
    c_ = np.array([1., 1, 1]); M = Marco((-W / 2, -D_ / 2, 0)); _g_, _g["E"] = _g["E"], L; n = 10 if d < 2 else 5; A = [(-W / 2 * math.cos(math.pi * i / n), 3.6 * math.sin(math.pi * i / n)) for i in range(n + 1)]
    for K, w in ((M, W), (Marco(M(W, 0, 0), 90), D_), (Marco(M(W, -D_, 0), 180), W), (Marco(M(0, -D_, 0), -90), D_)): muro(L, K, w, 0, h, [], "chapa", c_); _det["caja"](L, "revoque", K, (w / 2, .06, 0), (w, .16, .9), BORDE * .9); [_det["caja"](L, "liso", K, (u, .1, 0), (.3, .24, h), c_ * .8, sin=("t", "b")) for u in np.arange(.2, w, w / max(2, round(w / 6)) * .985)] if d < 2 else None
    for (x0, z0), (x1, z1) in zip(A, A[1:]): cuad(L, "chapa", [(x0, -D_ / 2 - .4, h + z0), (x1, -D_ / 2 - .4, h + z1), (x1, D_ / 2 + .4, h + z1), (x0, D_ / 2 + .4, h + z0)], CH, ((x0 + x1) * 5, 0, 99), [(0, x0), (0, x1), (D_, x1), (D_, x0)])
    for y, s in ((-D_ / 2, -1), (D_ / 2, 1)): cuad(L, "chapa", [(x, y, h + z) for x, z in A], c_ * .95, (0, y + s * 99, h))
    _det["caja"](L, "chapa", M, (W / 2, .1, 0), (7, .2, 5), hx("#e9e2d2")); [_det["caja"](L, "liso", M, (W / 2 + s * 3.7, .16, 0), (.4, .34, 5.2), MIEL) for s in (-1, 1)]; _det["caja"](L, "liso", M, (W / 2, .16, 5), (7.8, .34, .4), MIEL)
    if d == 0: _det["caja"](L, "liso", M, (3, .1, 0), (1.2, .16, 2.2), PETROL); _det["caja"](L, "liso", M, (3, .5, 2.4), (1.8, 1, .1), HIERRO); [_det["torno"](L, "liso", Marco((0, y, h + 3.5)), (0, 0, 0), [(.5, 0), (.5, .5), (.8, .6), (0, 1.1)], 8, hx("#c8ccca")) for y in (-9, 0, 9)]
    _g["E"] = _g_
modulo("industria", "almacen", f_almacen, [cj(0, 0, 22, 34, 0, 6.5, 2, 9, 3.5)], (80, 230))
def f_contenedor(L, d):
    M, b = Marco((0, 0, 0)), np.array([1., 1, 1]); _det["caja"](L, "chapa", M, (0, 0, .12), (6.0, 2.36, 2.4), b * .96); [_det["caja"](L, "liso", M, (0, v, z), (6.06, .12, .14), b * .82) for v in (-1.16, 1.16) for z in (.06, 2.46)]; [_det["caja"](L, "liso", M, (u, v, 0), (.16, .16, 2.6), b * .82) for u in (-2.96, 2.96) for v in (-1.14, 1.14)]
    if d == 0: [_det["varilla"](L, "liso", (3.04, y, .2), (3.04, y, 2.4), .025, hx("#d5d8d8"), 4) for y in (-.7, -.25, .25, .7)]; [_det["caja"](L, "liso", M, (3.03, y, 1.2), (.05, .3, .1), hx("#d5d8d8")) for y in (-.5, .5)]
modulo("industria", "contenedor", f_contenedor, [cj(0, 0, 6.06, 2.44, 0, 2.6)], (45,), 700, 1)
def f_tanque(L, d):
    M = Marco((0, 0, 0)); n = 24 if d == 0 else 12; torno(L, "liso", M, (0, 0, 0), [(6.4, 0), (6.4, .3), (6, .3), (6, 8.6), (6.12, 8.7), (6.12, 8.95), (3, 9.7), (0, 9.95)], n, hx("#e4e6e0"), False); [_det["torno"](L, "liso", M, (0, 0, z), [(6.03, 0), (6.03, w)], n, c_, False) for z, w, c_ in ((5.4, 1.4, CORAL), (2.9, .12, HIERRO), (5.2, .12, HIERRO))]
    if d == 0:
        for i in range(26): a = .10 * i; z = .3 + i * .33; p = np.array([math.cos(a), math.sin(a), 0]); _det["caja"](L, "liso", Marco(p * 6.45 + [0, 0, z], math.degrees(a) + 90), (0, 0, 0), (.7, .85, .06), HIERRO)
        [_det["varilla"](L, "liso", np.array([6.85 * math.cos(.1 * i), 6.85 * math.sin(.1 * i), 1.3 + i * .33]), np.array([6.85 * math.cos(.1 * i + .4), 6.85 * math.sin(.1 * i + .4), 1.3 + (i + 4) * .33]), .03, MIEL, 4) for i in range(0, 24, 4)]
modulo("industria", "tanque", f_tanque, dict(b=[], c=[cc(0, 0, 6.2, 0, 9)]), (70, 9e9), 9e9, 1)
def f_silos(L, d):
    n = 18 if d == 0 else 9
    for i, x in enumerate((-6.4, 0, 6.4)): K = Marco((x, 0, 0)); _det["torno"](L, "chapa", K, (0, 0, 1.6), [(.8, 0), (3, 2.4), (3, 17), (1.0, 19), (.6, 19.6)], n, hx("#d6dcd8") * (1 - .04 * i)); [_det["varilla"](L, "liso", (x + 2.7 * math.cos(a), 2.7 * math.sin(a), 0), (x + 2.7 * math.cos(a), 2.7 * math.sin(a), 5), .16, HIERRO, 5) for a in np.arange(6) * 1.0472]
    _det["caja"](L, "liso", Marco((0, 0, 0)), (0, 0, 20.8), (18, 1.6, .16), HIERRO); [_det["caja"](L, "liso", Marco((0, 0, 0)), (0, v, 21), (18, .05, 1), MIEL) for v in (-.8, .8)]; _det["caja"](L, "chapa", Marco((9.6, 0, 0)), (0, 0, 0), (2.2, 2.2, 23), CORAL)
modulo("industria", "silos", f_silos, dict(b=[cj(9.6, 0, 2.2, 2.2, 0, 23), cj(0, 0, 18, 1.6, 20.6, 20.96)], c=[cc(x, 0, 3, 0, 20.6) for x in (-6.4, 0, 6.4)]), (90, 9e9), 9e9, 1)
def f_refrig(L, d): n = 28 if d == 0 else 14; Z = np.linspace(0, 1, 9); P = [(12.5 * math.sqrt(1 + ((z - .72) / .62) ** 2) * .74, z * 42) for z in Z]; torno(L, "revoque", Marco((0, 0, 2.6)), (0, 0, 0), P + [(P[-1][0] - .8, 42), (P[-1][0] - 1, 36)], n, hx("#e3ddd2"), False); [_det["torno"](L, "liso", Marco((0, 0, 2.6)), (0, 0, 0), [(np.interp(z, Z * 42, [p[0] for p in P]) + .06, z), (np.interp(z + 1.6, Z * 42, [p[0] for p in P]) + .06, z + 1.6)], n, CORAL, False) for z in (35.5, 38.8)]; R0 = P[0][0]; [_det["varilla"](L, "liso", (R0 * math.cos(a), R0 * math.sin(a), 0), (R0 * math.cos(a + s * .11), R0 * math.sin(a + s * .11), 2.8), .22, BORDE, 4) for a in np.arange(0, 6.28, .2244 if d == 0 else .4488) for s in (-1, 1)]
modulo("industria", "refrigeracion", f_refrig, dict(b=[], c=[cc(0, 0, 14, 0, 12, 0), cc(0, 0, 10.5, 0, 44.6, 0)]), (120, 9e9), 9e9, 1)
def f_tuberias(L, d):
    M = Marco((0, 0, 0)); [(_det["caja"](L, "liso", M, (u, v, 0), (.3, .3, 5.4), HIERRO), None) for u in (-7.5, 0, 7.5) for v in (-1.6, 1.6)]; [_det["caja"](L, "liso", M, (u, 0, z), (.3, 3.6, .3), HIERRO) for u in (-7.5, 0, 7.5) for z in (3.4, 5.4)]; [_det["varilla"](L, "liso", (-10, y, z), (10, y, z), r, c_, 8 if d == 0 else 5) for y, z, r, c_ in ((-1.0, 4.1, .38, CORAL), (0, 4.05, .32, hx("#d6dcd8")), (.95, 4.15, .42, hx("#7fae9f")), (-.7, 6.1, .4, hx("#d6dcd8")), (.5, 6.05, .34, MIEL))]
modulo("industria", "tuberias", f_tuberias, dict(b=[cj(0, 0, 20, 3.0, 3.6, 6.4)], c=[cc(u, v, .25, 0, 5, 0) for u in (-7.5, 0, 7.5) for v in (-1.6, 1.6)]), (60,), 600, 1)
def celosia(L, p, q, w, c_, d, n=None, r=.12):
    """Viga de celosía de sección cuadrada entre dos puntos."""
    p, q = np.array(p, float), np.array(q, float); T = q - p; l = np.linalg.norm(T); T /= l; S = np.cross(T, [0, 1, 0] if abs(T[1]) < .9 else [1, 0, 0]); S /= np.linalg.norm(S); B = np.cross(S, T); C = [S * a * w / 2 + B * b * w / 2 for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]; n = n or max(1, round(l / (w * 1.25)))
    [_det["varilla"](L, "liso", p + c, q + c, r, c_, 4) for c in C]
    if d < 2:
        for i in range(n):
            a, b = p + T * l * i / n, p + T * l * (i + 1) / n
            for k in range(4): u, v = (C[k], C[(k + 1) % 4]) if i % 2 else (C[(k + 1) % 4], C[k]); _det["varilla"](L, "liso", a + u, b + v, r * .6, c_, 3)
def f_grua_torre(L, d):
    c_ = MIEL; celosia(L, (0, 0, 0), (0, 0, 44), 1.9, c_, d); _det["caja"](L, "revoque", Marco((0, 0, 0)), (0, 0, 0), (5, 5, 1), BORDE); celosia(L, (-13, 0, 45), (38, 0, 45), 1.4, c_, d); celosia(L, (0, 0, 45), (0, 0, 53), 1.4, c_, d); [_det["varilla"](L, "liso", (0, 0, 53), (x, 0, 45.8), .07, HIERRO, 3) for x in (-12, 24, 36)]; _det["caja"](L, "revoque", Marco((0, 0, 0)), (-11, 0, 42), (4, 2.2, 3), BORDE); _det["caja"](L, "liso", Marco((0, 0, 0)), (1.6, 1.2, 42.6), (1.6, 1.6, 2.2), CORAL); _det["varilla"](L, "liso", (25, 0, 44), (25, 0, 24), .06, TINTA, 3); _det["caja"](L, "liso", Marco((25, 0, 22.8)), (0, 0, 0), (.8, .5, 1.3), CORAL)
modulo("industria", "grua_torre", f_grua_torre, [cj(0, 0, 5, 5, 0, 1), cj(0, 0, 2, 2, 0, 44.3), cj(12.5, 0, 51, 1.5, 44.2, 45.8)], (110, 330), 9e9, 2)
def f_barrera(L, d): M = Marco((0, 0, 0)); [_det["caja"](L, "liso", M, (u, 0, 0), (.09, .09, 2.4), HIERRO) for u in (-2, 0, 2)]; [_det["caja"](L, "liso", M, (0, 0, z), (4, .05, .06), HIERRO) for z in (.25, 1.3, 2.3)]; [_det["caja"](L, "liso", M, (u, 0, .25), (.03, .03, 2.05), hx("#66727c"), sin=("t", "s", "b")) for u in np.arange(-1.85, 2, .16)] if d == 0 else None
modulo("industria", "reja", f_barrera, [cj(0, 0, 4, .2, 0, 2.4)], (35,), 260, 1)
def f_palets(L, d):
    m = hx("#c08a55"); M = Marco((0, 0, 0)); [_det["caja"](L, "madera", M, (0, 0, z * .16), (1.2, 1.0, .13), var(m, .1)) for z in range(6)]; K = Marco((1.6, .3, 0), 20); _det["caja"](L, "madera", K, (0, 0, 0), (1.2, 1.0, .13), m); [_det["caja"](L, "liso", K, (a, b, .13 + c * .42), (.5, .42, .4), var(hx("#c99a63"), .1), .02 if d == 0 else 0) for a in (-.28, .28) for b in (-.24, .24) for c in (0, 1)]
modulo("industria", "palets", f_palets, [cj(0, 0, 1.3, 1.1, 0, .95), cj(1.6, .3, 1.3, 1.1, 0, .97)], (), 90, 0)
# ------------------------------------------------------------------ COSTA Y PUERTO
def f_grua_puerto(L, d):
    c_, M = hx("#d9583d"), Marco((0, 0, 0)); [_det["caja"](L, "liso", M, (sx * 8, sy * 7, 0), (1.4, 1.4, 27), c_) for sx in (-1, 1) for sy in (-1, 1)]; [_det["caja"](L, "liso", M, (sx * 8, 0, z), (1.1, 14, 1.3), c_) for sx in (-1, 1) for z in (9, 26)]; [_det["caja"](L, "liso", M, (0, sy * 7, z), (16, 1.1, 1.3), c_) for sy in (-1, 1) for z in (13, 26)]
    [_det["varilla"](L, "liso", (sx * 8, -7, 9.6), (sx * 8, 7, 26), .32, c_, 5) for sx in (-1, 1)]; [_det["caja"](L, "liso", M, (sx * 2.2, 8, 28), (1.0, 62, 1.5), c_) for sx in (-1, 1)]; [_det["caja"](L, "liso", M, (0, v, 28.2), (4.4, .6, .8), c_ * .9) for v in np.arange(-22, 39, 6)] if d < 2 else None; [_det["varilla"](L, "liso", (s * 2.2, 0, 28), (0, 0, 44), .45, c_, 5) for s in (-1, 1)]; [_det["varilla"](L, "liso", (0, 0, 44), (s * 2.2, y, 29.4), .13, HIERRO, 4) for y in (-36, -20, 20) for s in (-1, 1)]; _det["caja"](L, "chapa", M, (0, -12, 29.5), (6, 8, 4), CREMA)
    _det["caja"](L, "liso", M, (0, 22, 26.2), (3.4, 3, 1.6), hx("#46707a")); [_det["varilla"](L, "liso", (sx, -22 + sy, 26.2), (sx, -22 + sy, 14), .05, TINTA, 3) for sx in (-1, 1) for sy in (-1, 1)]; _det["caja"](L, "liso", M, (0, 22, 13.4), (6.1, 2.5, .6), MIEL)
modulo("costa", "grua_puerto", f_grua_puerto, [cj(sx * 8, sy * 7, 1.6, 1.6, 0, 27.3) for sx in (-1, 1) for sy in (-1, 1)] + [cj(0, -8, 5.4, 62, 28, 29.5), cj(0, 12, 6, 8, 29.5, 33.5)], (120, 360), 9e9, 2)
def casco(L, largo, an, h, col, d, z0=-1.6, proa=.28):
    """Casco de barco: secciones a lo largo de Y con proa afilada."""
    N = 12 if d == 0 else 8 if d == 1 else 5; Y_ = np.linspace(-largo / 2, largo / 2, N + 1); A = lambda y: an / 2 * (1 if y > -largo / 2 + largo * proa else math.sin(max(.02, (y + largo / 2) / (largo * proa)) * math.pi / 2) ** .8); S_ = lambda y: h * (.18 * max(0, 1 - (y + largo / 2) / (largo * .3)) ** 2)
    for y0, y1 in zip(Y_, Y_[1:]):
        for s in (-1, 1):
            R = [(.70, z0), (.96, 0.), (1.0, h * .45), (1.0, h)]
            for (k0, a), (k1, b) in zip(R, R[1:]): f = lambda y, k, z: np.array([s * A(y) * k, y, z + (S_(y) if z == h else 0)]); cuad(L, "liso", [f(y0, k0, a), f(y1, k0, a), f(y1, k1, b), f(y0, k1, b)], hx("#b5452f") if b <= .01 else np.array(col) * (1.0 if b < h else 1.04), (s * 999, (y0 + y1) / 2 - 200 * (y0 < -largo * .3), 0))
        cuad(L, "madera", [(-A(y0) * .98, y0, h * .92), (A(y0) * .98, y0, h * .92), (A(y1) * .98, y1, h * .92), (-A(y1) * .98, y1, h * .92)], hx("#b98b62"), (0, 0, 999))
    e = largo / 2; cuad(L, "liso", [(-an / 2 * .7, e, z0), (an / 2 * .7, e, z0), (an / 2, e, h), (-an / 2, e, h)], np.array(col) * .95, (0, 999, 0))
def f_carguero(L, d):
    casco(L, 92, 15, 8.5, hx("#2f5d6b"), d, -2.2); M = Marco((0, 0, 0)); g = np.random.default_rng(5); C = [CORAL, MIEL, PETROL, hx("#8fb8cf"), CREMA, VDE]
    for y in np.arange(-32, 20, 6.6):
        for x in np.arange(-5.2, 5.3, 2.6):
            for k in range(int(g.integers(1, 4))): _det["caja"](L, "chapa", Marco((x, y, 0), 90), (0, 0, 7.8 + k * 2.6), (6.1, 2.4, 2.5), var(C[g.integers(6)], .08))
    _det["caja"](L, "liso", M, (0, -34, 7.8), (13, 10, 9), BLANCO); _det["caja"](L, "liso", M, (0, -33.4, 16.8), (14.4, 7, 3), BLANCO); cuad(L, "cortina", [(-7, 29.86, 17.4), (7, 29.86, 17.4), (7, 29.86, 19.2), (-7, 29.86, 19.2)], HUMO, (0, -99, 18), [(0, 0), (10, 0), (10, 1), (0, 1)]); [cuad(L, "cortina", [(-6, 28.96, z), (6, 28.96, z), (6, 28.96, z + 1.3), (-6, 28.96, z + 1.3)], HUMO, (0, -99, z), [(0, 0), (8, 0), (8, 1), (0, 1)]) for z in (9.6, 12.4)]; _det["torno"](L, "liso", Marco((0, 38, 16.8)), (0, 0, 0), [(1.8, 0), (1.6, 6)], 12, CORAL); _det["varilla"](L, "liso", (0, 33, 19.8), (0, 33, 27), .15, HIERRO, 5)
modulo("costa", "carguero", f_carguero, [cj(0, 0, 14.6, 90, -3, 7.9), cj(0, 34, 13, 10, 0, 16.8), cj(0, 33.4, 14.4, 7, 16, 19.8), cj(0, -6, 13, 52, 0, 10.4)], (120, 360), 9e9, 2)
def f_barca(L, d): casco(L, 6.4, 2.1, .85, np.array([1., 1, 1]), d, -.5, .4); [_det["caja"](L, "madera", Marco((0, 0, 0)), (0, v, .62), (1.8, .34, .07), hx("#b98b62")) for v in (-1.6, .4)]
modulo("costa", "barca", f_barca, [cj(0, 0, 2, 6, -.6, .8)], (40,), 400, 1)
def f_velero(L, d):
    casco(L, 11, 3.2, 1.3, BLANCO, d, -.8, .45); _det["caja"](L, "liso", Marco((0, 0, 0)), (0, -.8, 1.2), (1.9, 3.8, .75), CREMA, .1 if d == 0 else 0); _det["varilla"](L, "liso", (0, -.9, 1), (0, -.9, 14), .09, hx("#c8a27a"), 6); _det["varilla"](L, "liso", (0, -.8, 2.3), (0, 4.4, 2.4), .07, hx("#c8a27a"), 5)
    for s in (-1, 1): cuad(L, "liso", [(0, -.78, 2.5), (0, 4.3, 2.55), (.3, 1.6, 7), (0, -.78, 13.6)], np.array([1., 1, 1]), (s * 99, 0, 6)); cuad(L, "liso", [(0, -1.1, 2.4), (.2, -3.2, 3), (0, -5.2, 1.7), (0, -1.0, 12.6)][::1], np.array([1., 1, 1]) * .96, (s * 99, 0, 6))
modulo("costa", "velero", f_velero, [cj(0, 0, 3, 10, -.9, 1.25)], (70,), 1200, 1)
def f_faro(L, d):
    M = Marco((0, 0, 0)); n = 20 if d == 0 else 10; torno(L, "revoque", M, (0, 0, 0), [(6, 0), (6, 1), (5.4, 1.2)], n, BORDE); r = lambda z: 3.6 - z * .062; [_det["torno"](L, "revoque", M, (0, 0, 1.2 + i * 4.4), [(r(i * 4.4), 0), (r(i * 4.4 + 4.4), 4.4)], n, CORAL if i % 2 else BLANCO, False) for i in range(6)]; torno(L, "liso", M, (0, 0, 27.4), [(2.0, 0), (3.2, .7), (3.2, 1.0)], n, HIERRO); [_det["varilla"](L, "liso", (3.1 * math.cos(a), 3.1 * math.sin(a), 28.4), (3.1 * math.cos(a), 3.1 * math.sin(a), 29.4), .04, HIERRO, 3) for a in np.arange(0, 6.28, .4)] if d == 0 else None; _det["torno"](L, "liso", M, (0, 0, 29.4), [(3.1, 0), (3.14, .06)], n, HIERRO, False); _det["torno"](L, "farol", M, (0, 0, 28.4), [(1.6, 0), (1.6, 3)], n, hx("#ffe9a8"), False); _det["torno"](L, "liso", M, (0, 0, 31.4), [(2.0, 0), (1.5, 1), (.3, 2.2), (.1, 3.6)], n, CORAL)
    if d == 0: K = Marco((0, -3.62, 0)); ventana(L, Marco((-.7, -3.7, 0)), 0, 1.4, 1.2, 3.6, "revoque", BLANCO, PETROL, .1); [ventana(L, Marco((-.4, -r(z) - .06, 0)), 0, .8, z, z + 1.3, "revoque", BLANCO, CREMA, .08) for z in (9, 16, 22)]
modulo("costa", "faro", f_faro, dict(b=[], c=[cc(0, 0, 5.7, 0, 1.2), cc(0, 0, 3.2, 0, 28.4), cc(0, 0, 1.7, 0, 31.6)]), (90, 9e9), 9e9, 1)
def f_sombrilla(L, d):
    M = Marco((0, 0, 0)); _det["varilla"](L, "liso", (0, 0, 0), (.1, 0, 2.3), .03, CREMA, 5); b = np.array([1., 1, 1])
    for i in range(10):
        a0, a1 = i * .6283, (i + 1) * .6283; q = lambda a, r, z: np.array([r * math.cos(a) + .1, r * math.sin(a), z]); c_ = b if i % 2 else CREMA; [L.cara("liso", [q(a0, 1.4, 1.95), q(a1, 1.4, 1.95), q(a1, .75, 2.32), q(a0, .75, 2.32)][::s], c_ * k) for s, k in ((1, 1), (-1, .62))]; [L.cara("liso", [q(a0, .75, 2.32), q(a1, .75, 2.32), q(0, 0, 2.48)][::s], c_ * k) for s, k in ((1, 1), (-1, .62))]
    for s in (-1, 1): K = Marco((s * 1.1, .2, 0)); _det["caja"](L, "liso", K, (0, .3, .28), (.62, 1.3, .07), b); cuad(L, "liso", [K(-.31, -.35, .32), K(.31, -.35, .32), K(.31, -.95, .8), K(-.31, -.95, .8)], b, K(0, 5, 9)); cuad(L, "liso", [K(-.31, -.36, .30), K(.31, -.36, .30), K(.31, -.96, .78), K(-.31, -.96, .78)], b * .7, K(0, -5, -9)); [_det["caja"](L, "liso", K, (a, v, 0), (.05, .05, .3), CREMA) for a in (-.26, .26) for v in (-.3, .85)] if d == 0 else None
modulo("costa", "sombrilla", f_sombrilla, dict(b=[cj(-1.1, 0, .62, 1.6, 0, .36), cj(1.1, 0, .62, 1.6, 0, .36)], c=[cc(0, 0, .08, 0, 2.2, 0)]), (45,), 260, 1)
def f_socorrista(L, d):
    M, m = Marco((0, 0, 0)), hx("#e9c98f"); [_det["varilla"](L, "liso", (sx * 1.5, sy * 1.5, 0), (sx * 1.2, sy * 1.2, 2.2), .1, m, 5) for sx in (-1, 1) for sy in (-1, 1)]; _det["caja"](L, "madera", M, (0, .5, 2.2), (3.6, 4.2, .14), m); _det["caja"](L, "madera", M, (0, -.2, 2.34), (2.6, 2.4, 2.3), hx("#7fc4cf")); cuad(L, "vidrio", [M(-.9, 1.01, 3.1), M(.9, 1.01, 3.1), M(.9, 1.01, 4.2), M(-.9, 1.01, 4.2)], VID[2], M(0, 9, 3), [(0, 0), (1, 0), (1, 1), (0, 1)]); _det["torno"](L, "liso", M, (0, -.2, 4.6), [(2.4, 0), (0, 1.1)], 4, CORAL); [_det["caja"](L, "liso", M, (s * 1.75, .5, 2.34), (.06, 4.1, .9), CREMA) for s in (-1, 1)]; [_det["caja"](L, "madera", M, (0, 2.8 + i * .42, 1.85 - i * .42), (1.1, .4, .08), m) for i in range(5)]
modulo("costa", "socorrista", f_socorrista, [cj(0, -.5, 3.6, 4.2, 2.1, 2.34), cj(0, .2, 2.6, 2.4, 2.3, 4.9), cj(0, -3.7, 1.1, 2.2, 0, 0, 3, 2.2)], (60,), 600, 1)
def f_muelle(L, d):
    m = hx("#b48a62"); M = Marco((0, 0, 0)); [_det["varilla"](L, "madera", (sx * 1.8, y, -5), (sx * 1.8, y, .95), .16, m * .75, 6 if d == 0 else 4) for sx in (-1, 1) for y in (-3, 1)]; [_det["caja"](L, "madera", M, (0, -3.8 + i * .4, -.1), (4, .37, .1), var(m, .12)) for i in range(20)] if d == 0 else _det["caja"](L, "madera", M, (0, 0, -.1), (4, 8, .1), m); [_det["caja"](L, "madera", M, (s * 1.7, 0, -.35), (.2, 8, .25), m * .8) for s in (-1, 1)]
modulo("costa", "muelle", f_muelle, [cj(0, 0, 4, 8, -.5, 0)], (45,), 700, 1)
def f_noray(L, d): torno(L, "liso", W0, (0, 0, 0), [(.32, 0), (.32, .08), (.18, .14), (.17, .5), (.34, .56), (.34, .7), (.2, .76)], 10, hx("#3a4450"))
modulo("costa", "noray", f_noray, dict(b=[], c=[cc(0, 0, .3, 0, .76, 0)]), (), 100, 0)
def f_baranda(L, d):
    M, p = Marco((0, 0, 0)), hx("#efe6d4"); _det["caja"](L, "revoque", M, (0, 0, 0), (4, .36, .2), p); _det["caja"](L, "revoque", M, (0, 0, .84), (4, .34, .16), p); _det["caja"](L, "revoque", M, (-1.85, 0, 0), (.44, .44, 1.12), p); [torno(L, "liso", M, (u, 0, .2), [(.09, 0), (.06, .1), (.1, .25), (.05, .5), (.08, .64)], 6, p) for u in np.arange(-1.35, 2, .37)] if d == 0 else _det["caja"](L, "liso", M, (0, 0, .2), (4, .06, .64), p * .85)
modulo("costa", "baranda", f_baranda, [cj(0, 0, 4, .4, 0, 1.0)], (30,), 260, 1)
def f_noria(L, d):
    R, z = 22, 25; c_ = BLANCO; n = 24 if d < 2 else 14
    for s in (-1, 1):
        P = [np.array([R * math.cos(2 * math.pi * i / n), s * 1.3, z + R * math.sin(2 * math.pi * i / n)]) for i in range(n)]; [_det["varilla"](L, "liso", P[i], P[(i + 1) % n], .22, c_, 5 if d == 0 else 3) for i in range(n)]; [_det["varilla"](L, "liso", (0, s * 1.3, z), P[i], .09, c_, 3) for i in range(0, n, 2)]; [_det["varilla"](L, "liso", (sx * 11, s * 4.5, 0), (0, s * 2.2, z), .5, CORAL, 6) for sx in (-1, 1)]
        if d < 2: Q = [np.array([R * .7 * math.cos(2 * math.pi * i / n), s * 1.3, z + R * .7 * math.sin(2 * math.pi * i / n)]) for i in range(n)]; [_det["varilla"](L, "liso", Q[i], Q[(i + 1) % n], .1, c_, 3) for i in range(n)]
    _det["varilla"](L, "liso", (0, -2.6, z), (0, 2.6, z), 1.1, CORAL, 10)
    for i in range(12): a = 2 * math.pi * i / 12; K = Marco((R * math.cos(a), 0, z + R * math.sin(a) - 2.4)); _det["torno"](L, "liso", K, (0, 0, 0), [(.8, 0), (1.15, .3), (1.15, .9)], 10 if d == 0 else 6, [CORAL, MIEL, PETROL, hx("#8fb8cf")][i % 4]); _det["torno"](L, "vidrio", K, (0, 0, .9), [(1.08, 0), (1.08, 1)], 10 if d == 0 else 6, VID[2], False); _det["torno"](L, "liso", K, (0, 0, 1.9), [(1.25, 0), (.3, .5)], 10 if d == 0 else 6, CREMA)
    _det["caja"](L, "revoque", Marco((0, 0, 0)), (0, 0, 0), (28, 12, .5), BORDE)
modulo("costa", "noria", f_noria, [cj(0, 0, 28, 12, 0, .5), cj(-10.5, 0, 2, 10, 0, 4), cj(10.5, 0, 2, 10, 0, 4)], (100, 320), 9e9, 2)
# ------------------------------------------------------------------ PUENTES (a lo largo de X, tablero en z = 0)
def tablero(L, l, w, d, canto=1.0, col=BORDE):
    M = Marco((0, 0, 0)); n = max(1, round(l / 8)); a = w / 2 - 2.2
    for i in range(n): x0, x1 = -l / 2 + i * l / n, -l / 2 + (i + 1) * l / n; L.cara("asfalto_", [(x0, -a, 0), (x1, -a, 0), (x1, a, 0), (x0, a, 0)], hx("#767983")); [L.cara("liso", [(x0 + .6, y - .08, .015), (x0 + 3.6, y - .08, .015), (x0 + 3.6, y + .08, .015), (x0 + .6, y + .08, .015)], hx("#ece7da")) for y in (0,)] if d < 2 else None; [L.cara("adoquin", [(x0, y0, .16), (x1, y0, .16), (x1, y1, .16), (x0, y1, .16)], GRISH * 1.2, np.array([(x0, y0), (x1, y0), (x1, y1), (x0, y1)]) / 3.2) for y0, y1 in ((-w / 2, -a), (a, w / 2))]
    for s in (-1, 1): _det["caja"](L, "liso", M, (0, s * a, -.1), (l, .2, .28), BORDE * .95); _det["caja"](L, "revoque", M, (0, s * w / 2, -canto), (l, .3, canto + .22), np.array(col))
    cuad(L, "revoque", [(-l / 2, -w / 2, -canto), (l / 2, -w / 2, -canto), (l / 2, w / 2, -canto), (-l / 2, w / 2, -canto)], np.array(col) * .7, (0, 0, -999), np.array([(0, 0), (l, 0), (l, w), (0, w)]) / 4)
def pretil(L, l, w, d, c_):
    M = Marco((0, 0, 0)); n = round(l / 2.5)
    for s in (-1, 1): [_det["caja"](L, "liso", M, (0, s * (w / 2 - .02), z), (l, .1, .1), c_) for z in (.62, 1.12)]; [_det["caja"](L, "liso", M, (-l / 2 + (i + .5) * l / n, s * (w / 2 - .02), .16), (.12, .14, 1.0), c_) for i in range(n)] if d < 2 else None
LB, WB = 150, 17
def f_colgante(L, d):
    c_ = hx("#d9583d"); tablero(L, LB, WB, d, 1.5, hx("#cfd3d2")); pretil(L, LB, WB, d, c_ * .95); M = Marco((0, 0, 0))
    for x in (-42, 42):
        for s in (-1, 1): _det["caja"](L, "liso", M, (x, s * 9.4, -8), (2.6, 1.7, 46), c_, .12 if d == 0 else 0); _det["caja"](L, "revoque", M, (x, s * 9.4, -14), (5, 4.2, 9), BORDE)
        for z, h in ((-3, 1.6), (13, 1.8), (24, 1.8), (35.4, 2.2)): _det["caja"](L, "liso", M, (x, 0, z), (2.0, 17.2, h), c_)
        if d < 2: [_det["varilla"](L, "liso", (x, -8.8 * s, 14.8), (x, 8.8 * s, 24), .3, c_, 4) for s in (-1, 1)]
    zc = lambda x: 5 + 31 * (abs(x) / 42) ** 2 if abs(x) < 42 else 36 - 34.5 * (abs(x) - 42) / 33
    X = np.linspace(-75, 75, 51 if d == 0 else 31 if d == 1 else 15)
    for s in (-1, 1): [_det["varilla"](L, "liso", (a, s * 8.7, zc(a)), (b, s * 8.7, zc(b)), .24, c_ * 1.05, 6 if d == 0 else 3) for a, b in zip(X, X[1:])]; [_det["varilla"](L, "liso", (x, s * 8.7, .2), (x, s * 8.7, zc(x)), .05, HIERRO, 3) for x in np.arange(-72, 73, 3 if d == 0 else 6) if abs(abs(x) - 42) > 1.4] if d < 2 else None
modulo("puentes", "puente_colgante", f_colgante, [cj(0, 0, LB, WB, -1.5, .0)] + [cj(0, s * 7.4, LB, 2.2, -.5, .16) for s in (-1, 1)] + [cj(0, s * 8.5, LB, .3, 0, 1.1) for s in (-1, 1)] + [cj(x, s * 9.4, 2.6, 1.8, -14, 38) for x in (-42, 42) for s in (-1, 1)] + [cj(x, 0, 2, 17, z, z + 1.9) for x in (-42, 42) for z in (13, 24, 35.6)], (140, 420), 9e9, 2)
def f_arcos(L, d):
    p, l, w = hx("#d9c6a6"), 120, 11; tablero(L, l, w, d, .7, p); N = 4; a = l / N; n = 14 if d == 0 else 8 if d == 1 else 5; r = a / 2 - 2
    for i in range(N):
        x0 = -l / 2 + (i + .5) * a; A = [(-r * math.cos(math.pi * k / n), 13 * math.sin(math.pi * k / n) - 14.5) for k in range(n + 1)]
        for s in (-1, 1):
            for (u, z), (v, t) in zip(A, A[1:]): cuad(L, "ladrillo", [(x0 + u, s * w / 2, z), (x0 + v, s * w / 2, t), (x0 + v, s * w / 2, -.6), (x0 + u, s * w / 2, -.6)], p, (x0, s * 99, 0), np.array([(u, z), (v, t), (v, 0), (u, 0)]) / 1.55); (cuad(L, "liso", [(x0 + u, s * (w / 2 + .12), z), (x0 + v, s * (w / 2 + .12), t), (x0 + v * 1.05, s * (w / 2 + .12), t + .7), (x0 + u * 1.05, s * (w / 2 + .12), z + .7)], CREMA, (x0, s * 99, 0)) if d < 2 else None)
        for (u, z), (v, t) in zip(A, A[1:]): cuad(L, "ladrillo", [(x0 + u, -w / 2, z), (x0 + v, -w / 2, t), (x0 + v, w / 2, t), (x0 + u, w / 2, z)], p * .8, (x0, 0, -30), [(0, u), (0, v), (7, v), (7, u)])
    M = Marco((0, 0, 0)); [(_det["caja"](L, "ladrillo", M, (-l / 2 + i * a, 0, -24), (4, w, 23.3), p), _det["caja"](L, "revoque", M, (-l / 2 + i * a, 0, -24), (5, w + 1.4, 11), p * .95)) for i in range(N + 1)]; [_det["caja"](L, "revoque", M, (0, s * (w / 2 - .02), .1), (l, .4, 1.0), p * 1.05) for s in (-1, 1)]
modulo("puentes", "puente_arcos", f_arcos, [cj(0, 0, 120, 11, -1, 0)] + [cj(0, s * 4.4, 120, 2.2, -.5, .16) for s in (-1, 1)] + [cj(0, s * 5.5, 120, .4, 0, 1.1) for s in (-1, 1)] + [cj(-60 + i * 30, 0, 5, 12, -24, -.5) for i in range(5)], (120, 360), 9e9, 2)
def f_acero(L, d):
    l, w, c_ = 120, 14, hx("#4f8a8c"); tablero(L, l, w, d, 1.2, hx("#cfd3d2")); pretil(L, l, w, d, HIERRO); n = 12; X = np.linspace(-l / 2, l / 2, n + 1); zt = lambda x: 2 + 12 * (1 - (x / 60) ** 2) ** .5 if abs(x) < 60 else 2
    for s in (-1, 1):
        y = s * 7.4; Y2 = [np.array([x, y, zt(x)]) for x in X]; [_det["varilla"](L, "liso", p, q, .45, c_, 6 if d == 0 else 4) for p, q in zip(Y2, Y2[1:])]; [_det["varilla"](L, "liso", (x, y, 0), (x, y, zt(x)), .22, c_, 5 if d == 0 else 3) for x in X[1:-1]]; _det["caja"](L, "liso", Marco((0, 0, 0)), (0, y, -.6), (l, .6, 1.0), c_)
        if d < 2: [_det["varilla"](L, "liso", (X[i], y, 0 if i % 2 else zt(X[i])), (X[i + 1], y, zt(X[i + 1]) if i % 2 else 0), .16, c_, 4) for i in range(1, n - 1)]
    [_det["varilla"](L, "liso", (x, -7.4, zt(x)), (x, 7.4, zt(x)), .25, c_, 5) for x in X[2:-2]]; [_det["caja"](L, "revoque", Marco((0, 0, 0)), (x, 0, -16), (3.4, 15, 14.8), BORDE) for x in (-58, 0, 58)]
modulo("puentes", "puente_acero", f_acero, [cj(0, 0, 120, 14, -1.2, 0)] + [cj(0, s * 5.9, 120, 2.2, -.5, .16) for s in (-1, 1)] + [cj(0, s * 7.2, 120, .4, 0, 1.1) for s in (-1, 1)] + [cj(x, 0, 3.4, 15, -16, -1) for x in (-58, 0, 58)], (120, 360), 9e9, 2)
# ------------------------------------------------------------------ NATURALEZA
VPINO = [hx("#3f7f56"), hx("#4c8f58"), hx("#357050"), hx("#5a9c5c")]; OTO = [hx("#e0a03f"), hx("#d9803a"), hx("#c9603a"), hx("#ecc058")]; VCLARO = [hx("#8fbe57"), hx("#a6cc62"), hx("#79ad4d"), hx("#b9d870")]
def arbol2(nombre, h, r, cols, celda, seed, lod=(26, 90), rad=.26):
    base = f_arbol(h, r, cols, celda, seed)
    def fn(L, d):
        if d < 2: base(L, .4 if d else 1., "hojas"); return
        _det["torno"](L, "liso", W0, (0, 0, -.3), [(.24, 0), (.14, h * .6)], 4, TRONCO * .8, False); z = h * .72       # nivel lejano: tarjetas grandes alrededor de la copa
        for i in range(9): a = i * 2.399; q = r * (.62 if i else 0); p = np.array([q * math.cos(a), q * math.sin(a), z + r * (.55 - .13 * i)]); tarjeta("hojas", p, p - [0, 0, z - r * .5], r * 1.45, cols[i % 4] * (1.05 - .035 * i), celda, [math.cos(a) * .8, math.sin(a) * .8, .5], i, .95 - .05 * i)
    modulo("natura", nombre, fn, dict(b=[], c=[cc(0, 0, rad, 0, h * .6, 0)]), lod, 1500, 2, ao=False)
arbol2("arbol", 5.7, 2.55, VERDE, 0, 22); arbol2("jacaranda", 6.1, 2.65, LILA, 1, 21); arbol2("roble", 9.0, 4.0, VERDE, 0, 25, (32, 110), .45); arbol2("abedul", 8.4, 2.4, VCLARO, 1, 27, (30, 100)); arbol2("otono", 7.2, 3.0, OTO, 0, 29, (30, 100)); arbol2("cerezo", 5.8, 2.8, [hx("#f0a8bd"), hx("#f7c3d0"), hx("#e58fab"), hx("#fbd9e0")], 1, 31)
def pino(nombre, h, r, seed, cols=VPINO):
    def fn(L, d):
        n = (int(h * 9), int(h * 3.4), 10)[d]; _det["torno"](L, "liso", W0, (0, 0, -.4), [(.035 * h, 0), (.022 * h, h * .4), (.006 * h, h * .92)], (8, 5, 4)[d], TRONCO * .92, False); g = np.random.default_rng(seed)
        if d < 2:      # ramas en verticilos que caen hacia fuera
            for i in range(n): t = ((i + .5) / n) ** .82; z = h * (.17 + .81 * t); rr = r * (1 - t) ** .82 + .12; a = i * 2.399; o_ = np.array([math.cos(a), math.sin(a), 0]); k = .62 if i % 3 else .30; tarjeta("hojas", o_ * rr * k + [0, 0, z - rr * .16], o_ + [0, 0, .55], (.55 + rr * .74) * (1.0 if d == 0 else 1.5) * g.uniform(.9, 1.1), cols[i % 4] * g.uniform(.88, 1.12), 0, o_ * .55 + [0, 0, .85], g.uniform(0, 6.28), .42 + .5 * k + .12 * t)
        else:
            for i in range(n): t = i / (n - 1); rr = r * (1 - t) ** .85 + .25; a = i * 2.399; o_ = np.array([math.cos(a), math.sin(a), 0]); tarjeta("hojas", o_ * rr * .32 + [0, 0, h * (.2 + .76 * t)], o_ + [0, 0, .4], rr * 1.9 + .3, cols[i % 4] * (.92 + .1 * t), 0, o_ + [0, 0, .25], i * 1.3, .75 + .2 * t)
    modulo("natura", nombre, fn, dict(b=[], c=[cc(0, 0, .036 * h, 0, h * .55, 0)]), (32, 115), 1500, 2, ao=False)
pino("pino", 12, 3.1, 5); pino("pino_alto", 18, 4.0, 6); pino("abeto_nieve", 11, 2.9, 7, [hx("#7fa79a"), hx("#dfeaf0"), hx("#5f9080"), hx("#eef5f8")])
def f_palmera(L, d, h=8.2):
    P = [np.array([.9 * (t ** 2), 0, h * t - .3 * (t == 0)]) for t in np.linspace(0, 1, 9 if d == 0 else 5)]; [_det["varilla"](L, "liso", p, q, .24 - .09 * i / len(P), TRONCO * (1.25 if i % 2 else 1.1), 8 if d == 0 else 5) for i, (p, q) in enumerate(zip(P, P[1:]))]; T = P[-1]; nf = 15 if d == 0 else 10 if d == 1 else 7; g = np.random.default_rng(3)
    for i in range(nf):
        a = i * 2.399; e = .75 - .95 * (i / nf); l = g.uniform(2.9, 3.5); o_ = np.array([math.cos(a), math.sin(a), 0]); s = np.array([-math.sin(a), math.cos(a), 0]); k = 6 if d == 0 else 3; C = [T + o_ * l * t * math.cos(e * (1 - t)) + [0, 0, l * (e * t - 1.05 * t * t * (1.0))] for t in np.linspace(0, 1, k + 1)]; W = [(.10 + .62 * math.sin(math.pi * min(1, t * .9 + .08))) for t in np.linspace(0, 1, k + 1)]; c_ = [hx("#6fae4e"), hx("#8cc25a"), hx("#5a9a4c")][i % 3]
        for j in range(k):
            for q in (-1, 1): A = [C[j], C[j + 1], C[j + 1] + s * q * W[j + 1] - [0, 0, W[j + 1] * .42], C[j] + s * q * W[j] - [0, 0, W[j] * .42]]; [cuad(L, "liso", A, c_ * m * (1 if q > 0 else .9), T + [0, 0, 60 * z]) for z, m in ((1, 1), (-1, .6))]
    [_det["torno"](L, "liso", Marco(T + [.22 * math.cos(a), .22 * math.sin(a), -.35]), (0, 0, 0), [(0, 0), (.15, .1), (.15, .22), (0, .32)], 7, hx("#8a5a34"), False) for a in (0, 2.1, 4.2)] if d == 0 else None
modulo("natura", "palmera", f_palmera, dict(b=[], c=[cc(0, 0, .25, 0, 7.5, 0)]), (35, 120), 1500, 2, ao=False)
def f_arbusto(L, d): masa("hojas", (0, 0, .45), .8, 26, .72, VERDE, 0, .75) if d == 0 else [tarjeta("hojas", np.array([.3 * math.cos(i * 2.4), .3 * math.sin(i * 2.4), .55]), np.array([math.cos(i * 2.4), math.sin(i * 2.4), .6]), 1.35, VERDE[i % 4] * .95, 0, [math.cos(i * 2.4), math.sin(i * 2.4), .4], i, .8) for i in range(6)]
modulo("natura", "arbusto", f_arbusto, [], (28,), 200, 1, ao=False)
def f_flores(L, d): [masa("hojas", (rng.uniform(-.8, .8), rng.uniform(-.8, .8), .3), .16, 3, .34, [[hx("#f2c25a"), hx("#fff1d0")], ROSA[:2], [hx("#f6f0ff"), hx("#c7aeea")]][i % 3], 1) for i in range(12)]; [tarjeta("hojas", np.array([rng.uniform(-.9, .9), rng.uniform(-.9, .9), .22]), np.array([0, 0, 1.]), .5, VERDE[i % 4], 2, rng.normal(size=3) * [1, 1, 0], 0, .8) for i in range(9)]
modulo("natura", "flores", f_flores, [], (), 75, 0, ao=False)
def f_helecho(L, d): [tarjeta("hojas", np.array([.25 * math.cos(a), .25 * math.sin(a), .32]), np.array([0, 0, 1.]), .95, VPINO[i % 4] * 1.12, 2, [math.cos(a + 1.5), math.sin(a + 1.5), .5], 0, .8) for i, a in enumerate(np.arange(9) * .698)]
modulo("natura", "helecho", f_helecho, [], (), 75, 0, ao=False)
def roca(nombre, r, seed, achata=.72, sub=3, puntas=1., cols=("#a9a49e", "#958f8c"), lod=(60, 200), lejos=900, cortes=9):
    """Peñasco tallado: esfera recortada por planos, con facetas limpias y musgo claro arriba."""
    g = np.random.default_rng(seed); PL = [(lambda v: v / np.linalg.norm(v))(g.normal(size=3) * [1, 1, .8]) for _ in range(cortes + 5)]; DL = g.uniform(.58, .88, len(PL)); esc = np.array([g.uniform(.85, 1.2), g.uniform(.8, 1.1), achata])
    def fn(L, d):
        bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=max(1, sub - d), radius=1)
        for v in bm.verts:
            p = np.array(v.co)
            for q, w in zip(PL, DL): e = p @ q - w; p = p - q * e if e > 0 else p
            v.co = Vector(p * esc * r * 1.25 + [0, 0, r * achata * .55])
        bm.normal_update(); c0, c1 = hx(cols[0]), hx(cols[1])
        for f in bm.faces: V = [np.array(v.co) for v in f.verts]; z = f.normal.z; m = min(1, max(0, (np.mean([v[2] for v in V]) / (r * achata * 1.4)))); c_ = (c1 * (1 - m) + c0 * m) * (1.0 + .10 * z); c_ = c_ * .55 + hx("#93ad68") * .45 if z > .82 and puntas else c_; L.cara("revoque", V, np.clip(c_, 0, 1), np.array(V)[:, [0, 2]] / 3)
        bm.free()
    a = r * 1.0; modulo("natura", nombre, fn, dict(b=[], c=[cc(0, 0, a * .92, 0, r * achata * 1.32)]), lod, lejos, 2, semilla=seed)
roca("roca_a", .9, 3, lejos=260, sub=2, lod=(40, 90)); roca("roca_b", 1.9, 5, .8, lejos=500); roca("roca_c", 4.2, 8, .95, lejos=1600, lod=(80, 260)); roca("penasco", 9, 12, 1.25, 4, lejos=9e9, lod=(110, 320), cortes=14); roca("roca_roja", 6, 17, 1.1, 3, 0, ("#d08a5f", "#a8603f"), (100, 300), 9e9, 12)
def f_arco(L, d):
    N = 16 if d == 0 else 10 if d == 1 else 7; g = np.random.default_rng(4); m = 9 if d == 0 else 7; R = [g.uniform(.78, 1.2, m) for _ in range(N + 1)]; X = []
    for i in range(N + 1): t = math.pi * i / N; c_ = np.array([-13 * math.cos(t), 0, 15 * math.sin(t) - 1]); T = np.array([13 * math.sin(t), 0, 15 * math.cos(t)]); T /= np.linalg.norm(T); S_ = np.cross(T, [0, 1, 0]); r = 3.4 + 2.2 * abs(math.cos(t)) ** 2; X.append([c_ + (S_ * math.cos(a) + np.array([0, 1, 0]) * math.sin(a) * .9) * r * R[i][k] for k, a in enumerate(np.arange(m) * 2 * math.pi / m)])
    for i in range(N):
        for k in range(m): P = [X[i][k], X[i][(k + 1) % m], X[i + 1][(k + 1) % m], X[i + 1][k]]; c0 = np.mean(X[i], 0); m_ = np.mean(P, 0); capa = .88 + .16 * (int(m_[2] / 1.7) % 2); cuad(L, "revoque", P, np.clip(hx("#cf8a60") * capa, 0, 1), m_ + (m_ - c0) * 9, np.array(P)[:, [0, 2]] / 3)
modulo("natura", "arco_roca", f_arco, dict(b=[cj(0, 0, 12, 6, 10, 16.8)], c=[cc(-13, 0, 5, 0, 8), cc(13, 0, 5, 0, 8), cc(-9.5, 0, 3.4, 8, 14), cc(9.5, 0, 3.4, 8, 14)]), (130, 380), 9e9, 2)
def f_tronco(L, d):
    n = 9 if d == 0 else 6; _det["varilla"](L, "madera", (-2.4, 0, .36), (2.4, .3, .40), .38, TRONCO * 1.05, n); q = [(.36 * math.cos(a), .36 * math.sin(a)) for a in np.arange(n) * 6.283 / n]
    for x, y, z, s in ((-2.41, 0, .36, -1), (2.41, .3, .40, 1)): cuad(L, "liso", [(x, y + a, z + b) for a, b in q], hx("#d9b184"), (x + s * 9, y, z)); cuad(L, "liso", [(x + s * .01, y + a * .55, z + b * .55) for a, b in q], hx("#c79a6b"), (x + s * 9, y, z))
    _det["varilla"](L, "madera", (.6, 0, .5), (1.1, -.7, 1.1), .11, TRONCO, 5)
modulo("natura", "tronco", f_tronco, [cj(0, 0, 4.8, .76, 0, .75)], (40,), 160, 1)
def f_cabana(L, d):
    W, D_, h = 8, 6.4, 2.9; m = hx("#a8683f"); g, _g["E"] = _g["E"], L; M = Marco((-W / 2, -D_ / 2, 0)); _det["caja"](L, "revoque", Marco((0, 0, 0)), (0, .9, -.8), (W + .6, D_ + 2.6, 1.15), BORDE * .85)
    for K, w in ((M, W), (Marco(M(W, 0, 0), 90), D_), (Marco(M(W, -D_, 0), 180), W), (Marco(M(0, -D_, 0), -90), D_)):
        [_det["caja"](L, "madera", K, (w / 2, -.02, .35 + i * .32), (w + .5, .30, .30), var(m, .08), .05 if d == 0 else 0) for i in range(9)] if d < 2 else muro(L, K, w, 0, h + .3, [], "madera", m)
        if d < 2: [_ventana1(L, Marco(K(0, .16, 0), math.degrees(math.atan2(K.u[1], K.u[0]))), u - .6, u + .6, 1.3, 2.5, "madera", m, CREMA) for u in ((w * .22, w * .78) if w > 7 else (w / 2,))]
    _det["caja"](L, "madera", M, (W / 2, .2, .35), (1.1, .1, 2.1), VINO); ap = lambda x: [(x, -D_ / 2 - 2.0, h - .2), (x, 0, h + 2.7), (x, D_ / 2 + .7, h + .1)]; A, B = ap(-W / 2 - .7), ap(W / 2 + .7); [cuad(L, "teja", [A[i], B[i], B[i + 1], A[i + 1]], hx("#5d7a70"), (0, (A[i][1] + A[i + 1][1]) * 9, 99), np.array([(0, 0), (9.4, 0), (9.4, 4), (0, 4)]) / 1.6) for i in range(2)]; [cuad(L, "teja", [(p[0], p[1], p[2] - .12) for p in (A[i], B[i], B[i + 1], A[i + 1])], hx("#5a4636"), (0, 0, -99)) for i in range(2)]
    for x, s in ((-W / 2, -1), (W / 2, 1)): cuad(L, "madera", [(x, -D_ / 2, h), (x, D_ / 2, h), (x, 0, h + 2.5)], m * .95, (s * 99, 0, h))
    [_det["varilla"](L, "madera", (x, -D_ / 2 - 1.8, .3), (x, -D_ / 2 - 1.8, h - .1), .12, m * .85, 6) for x in (-3.8, -1.4, 1.4, 3.8)]; _det["caja"](L, "ladrillo", Marco((2.4, 1.2, 0)), (0, 0, h), (.9, .9, 3.4), hx("#b7a79a")); _g["E"] = g
modulo("natura", "cabana", f_cabana, [cj(0, -.9, 8.6, 9, -1, .35), cj(0, 0, 8.4, 6.8, 0, 3.0, 2, 3.4, 2.6)], (60, 200), 1400, 2)
def f_vigia(L, d):
    m, M = hx("#a8683f"), Marco((0, 0, 0)); [_det["varilla"](L, "madera", (sx * 2.6, sy * 2.6, -.5), (sx * 1.9, sy * 1.9, 12), .2, m, 6) for sx in (-1, 1) for sy in (-1, 1)]
    for z in (0, 4, 8):
        k0, k1 = 2.6 - .7 * z / 12, 2.6 - .7 * (z + 4) / 12
        for a in range(4): Q = Marco((0, 0, 0), a * 90); [_det["varilla"](L, "madera", Q(s * k0, k0, z), Q(-s * k1, k1, z + 4), .09, m * .9, 4) for s in (-1, 1)] if d < 2 else None; _det["caja"](L, "madera", Q, (0, k1, z + 3.9), (2 * k1, .14, .2), m)
        if z: _det["caja"](L, "madera", M, (0, 0, z - .1), (2 * k0 + .4, 2 * k0 + .4, .16), m * 1.05)
    _det["caja"](L, "madera", M, (0, 0, 12), (6.4, 6.4, .2), m); _det["caja"](L, "madera", M, (0, 0, 12.2), (4, 4, 1.1), PETROL); [_det["caja"](L, "liso", M, (a * 1.9, b * 1.9, 13.3), (.18, .18, 1.5), CREMA) for a in (-1, 1) for b in (-1, 1)]; cuad(L, "teja", [], m, (0, 0, 0)) if False else _det["torno"](L, "teja", M, (0, 0, 14.8), [(3.8, 0), (0, 1.9)], 4, CORAL); [_det["caja"](L, "liso", Marco((0, 0, 0), a * 90), (0, 3.15, 12.9), (6.3, .08, .1), CREMA) for a in range(4)]
modulo("natura", "vigia", f_vigia, dict(b=[cj(0, 0, 5.4, 5.4, 3.8, 4.06), cj(0, 0, 4.9, 4.9, 7.8, 8.06), cj(0, 0, 6.4, 6.4, 11.95, 12.2), cj(0, 0, 4, 4, 12.2, 16)], c=[cc(sx * 2.3, sy * 2.3, .25, 0, 11.9, 0) for sx in (-1, 1) for sy in (-1, 1)]), (70, 230), 9e9, 2)
def f_observatorio(L, d):
    M = Marco((0, 0, 0)); n = 24 if d == 0 else 14 if d == 1 else 9; p = hx("#efe6d4"); torno(L, "revoque", M, (0, 0, -3), [(15, 0), (15, 3.4), (14.4, 3.6)], n, BORDE); torno(L, "revoque", M, (0, 0, .6), [(9.4, 0), (9.4, 6.4), (9.8, 6.6), (9.8, 7.4), (9.2, 7.5)], n, p); A = np.linspace(0, math.pi / 2, 8 if d < 2 else 4); torno(L, "liso", M, (0, 0, 8.1), [(9.1 * math.cos(a), 9.1 * math.sin(a)) for a in A], n, hx("#7fc4cf"), False); [_det["varilla"](L, "liso", (s * 1.4, -9.2 * math.cos(a), 8.1 + 9.2 * math.sin(a)), (s * 1.4, -9.2 * math.cos(b), 8.1 + 9.2 * math.sin(b)), .16, CREMA, 4) for s in (-1, 1) for a, b in zip(A, A[1:])]; _det["varilla"](L, "liso", (0, -4, 13), (0, -11.5, 17.6), 1.05, BLANCO, 12 if d == 0 else 6)
    for i in range(8 if d < 2 else 0): Q = Marco((0, 0, 0), i * 45 + 22.5); K = Marco(Q.v * 9.35 - Q.u * .8, i * 45 + 22.5); _ventana1(L, K, 0, 1.6, 2, 5.2, "revoque", p, PETROL)
modulo("natura", "observatorio", f_observatorio, dict(b=[], c=[cc(0, 0, 14.6, -3, .6), cc(0, 0, 9.6, 0, 8.1), cc(0, 0, 7.6, 0, 13.2), cc(0, 0, 4.4, 0, 16.4)]), (100, 320), 9e9, 2)
def f_molino(L, d):
    M = Marco((0, 0, 0)); _det["torno"](L, "liso", M, (0, 0, -1), [(1.9, 0), (1.0, 40)], 14 if d == 0 else 7, BLANCO); _det["varilla"](L, "liso", (0, 2.2, 40), (0, -2.4, 40), 1.15, BLANCO, 10 if d == 0 else 6)
    for i in range(3):
        a = math.pi / 2 + i * 2.0944; o_ = np.array([math.cos(a), 0, math.sin(a)]); s = np.array([-math.sin(a), 0, math.cos(a)]); c_ = np.array([0, -2.6, 40]); P = [(0, .5, .5), (.12, 1.2, .5), (.5, .9, .3), (1, .1, .06)]
        for (t0, a0, b0), (t1, a1, b1) in zip(P, P[1:]): p, q = c_ + o_ * 20 * t0, c_ + o_ * 20 * t1; [cuad(L, "liso", [p - s * b0, p + s * a0, q + s * a1, q - s * b1], BLANCO if t0 < .5 else CREMA, (p + q) / 2 + [0, 9 * z, 0]) for z in (-1, 1)]
    _det["torno"](L, "liso", M, (0, 2.4, 39), [(0, 0)], 4, CORAL) if False else None
modulo("natura", "molino", f_molino, dict(b=[], c=[cc(0, 0, 1.6, 0, 40)]), (150, 450), 9e9, 2)
# ------------------------------------------------------------------ CAMPO DE ENTRENAMIENTO
def f_plataforma(L, d, h=4.5, w=9):
    M, p = Marco((0, 0, 0)), hx("#c9c4bb"); _det["caja"](L, "revoque", M, (0, 0, -.6), (w, w, h + .6 - .5), p); _det["caja"](L, "revoque", M, (0, 0, h - .5), (w + .7, w + .7, .5), hx("#e2ddd2"), .08 if d == 0 else 0); [_det["caja"](L, "liso", Marco((0, 0, 0), a), (0, w / 2 + .03, h - 1.5), (w * .8, .08, .5), CORAL) for a in (0, 90, 180, 270)]; [_det["caja"](L, "liso", Marco((0, 0, 0), a), (s * (w / 2 - .4), w / 2 + .05, -.5), (.8, .14, h), p * .9) for a in (0, 90, 180, 270) for s in (-1, 1)] if d == 0 else None
    n = 24 if d == 0 else 12; q = [(math.cos(t), math.sin(t)) for t in np.arange(n) * 6.2832 / n]; L.cara("liso", [(w * .34 * a, w * .34 * b, h + .015) for a, b in q], CORAL); L.cara("liso", [(w * .27 * a, w * .27 * b, h + .03) for a, b in q], hx("#e2ddd2")); L.cara("liso", [(w * .12 * a, w * .12 * b, h + .045) for a, b in q], CORAL)
for k, h_, w_ in (("plataforma_a", 4.5, 9), ("plataforma_b", 9, 10), ("plataforma_c", 17, 11), ("plataforma_d", 25, 12), ("plataforma_e", 33, 13)): modulo("arena", k, lambda L, d, h_=h_, w_=w_: f_plataforma(L, d, h_, w_), [cj(0, 0, w_ + .5, w_ + .5, -.6, h_)], (80, 260), 9e9, 1)
def f_diana(L, d):
    M = Marco((0, 0, 0)); n = 24 if d == 0 else 12; [_det["caja"](L, "madera", M, (s * 1.3, -.3, 0), (.2, .2, 3.6), hx("#a8683f")) for s in (-1, 1)]; [_det["varilla"](L, "madera", (s * 1.3, .3, 2.4), (s * 1.3, 1.6, 0), .1, hx("#a8683f"), 5) for s in (-1, 1)]; q = [(math.cos(t), math.sin(t)) for t in np.arange(n) * 6.2832 / n]; [cuad(L, "liso", [(r * a, -v, 2.2 + r * b) for a, b in q], c_, (0, -9, 2)) for r, v, c_ in ((1.7, .10, CREMA), (1.35, .12, CORAL), (1.0, .14, CREMA), (.65, .16, CORAL), (.28, .18, MIEL))]; cuad(L, "liso", [(1.7 * a, .05, 2.2 + 1.7 * b) for a, b in q], CREMA * .7, (0, 9, 2))
modulo("arena", "diana", f_diana, [cj(0, .1, 3.4, .5, 0, 3.8)], (50,), 400, 1)
def f_muro_prueba(L, d): M, p = Marco((0, 0, 0)), GRISH; _det["caja"](L, "revoque", M, (0, 0, -.3), (7, 1.1, 4.5), p, .08 if d == 0 else 0); [cuad(L, "liso", [(-3.2, s * -.57, z), (3.2, s * -.57, z), (3.2, s * -.57, z + .45), (-3.2, s * -.57, z + .45)], CORAL, (0, s * -9, z)) for s in (-1, 1) for z in (1.0, 2.6)]; [_det["caja"](L, "revoque", M, (u, 0, -.3), (.8, 1.9, 2.4), p * .92) for u in (-2.6, 2.6)]
modulo("arena", "muro_prueba", f_muro_prueba, [cj(0, 0, 7, 1.1, 0, 4.2)], (60,), 700, 1)
def f_columna(L, d): M, p = Marco((0, 0, 0)), hx("#e0d3bd"); n = 14 if d == 0 else 8; _det["caja"](L, "revoque", M, (0, 0, -.3), (2.8, 2.8, .8), p); _det["torno"](L, "revoque", M, (0, 0, .5), [(1.1, 0), (1.0, .3), (.92, 3.6), (.86, 7.0), (1.1, 7.3)], n, p); [_det["torno"](L, "liso", M, (0, 0, z), [(.97, 0), (.97, .07)], n, p * .7, False) for z in (2.3, 4.1, 5.9)]; _det["caja"](L, "revoque", M, (0, 0, 7.8), (2.6, 2.6, .7), p, .06 if d == 0 else 0)
modulo("arena", "columna", f_columna, [cj(0, 0, 2.8, 2.8, -.3, .5), cj(0, 0, 2.2, 2.2, 0, 8.5)], (60,), 1200, 1)
def f_grada(L, d):
    M, p = Marco((0, 0, 0)), hx("#d8cbb4"); [_det["caja"](L, "revoque", M, (0, 4 - i * 1.6, -.3), (20, 1.6, .9 + i * .75), p * (1 - .03 * (i % 2))) for i in range(6)]; [_det["caja"](L, "liso", M, (u, 4.3 - i * 1.6, .6 + i * .75), (2.6, .7, .1), [CORAL, PETROL, MIEL][(int(u) + i) % 3]) for i in range(6) for u in (-8, -5, -2, 2, 5, 8)] if d < 2 else None; _det["caja"](L, "revoque", M, (0, -5.6, -.3), (20.6, .7, 7.2), p * .92); [_det["varilla"](L, "liso", (u, 5.2, 5), (u, 5.2, 11), .12, HIERRO, 5) for u in (-9, 0, 9)]; cuad(L, "liso", [(-10, 6, 11), (10, 6, 11), (10, -2.5, 9.6), (-10, -2.5, 9.6)], CORAL, (0, 0, 99)); cuad(L, "liso", [(-10, 6, 10.9), (10, 6, 10.9), (10, -2.5, 9.5), (-10, -2.5, 9.5)], CREMA * .8, (0, 0, -99))
modulo("arena", "grada", f_grada, [cj(0, -4 + i * 1.6, 20, 1.6, -.3, .6 + i * .75) for i in range(6)] + [cj(0, 5.6, 20.6, .7, 0, 6.9), cj(0, 1.7, 20, 8.5, 9.6, 10.6)], (80, 260), 9e9, 2)
def f_portico(L, d):
    M, p = Marco((0, 0, 0)), hx("#e0d3bd"); [_det["caja"](L, "revoque", M, (s * 7, 0, -.4), (3, 3, 11), p, .1 if d == 0 else 0) for s in (-1, 1)]; [_det["caja"](L, "revoque", M, (s * 7, 0, 10.4), (3.8, 3.8, .8), CREMA) for s in (-1, 1)]; _det["caja"](L, "revoque", M, (0, 0, 11.2), (19, 3.4, 2.6), p); _det["caja"](L, "liso", M, (0, 0, 13.8), (20, 4.2, .6), CORAL); [cuad(L, "liso", [(k + 1.1 * a, s * -1.74, 12.5 + 1.1 * b) for a, b in ((-.3, 1), (.5, 1), (.1, .15), (.6, .15), (-.4, -1), (-.05, -.1), (-.6, -.1))], hx("#f0b44c"), (0, s * -99, 12)) for s in (-1, 1) for k in (0,)]; [_det["caja"](L, "liso", M, (s * 7, 1.6, 5), (1.4, .1, 4), CORAL) for s in (-1, 1)]
modulo("arena", "portico", f_portico, [cj(-7, 0, 3, 3, 0, 11.2), cj(7, 0, 3, 3, 0, 11.2), cj(0, 0, 20, 4.2, 11.2, 14.4)], (90, 280), 9e9, 1)

# =============================================================== CONSTRUCCIÓN Y EXPORTACIÓN
_mat = {}
def mat_(n):
    if n not in _mat: _mat[n] = bpy.data.materials.new(n)
    return _mat[n]
def malla(nombre, L):
    """Une todas las capas en una sola malla; el número de capa va en el alfa del color."""
    V, F, UV, C, N = [], [], [], [], []
    for k, q in L.m.items():
        b = len(V); u = np.array(q["UV"], float); c = np.array(q["C"], float)[:, :3]; cap = np.full(len(c), CAPA.get(k, 0), float)
        if k == "letreros":
            i = 0
            for f in q["F"]: s = list(f); alto_ = np.mean(u[s, 1]) > .5; cap[s] = 5 if alto_ else 6; u[s, 1] = np.clip((u[s, 1] - (.5 if alto_ else 0)) * 2, .002, .998)
        V += q["V"]; F += [tuple(i + b for i in f) for f in q["F"]]; UV.append(u); C.append(np.c_[np.clip(c, 0, 1), (cap + .5) / 16]); N += q["N"]
    me = bpy.data.meshes.new(nombre); me.from_pydata(V, [], F); UV, C = np.concatenate(UV), np.concatenate(C); li = [i for f in F for i in f]; me.uv_layers.new(name="UVMap").data.foreach_set("uv", UV[li].ravel()); a = me.color_attributes.new("Color", "FLOAT_COLOR", "POINT"); a.data.foreach_set("color", C.ravel()); me.color_attributes.active_color = a; me.materials.append(mat_("mundo")); me.update(); fn = [p.normal.copy() for p in me.polygons]; NN = [None] * len(V)
    for f, q in zip(F, fn):
        for i in f: NN[i] = tuple(q) if N[i] is None else N[i]
    me.normals_split_custom_set_from_vertices(NN); o = bpy.data.objects.new(nombre, me); sc.collection.objects.link(o); return o
def sombrear(o, n=28, d=2.2):
    """Oclusión por vértice: oscurece rincones, bajos de cornisa y el contacto con el suelo."""
    me = o.data; V = [v.co.copy() for v in me.vertices]; F = [tuple(p.vertices) for p in me.polygons]; b = len(V); X = max(9, max(abs(v.x) + 6 for v in V)); Y_ = max(9, max(abs(v.y) + 6 for v in V)); arb = BVHTree.FromPolygons(V + [Vector(p) for p in ((-X, -Y_, 0), (X, -Y_, 0), (X, Y_, 0), (-X, Y_, 0))], F + [(b, b + 1, b + 2, b + 3)]); r = np.random.default_rng(1); D = r.normal(size=(n, 3)); D /= np.linalg.norm(D, axis=1)[:, None]; D = [Vector(q) for q in D]; c0 = me.color_attributes["Color"].data; hecho = {}
    for p in me.polygons:
        q = p.normal; c_ = p.center
        for i in p.vertices:
            v = V[i]; k_ = (round(v.x, 2), round(v.y, 2), round(v.z, 2), round(q.x, 1), round(q.y, 1), round(q.z, 1)); a = hecho.get(k_)
            if a is None:
                k = 0.; o_ = v + (c_ - v) * .04 + q * .02
                for w in D: w = w if w.dot(q) > 0 else -w; h = arb.ray_cast(o_, (w + q * .3).normalized(), d); k += 0 if h[0] is None else 1 - h[3] / d
                a = hecho[k_] = 1 - .60 * min(1, 1.5 * k / n)
            c = c0[i].color; c0[i].color = (c[0] * a, c[1] * a, c[2] * (a * .85 + .15), c[3])
PAQ = sorted({m["p"] for m in MOD.values()}); META = {}
for paq in PAQ:
    if PEDIDO and paq not in PEDIDO: continue
    objs, META = [], {}
    for nombre, m in MOD.items():
        if m["p"] != paq: continue
        info, tam = [], None
        for d in range(m["n"] + 1):
            nivel(d); _g["rng"] = np.random.default_rng(m["s"]); TARJ.clear(); INST.clear(); COL["cajas"].clear(); COL["circulos"].clear(); L = Lote(); _g["E"] = L; m["fn"](L, d); suf = f"_{d}" if d else ""; t = 0
            if INST.get("maceta") and d == 0:      # macetas de las tiendas: dentro del módulo
                for x, y, z, r_, e_, k_ in INST["maceta"]: _det["maceta"](L, (x, y, z), .26 * e_, 1.2, k_ == 1)
            if L.m: o = malla(nombre + suf, L); sombrear(o) if m["ao"] and d < 2 else None; objs.append(o); t += sum(len(p.vertices) - 2 for p in o.data.polygons)
            if TARJ.get("hojas"): o2 = objeto_tarjetas(nombre + suf + "_h", TARJ["hojas"]); o2.data.materials.clear(); o2.data.materials.append(mat_("hojas")); objs.append(o2); t += 2 * len(TARJ["hojas"])
            info.append(t)
            if d == 0: P = np.array([v.co[:] for o_ in ([o] if L.m else []) + ([o2] if TARJ.get("hojas") else []) for v in o_.data.vertices]); tam = (P.min(0), P.max(0))
        c = m["col"]; c = c if isinstance(c, dict) else dict(b=c, c=[]); f = lambda v: round(float(v), 3)
        # al juego: x, z = -y
        META[nombre] = dict(p=paq, min=[f(tam[0][0]), f(tam[0][2]), f(-tam[1][1])], max=[f(tam[1][0]), f(tam[1][2]), f(-tam[0][1])], lod=[min(1e6, q) for q in m["lod"]][:m["n"]], lejos=min(1e6, m["lejos"]), n=m["n"] + 1, b=[[f(q[0]), f(-q[1]), f(q[2]), f(q[3]), f(q[4]), f(q[5]), f(math.radians(q[6])), q[7], f(q[8]), f(q[9])] for q in c["b"]], c=[[f(q[0]), f(-q[1]), *map(f, q[2:5]), q[5]] for q in c["c"]])
        print(f"{nombre:18s} {info}", flush=True)
    bpy.ops.object.select_all(action="DESELECT"); [o.select_set(True) for o in objs]; r_ = f"{SAL}/mod_{paq}.glb"; bpy.ops.export_scene.gltf(filepath=r_, use_selection=True, export_format="GLB", export_image_format="NONE", export_materials="EXPORT", export_vertex_color="ACTIVE", export_all_vertex_colors=False, export_normals=True, export_yup=True, export_animations=False, export_apply=False, export_draco_mesh_compression_enable=False); print(paq, os.path.getsize(r_) // 1024, "KB"); json.dump(META, open(f"{AQUI}/datos/modulos_{paq}.json", "w")); bpy.ops.wm.save_as_mainfile(filepath=f"{AQUI}/modulos_{paq}.blend", compress=True)
    for o in objs: bpy.data.objects.remove(o)
    [bpy.data.meshes.remove(q) for q in list(bpy.data.meshes)]
