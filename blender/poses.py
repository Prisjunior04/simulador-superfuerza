"""Poses del héroe: matemáticas del esqueleto y todos los clips de animación.

Lo usan 03_animar_exportar.py (héroe desde cero) y 08_movimiento.py (solo animaciones sobre heroe.blend).
Las poses se describen con controles legibles (pelvis, columna, manos y pies) y un
pequeño IK propio las convierte en rotaciones de hueso, fotograma a fotograma.
Facing: el héroe mira a -Y; su derecha es -X. Giro (yaw) positivo = hacia su izquierda.
"""
import math, numpy as np
from mathutils import Matrix, Vector
from scipy.interpolate import PchipInterpolator
from malla import unit, smoothstep
FPS = 30; HU, NOM, REP = {}, [], {}
def iniciar(huesos):
    """huesos: {nombre: (padre, cabeza, punta)}"""
    HU.clear(); HU.update(huesos); NOM.clear()
    while len(NOM) < len(HU): NOM.extend([n for n in HU if n not in NOM and (not HU[n][0] or HU[n][0] in NOM)])   # padres antes que hijos

# ---------------------------------------------------------------- matemáticas de pose
def rx(a): a = math.radians(a); c, s = math.cos(a), math.sin(a); return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])
def ry(a): a = math.radians(a); c, s = math.cos(a), math.sin(a); return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
def rz(a): a = math.radians(a); c, s = math.cos(a), math.sin(a); return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
def eje(u, a): return np.array(Matrix.Rotation(math.radians(a), 3, Vector(u)))
def eul(p): return rz(p[1]) @ rx(p[0]) @ ry(p[2])     # (inclinación, giro, ladeo): + = adelante, izquierda, derecha
def marco(d, polo): d = unit(d); s = unit(np.cross(d, polo)); return np.stack([d, s, np.cross(s, d)], 1)
def bisagra(d, s): d = unit(d); s = unit(s - d * (d @ s)); return np.stack([d, s, np.cross(s, d)], 1)
def ik(a, b, L1, L2, polo):
    v = b - a; L = np.linalg.norm(v); L = min(max(L, abs(L1 - L2) + .01), (L1 + L2) * .9985); u = unit(v); p = unit(polo - u * (polo @ u)); x = (L1 ** 2 - L2 ** 2 + L ** 2) / (2 * L); h = math.sqrt(max(L1 ** 2 - x ** 2, 0)); return a + u * x + p * h, a + u * L
cab = lambda n: HU[n][1]; col = lambda n: HU[n][2]
def esqueleto(c):
    """c: diccionario de controles -> {hueso: (rotación mundial delta, posición de cabeza)}"""
    R, P = {}, {}
    R["pelvis"] = eul(c["pelvis_r"]); P["pelvis"] = cab("pelvis") + c["pelvis"]
    def hijo(n, rot): p = HU[n][0]; P[n] = P[p] + R[p] @ (cab(n) - cab(p)); R[n] = rot
    ch = R["pelvis"] @ eul(c["torso"]); 
    for i, n in enumerate(("spine_01", "spine_02", "spine_03")): hijo(n, R["pelvis"] @ eul(np.array(c["torso"]) * (i + 1) / 3))
    cz = eul(c["cabeza"])                       # la cabeza se orienta respecto al mundo
    q = Matrix(ch.tolist()).to_quaternion().slerp(Matrix(cz.tolist()).to_quaternion(), .45); hijo("neck_01", np.array(q.to_matrix())); hijo("head", cz)
    for l, s in (("l", 1), ("r", -1)):
        k = c[f"clav_{l}"]; hijo(f"clavicle_{l}", ch @ ry(-s * k[0]) @ rz(-s * k[1]))      # (subir, adelantar)
        a, b, m = cab(f"upperarm_{l}"), cab(f"lowerarm_{l}"), cab(f"hand_{l}"); L1, L2 = np.linalg.norm(b - a), np.linalg.norm(m - b); U = ch
        P[f"upperarm_{l}"] = P[f"clavicle_{l}"] + R[f"clavicle_{l}"] @ (a - cab(f"clavicle_{l}")); A = P[f"upperarm_{l}"]
        t = np.array(c[f"mano_{l}"], float) * (s, 1, 1); po = np.array(c[f"codo_{l}"], float) * (s, 1, 1); B = A + U @ t * (L1 + L2); cod, mu = ik(A, B, L1, L2, U @ po)
        # polo de reposo: dirección del codo respecto a la línea hombro-muñeca
        pr = unit((b - a) - unit(m - a) * ((b - a) @ unit(m - a))); pp = unit((cod - A) - unit(mu - A) * ((cod - A) @ unit(mu - A))) if np.linalg.norm(mu - A) < (L1 + L2) * .998 else unit(U @ po)
        R[f"upperarm_{l}"] = marco(cod - A, pp) @ marco(b - a, pr).T; g = c[f"giro_{l}"] * s
        P[f"lowerarm_{l}"] = cod; ant = marco(mu - cod, pp) @ marco(m - b, pr).T; ejm = unit(mu - cod); R[f"lowerarm_{l}"] = eje(ejm, g * .55) @ ant
        P[f"hand_{l}"] = mu; mb = R[f"lowerarm_{l}"]; hm = unit(cab(f"middle_01_{l}") - m); al = eje(ejm, g * .45) @ mb
        # muñeca: flexión hacia la palma / desvío
        pal = unit(np.cross(cab(f"index_01_{l}") - m, cab(f"pinky_01_{l}") - m)) * s; lat = np.cross(hm, pal); recta = marco(m - b, pal) @ marco(hm, pal).T
        mq = Matrix(np.eye(3).tolist()).to_quaternion().slerp(Matrix(recta.tolist()).to_quaternion(), c[f"recta_{l}"]); R[f"hand_{l}"] = al @ np.array(mq.to_matrix()) @ eje(lat, c[f"muneca_{l}"])
        cu = c[f"puno_{l}"]
        for fi, f in enumerate(("index", "middle", "ring", "pinky")):
            d = unit(col(f"{f}_03_{l}") - cab(f"{f}_01_{l}")); e = unit(np.cross(d, pal)); acc = R[f"hand_{l}"]
            for k_, (nu, am) in enumerate((("01", 82), ("02", 98), ("03", 62))): acc = acc @ eje(e, am * cu * (1 + .03 * fi) + (5 + fi * 3) * (1 - cu)); n = f"{f}_{nu}_{l}"; hijo(n, acc)
        d = unit(col(f"thumb_03_{l}") - cab(f"thumb_01_{l}")); acc = R[f"hand_{l}"]; e = unit(np.cross(d, unit(pal * .55 + unit(cab(f"middle_02_{l}") - cab(f"thumb_02_{l}")))))
        for nu, am in (("01", 22), ("02", 38), ("03", 52)): acc = acc @ eje(e, am * cu); hijo(f"thumb_{nu}_{l}", acc)
        # pierna
        a, b, m, bl = cab(f"thigh_{l}"), cab(f"calf_{l}"), cab(f"foot_{l}"), cab(f"ball_{l}"); L1, L2 = np.linalg.norm(b - a), np.linalg.norm(m - b); P[f"thigh_{l}"] = P["pelvis"] + R["pelvis"] @ (a - cab("pelvis")); A = P[f"thigh_{l}"]
        pi = np.array(c[f"pie_{l}"], float); pr_ = c[f"pie_r_{l}"]; F_ = rz(pr_[1] * s) @ rx(-pr_[0]); suelo = np.array([pi[0] * s, pi[1], pi[2]])     # punto bajo la bola del pie
        bola = suelo + np.array([0, 0, bl[2]]); tob = bola + F_ @ (m - bl); po = rz(pr_[1] * s * .8) @ np.array([s * .10, -1, .0]); rod, tb = ik(A, tob, L1, L2, po); por = np.array([s * .10, -1, 0.])
        eje_r = np.cross(tb - A, po)      # la bisagra de la rodilla no se invierte aunque la pierna pase de la horizontal
        R[f"thigh_{l}"] = bisagra(rod - A, eje_r) @ marco(b - a, por).T; P[f"calf_{l}"] = rod; R[f"calf_{l}"] = bisagra(tb - rod, eje_r) @ marco(m - b, por).T; P[f"foot_{l}"] = tb; R[f"foot_{l}"] = F_
        P[f"ball_{l}"] = tb + F_ @ (bl - m); R[f"ball_{l}"] = rz(pr_[1] * s) @ rx(-min(pr_[0], 0) * (1 - c[f"dedos_{l}"]) - max(0, pr_[0]) * .25)
    for n in NOM:
        if n not in R: hijo(n, R[HU[n][0]])
    return R, P

# ---------------------------------------------------------------- controles base
BASE = dict(pelvis=(0, 0, -.055), pelvis_r=(4, -14, 0), torso=(5, 6, 0), cabeza=(2, 0, 0), clav_l=(0, 0), clav_r=(0, 0),
    mano_l=(.34, -.30, -.80), codo_l=(.75, .75, .1), giro_l=20, muneca_l=8, recta_l=.5, puno_l=.80, mano_r=(.40, -.16, -.84), codo_r=(.8, .7, .1), giro_r=20, muneca_r=8, recta_r=.5, puno_r=.92,
    pie_l=(.185, -.265, 0), pie_r_l=(0, 10), pie_r=(.215, .085, 0), pie_r_r=(0, 38), dedos_l=0, dedos_r=0)
def pose(b=BASE, **k): q = dict(b); q.update(k); return q
def vec(p): return np.concatenate([np.atleast_1d(np.array(p[k], float)) for k in BASE])
def desv(v):
    o, r = 0, {}
    for k in BASE: n = np.size(BASE[k]); r[k] = v[o:o + n] if np.ndim(BASE[k]) else v[o]; o += n
    return r
def claves(lista):
    """[(tiempo, pose)] -> función suave que respeta los extremos (sin rebotes raros)."""
    t = [a for a, _ in lista]; f = PchipInterpolator(t, np.array([vec(p) for _, p in lista]), axis=0); return lambda s: desv(f(np.clip(s, t[0], t[-1])))

# Segundos que cada parte va por delante (+) o por detrás (-) de la clave: manda la cadera, sigue el torso y al final llegan los brazos.
ADELANTO = dict(pelvis_r=.022, torso=.006, clav_l=-.004, clav_r=-.004, cabeza=-.016, mano_l=-.022, codo_l=-.022, giro_l=-.030, muneca_l=-.036, mano_r=-.022, codo_r=-.022, giro_r=-.030, muneca_r=-.036)
def capas(lista, fuerza=1.0, fijo=(), exacto=None, margen=.06):
    """Como claves(), pero con las partes desfasadas para que el cuerpo no se mueva en bloque.
    fijo: controles sin desfase. exacto: instante (el impacto) en que todos coinciden con su clave. En los extremos no hay desfase."""
    f = claves(lista); a, z = lista[0][0], lista[-1][0]; grupos = {}
    for k in BASE: grupos.setdefault(0 if k in fijo else ADELANTO.get(k, 0) * fuerza, []).append(k)
    def g(t):
        w = smoothstep(0, margen, t - a) * smoothstep(0, margen, z - t) * (1 if exacto is None else smoothstep(0, margen, abs(t - exacto))); r = {}
        for d, ks in grupos.items(): q = f(t + d * w); r.update({k: q[k] for k in ks})
        return r
    return g


# ================================================================ movimiento
# Los pies mandan: cada clip fija dónde está cada pie sobre el suelo y el cuerpo se mueve encima.
# Las duraciones son múltiplos de 1/30 s para que el exportador caiga en la última clave.
# Estas constantes se copian en src/movimiento.js: si cambias una, cambia la otra.
V_CORRER, FRENADA = 5.8, 13.0          # velocidad de carrera (m/s) y deceleración del frenado (m/s²)
GIRO_CICLO = 100.0                     # grados que gira el cuerpo en un ciclo de "girar"
MARCHA = dict(caminar=(0.0, 1.10), trotar=(.5, 22 / 30), correr=(1.0, .60), correr_extremo=(2.0, .80))      # mezcla, duración del clip
TALON, PUNTA, L1B, L2B = .211, .139, .265, .284      # del punto bajo la bola del pie al talón y a la punta; brazo y antebrazo
def curva(xs, ys): f = PchipInterpolator(xs, ys, axis=0); return lambda k: f(min(max(k, xs[0]), xs[-1]))
def ciclo(xs, ys):
    """Curva periódica suave por puntos (xs en 0..1)."""
    n = len(xs); f = PchipInterpolator([x + i for i in (-1, 0, 1) for x in xs], list(ys) * 3, axis=0); return lambda k: f(k % 1)
def apoyo(x, ade, alto, an, giro, dedos=1.0):
    """Pie -> controles. ade: metros hacia delante de la bola del pie, alto: hueco bajo la suela, an: + puntera arriba.
    La suela nunca baja de `alto`: con la puntera arriba pivota en el talón y con el talón arriba, en la bola."""
    a = math.radians(an)
    if an >= 0: z, y = max(math.sin(a) * TALON, 0), -ade - TALON * (1 - math.cos(a))
    else: z, y = max(math.sin(-a * (1 - dedos)) * PUNTA, 0), -ade
    return (x, y, alto + z), (an, giro), dedos if an < 0 else 0.0
def pies(iz, de): (a, b, c), (d, e, f) = apoyo(*iz), apoyo(*de); return dict(pie_l=a, pie_r_l=b, dedos_l=c, pie_r=d, pie_r_r=e, dedos_r=f)
def brazo(lado, hombro, codo, abre=12, cruza=14):
    """Brazo por articulaciones: hombro (+ delante), flexión del codo, separación del cuerpo y cierre del antebrazo hacia dentro."""
    h, k, ab, cr = map(math.radians, (hombro, codo, abre, cruza)); u = np.array([math.sin(ab), -math.sin(h) * math.cos(ab), -math.cos(h) * math.cos(ab)]); t = h + k
    f = unit(np.array([math.sin(ab) * .8 - math.sin(cr) * math.sin(k), -math.sin(t), -math.cos(t)])); return {f"mano_{lado}": tuple((u * L1B + f * L2B) / (L1B + L2B)), f"codo_{lado}": tuple(u)}

# reposo: dos respiraciones y un cambio de peso muy lento
def reposo(t):
    f = 2 * math.pi * t / 3.2; s, c, w = math.sin(f), math.sin(f - .8), math.sin(math.pi * t / 3.2)
    return pose(pelvis=(.010 * w, 0, -.056 - .0045 * s), pelvis_r=(4, -14, .7 * w), torso=(5 - 1.5 * c, 6, -.8 * w), cabeza=(2 + .8 * math.sin(f - 1.3), 1.6 * math.sin(math.pi * t / 3.2 - .7), .4 * w), clav_l=(2.6 * c, 0), clav_r=(2.6 * c, 0),
        mano_l=(.36 + .008 * c, -.30 - .008 * math.sin(f - 1.1), -.80 + .010 * c), mano_r=(.42 + .008 * c, -.16 - .008 * math.sin(f - 1.1), -.84 + .010 * c))

def marcha(v):
    """Ciclo de marcha: v=0 caminar, .5 trotar, 1 correr, 2 carrera extrema. Fase 0 = el pie izquierdo toca el suelo."""
    m = lambda a, b, c, d=None: float(np.interp(v, [0, .5, 1, 2], [a, b, c, c if d is None else d]))
    ap, za, dl = m(.61, .42, .33, .16), m(.385, .43, .47, .52), m(.03, .00, -.02, -.08)      # fracción de apoyo, media zancada, centro de la zancada
    an = curva([0, .14, .30, .52, .80, 1], [m(20, 9, 3), m(3, 1, 0), 0, m(-2, -6, -10), m(-20, -32, -38), m(-46, -52, -56)])
    va_an = curva([0, .18, .45, .75, 1], [m(-46, -52, -56), m(-54, -66, -76), m(-22, -42, -54), m(12, 0, -10), m(20, 9, 3)])
    va_y = curva([0, .12, .32, .55, .78, .90, 1], np.array([-1, m(-.93, -1.04, -1.10), m(-.42, -.62, -.72), m(.28, .16, .10), m(.92, .88, .86), m(1.05, 1.08, 1.10), 1]) * za)
    va_z = curva([0, .12, .32, .55, .78, .90, 1], [0, m(.035, .11, .17), m(.050, .23, .36, .44), m(.030, .19, .32, .42), m(.030, .10, .16, .24), m(.018, .045, .06), 0])
    def pie(ph):
        ph %= 1
        if ph < ap: k = ph / ap; return (m(.105, .085, .07), dl + za * (1 - 2 * k), 0, float(an(k)), m(8, 5, 3))
        k = (ph - ap) / (1 - ap); return (m(.100, .085, .075), dl + float(va_y(k)), float(va_z(k)), float(va_an(k)), m(8, 5, 3))
    zan = 2 * za / ap
    def f(ph):
        a = 2 * math.pi * ph; medio = math.pi * ap; g = math.cos(a - .15); cad = math.sin(a + m(.25, .45, .55))       # g=1: pierna izquierda delante; cad>0: peso en la izquierda
        rebote = math.cos(2 * (a - medio))           # 1 en mitad del apoyo
        alt = m(-.066, -.088, -.092, -.125) + rebote * m(.017, -.026, -.040, -.030)       # caminar: alto sobre la pierna de apoyo; correr: hundido
        def br(l, s):
            b, r = -s * math.cos(a - .28), -s * math.cos(a - .75)      # brazo contrario a la pierna; el antebrazo llega un poco después
            return brazo(l, m(3, -2, -6, -58) + m(21, 32, 44, 17) * b, m(24, 68, 92, 20) + m(9, 14, 16, 9) * r, m(13, 15, 19, 36), m(12, 22, 26, 0) + m(4, 8, 12, 0) * b)      # carrera extrema: los brazos van barridos atrás por el viento
        return pose(pelvis=(m(.020, .014, .010) * cad, m(0, -.01, -.02, -.05), alt), pelvis_r=(m(2, 6, 8, 24) + m(.8, 1.5, 2) * rebote, -m(6, 9, 12) * g, m(2.6, 3, 3.4) * cad), torso=(m(3, 5, 7, 22) - m(.6, 1.5, 2.5) * math.cos(2 * (a - medio) - .7), m(11, 18, 25, 17) * math.cos(a - .30), -m(3.2, 4, 4.6) * cad),
            cabeza=(m(1, 3, 5, 4) + m(.6, 1.2, 1.6) * math.cos(2 * (a - medio) - 1.2), m(1, 1.5, 2) * math.cos(a - .5), m(.4, .8, 1) * cad), clav_l=(m(.5, 1.5, 3) * rebote, -m(3, 6, 9) * math.cos(a - .3)), clav_r=(m(.5, 1.5, 3) * rebote, m(3, 6, 9) * math.cos(a - .3)),
            **br("l", 1), **br("r", -1), giro_l=m(14, 8, 4), giro_r=m(14, 8, 4), puno_l=m(.55, .8, .92), puno_r=m(.6, .85, .95), recta_l=m(.5, .7, .85), recta_r=m(.5, .7, .85), muneca_l=m(8, 5, 2), muneca_r=m(8, 5, 2), **pies(pie(ph), pie(ph + .5)))
    f.zancada = zan; return f

# ---- pies en el mundo: lista de apoyos [(despega, aterriza, lado, delante, giro)] mientras el cuerpo avanza
def pasos(ini, lista, alto=.07, puntera=(-34, 12)):
    """ini: (lado, delante, giro) del primer apoyo. Devuelve t -> (lado, delante, alto, an, giro) en el mundo."""
    L = [(*q, alto, *puntera) if len(q) == 5 else q for q in lista]
    def f(t):
        act, asienta = np.array(ini, float), 0.0          # asienta: puntera que aún baja tras aterrizar
        for d, h, x, y, g, z, p0, p1 in L:
            n = np.array((x, y, g), float)
            if t >= h: act = n; asienta = p1 * max(0, 1 - (t - h) / .09); continue
            if t > d: k = (t - d) / (h - d); return (*(act + (n - act) * smoothstep(0, 1, k))[:2], z * math.sin(math.pi * k ** .85), float(np.interp(k, [0, .3, .7, 1], [p0 * .8, p0, p1 * .6, p1])), (act + (n - act) * smoothstep(0, 1, k))[2])
            k = max(0, 1 - (d - t) / .12); return (act[0], act[1], 0, p0 * .8 * k * k if k > 0 else asienta, act[2])
        return act[0], act[1], 0, asienta, act[2]
    return f
IZ0, DE0 = (.185, .265, 10), (.215, -.085, 38)       # huella del reposo
def espejo(p):
    """Refleja una pose izquierda-derecha."""
    q = {}
    for k, x in p.items():
        if k[-2:] in ("_l", "_r") and k != "pelvis_r": q[k[:-1] + ("r" if k[-1] == "l" else "l")] = x
        elif k == "pelvis": q[k] = (-x[0], x[1], x[2])
        else: q[k] = (x[0], -x[1], -x[2])
    return q

# frenado: el cuerpo pierde velocidad de forma constante y los pies clavan dos pasos cortos
T_PARA = V_CORRER / FRENADA; D_PARA = V_CORRER ** 2 / (2 * FRENADA); T_FRENAR = 29 / 30
def recorrido(t): t = min(t, T_PARA); return V_CORRER * t - FRENADA * t * t / 2
def frenar(primero):
    """primero: pie que clava antes ("r" o "l"). Termina en la huella exacta del reposo."""
    S = D_PARA
    if primero == "r": de = pasos((.09, -.42, 6), [(.0, .13, .13, 1.0, 14, .09, -30, 16), (.60, .80, DE0[0], S + DE0[1], DE0[2], .05, -26, 4)]); iz = pasos((.09, .02, 6), [(.13, .36, IZ0[0], S + IZ0[1], IZ0[2], .13, -58, 15)])
    else: iz = pasos((.09, -.42, 6), [(.0, .13, .13, 1.0, 10, .09, -30, 16), (.44, .62, IZ0[0], S + IZ0[1], IZ0[2], .07, -30, 8)]); de = pasos((.09, .02, 6), [(.13, .36, .17, S + .20, 16, .13, -58, 15), (.64, .82, DE0[0], S + DE0[1], DE0[2], .05, -10, -8)])
    s = 1 if primero == "l" else -1
    c = curva([0, .10, .22, .36, T_PARA + .06, .64, .80, T_FRENAR], np.array([      # altura, atrás, inclinación pelvis, giro, torso, giro torso, brazo primero, brazo segundo, codos, separación
        [-.10, 0, 5, 9, 5, -12, -26, 24, 86, 18], [-.145, .075, -7, 13, 1, -15, 14, 20, 60, 34], [-.205, .125, -10, 6, 6, -9, 38, -8, 44, 48], [-.190, .090, -4, -8, 12, 7, 24, 6, 42, 44], [-.140, .02, 4, -10, 13, 7, 4, 15, 42, 30], [-.088, -.004, 5, -6, 7, 3, 6, 12, 34, 19], [-.066, 0, 4.4, -1, 5.5, 1, 8, 8, 30, 16], [-.056, 0, 4, 0, 5, 0, 8, 8, 28, 15]]))
    P0 = reposo(0)
    def f(t):
        z, y, ip, gp, it, gt, b1, b2, co, ab = c(t); x = recorrido(t); q = lambda p: (p[0], p[1] - x, *p[2:]); k = smoothstep(.55, T_FRENAR, t); o = "l" if primero == "r" else "r"; b0 = smoothstep(.30, .80, t)
        r = pose(pelvis=(.018 * s * math.sin(math.pi * min(1, t / .5)), y, z), pelvis_r=(ip, s * gp - 14 * b0, 0), torso=(it, s * gt + 6 * b0, 0), cabeza=(3 + 3 * math.sin(math.pi * min(1, t / .6)), 0, 0), clav_l=(4 * (1 - k), 0), clav_r=(4 * (1 - k), 0), **brazo(primero, b1, co, ab), **brazo(o, b2, co, ab), giro_l=12, giro_r=12, puno_l=.7, puno_r=.8, **pies(q(iz(t)), q(de(t))))
        return {n: tuple(np.array(r[n]) * (1 - k) + np.array(P0[n]) * k) if np.ndim(r[n]) else r[n] * (1 - k) + P0[n] * k for n in BASE} if k > 0 else r
    return f

IZG, DEG = (.200, .13, 14), (.205, -.02, 28)       # base algo más ancha para que los pies no se crucen
# girar en el sitio: el cuerpo gira de forma continua y cada pie da un paso; el que apoya no se mueve en el mundo
def girar(s):
    """s=1 izquierda, -1 derecha. Fase 0..1 = GIRO_CICLO grados."""
    def huella(p0, lado, a, b, k):
        """posición de un pie respecto al cuerpo, que ya lleva girados k*GIRO_CICLO grados"""
        k %= 1; med = (a + b) / 2; u = smoothstep(a, b, k); ang = s * GIRO_CICLO * (u - k + med - .5); x, y, g = p0[0] * lado, -p0[1], p0[2] * lado
        r = rz(ang) @ np.array([x, y, 0]); z = 0; an = 0
        if a < k < b: q = (k - a) / (b - a); z = .065 * math.sin(math.pi * q ** .85); an = float(np.interp(q, [0, .3, .75, 1], [-26, -30, 2, 0]))
        else: q = min((a - k) % 1 / .14, 1); an = -26 * (1 - q) ** 2
        return (r[0] * lado, -r[1], z, an, (g + ang) * lado)
    def f(k):
        a = 2 * math.pi * k; w = math.sin(a) * s         # cambia el peso al pie que se queda
        iz, de = ((.06, .44), (.56, .94)) if s > 0 else ((.56, .94), (.06, .44)); b = math.cos(a - .6)
        return pose(pelvis=(-.030 * math.sin(a) * s, 0, -.080 - .012 * math.cos(2 * a)), pelvis_r=(5, -8 + s * (7 + 5 * math.cos(2 * a)), -1.6 * w), torso=(6, 5 + s * 9, 1.5 * w), cabeza=(3, s * 22, 0), clav_l=(1, 0), clav_r=(1, 0),
            **brazo("l", 6 - 8 * s + 5 * b, 34, 18), **brazo("r", 6 + 8 * s - 5 * b, 34, 18), giro_l=14, giro_r=14, puno_l=.75, puno_r=.85, **pies(huella(IZG, 1, *iz, k), huella(DEG, -1, *de, k)))
    return f

# salto: agacharse, despegar, caer y absorber. En el aire manda la velocidad vertical (ver src/movimiento.js)
Q0 = dict(reposo(0)); H0 = pies((*IZ0[:2], 0, 0, IZ0[2]), (*DE0[:2], 0, 0, DE0[2]))
AGACHA = pose(pelvis=(0, .085, -.300), pelvis_r=(24, -10, 0), torso=(22, 4, 0), cabeza=(-6, 0, 0), clav_l=(-3, -10), clav_r=(-3, -10), **brazo("l", -56, 20, 24, 0), **brazo("r", -60, 20, 24, 0), puno_l=.85, puno_r=.95, giro_l=10, giro_r=10, **H0)
ESTIRA = pose(pelvis=(0, -.05, .045), pelvis_r=(1, -8, 0), torso=(-9, 6, 0), cabeza=(-14, 0, 0), clav_l=(14, 6), clav_r=(8, 4), **brazo("l", 104, 40, 28, 0), **brazo("r", 58, 58, 32, 0), puno_l=.8, puno_r=.95, **pies((.165, .17, 0, -52, 8), (.17, -.10, 0, -60, 18)))
SUBE = pose(pelvis=(0, -.02, .02), pelvis_r=(4, 10, 0), torso=(-4, -10, 0), cabeza=(-8, 0, 0), clav_l=(12, 4), clav_r=(3, -4), **brazo("l", 78, 52, 40), **brazo("r", -22, 44, 38), puno_l=.7, puno_r=.95, **pies((.13, -.34, .16, -58, 6, .3), (.14, .26, .44, -26, 8, .3)))
CIMA = pose(pelvis=(0, 0, .0), pelvis_r=(9, 8, 0), torso=(7, -8, 0), cabeza=(5, 0, 0), clav_l=(8, 2), clav_r=(7, 0), **brazo("l", 40, 40, 62, 0), **brazo("r", -20, 40, 60, 0), puno_l=.5, puno_r=.8, **pies((.14, -.32, .27, -52, 8, .3), (.15, .26, .37, -14, 10, .3)))
CAE = pose(pelvis=(0, .01, -.01), pelvis_r=(6, -2, 0), torso=(8, 0, 0), cabeza=(12, 0, 0), clav_l=(12, 0), clav_r=(12, 0), **brazo("l", 24, 34, 78, 0), **brazo("r", -6, 40, 78, 0), puno_l=.4, puno_r=.6, **pies((.17, .14, .10, -22, 9, .4), (.19, -.06, .14, -24, 24, .4)))
TOCA = pose(pelvis=(0, .02, -.065), pelvis_r=(9, -8, 0), torso=(8, 3, 0), cabeza=(9, 0, 0), clav_l=(10, 0), clav_r=(10, 0), **brazo("l", 18, 32, 74, 0), **brazo("r", -2, 38, 74, 0), puno_l=.45, puno_r=.6, **pies((*IZ0[:2], 0, -10, 10), (*DE0[:2], 0, -14, 36)))
HUNDE = pose(pelvis=(.012, .095, -.315), pelvis_r=(24, -13, 0), torso=(25, 6, 1), cabeza=(6, 0, 0), clav_l=(-4, 2), clav_r=(-4, 2), **brazo("l", 6, 34, 36), **brazo("r", -16, 38, 38), puno_l=.8, puno_r=.95, **H0)
HUNDE2 = pose(HUNDE, pelvis=(.012, .085, -.290), torso=(27, 6, 1), cabeza=(0, 0, 0), **brazo("l", -8, 28, 28), **brazo("r", -28, 30, 30))
SUBE2 = pose(pelvis=(.004, .008, -.044), pelvis_r=(4, -14, 0), torso=(4, 6, 0), cabeza=(-1, 0, 0), clav_l=(3, 0), clav_r=(3, 0), **brazo("l", 13, 32, 19), **brazo("r", 5, 28, 20), puno_l=.8, puno_r=.92, **H0)
PREPARA = [(0, Q0), (4 / 30, AGACHA)]; T_SUBE, T_CAE, T_ATERRIZA = 1 / 3, 1 / 3, .60

# ================================================================ superfuerza
def mano_en(c, lado, punto):
    """Coloca la muñeca en un punto del mundo (respecto a la raíz) y devuelve la pose."""
    R, P = esqueleto(c); s = 1 if lado == "l" else -1; t = R["spine_03"].T @ (np.array(punto, float) - P[f"upperarm_{lado}"]) / (L1B + L2B); return pose(c, **{f"mano_{lado}": (t[0] * s, t[1], t[2])})
S_AGACHA = pose(pelvis=(0, .13, -.43), pelvis_r=(34, -12, 0), torso=(30, 4, 0), cabeza=(-6, 0, 0), clav_l=(-4, -14), clav_r=(-4, -14), **brazo("l", -74, 16, 30, 0), **brazo("r", -78, 16, 30, 0), puno_l=.9, puno_r=1, giro_l=0, giro_r=0, **pies((.21, .24, 0, 0, 12), (.24, -.12, 0, -14, 34)))
S_TIEMBLA = pose(S_AGACHA, pelvis=(0, .145, -.475), pelvis_r=(38, -12, 0), torso=(33, 4, 0), cabeza=(-14, 0, 0))
# sale como una flecha: pecho arriba, brazos barridos atrás, y abre la zancada en el aire
S_SALE = pose(pelvis=(0, -.05, .05), pelvis_r=(6, -6, 0), torso=(-13, 4, 0), cabeza=(-28, 0, 0), clav_l=(6, -10), clav_r=(6, -10), **brazo("l", -30, 14, 24, 0), **brazo("r", -34, 14, 24, 0), puno_l=.9, puno_r=1, **pies((.11, .05, 0, -64, 6), (.13, -.12, 0, -66, 10)))
S_VUELA = pose(pelvis=(0, 0, .03), pelvis_r=(15, 8, 0), torso=(-15, -8, 0), cabeza=(-24, 0, 0), clav_l=(6, -12), clav_r=(6, -12), **brazo("l", -40, 16, 32, 0), **brazo("r", -46, 16, 32, 0), puno_l=.85, puno_r=1, **pies((.10, -.34, .13, -70, 4, .1), (.12, .24, .48, -38, 6, .2)))
S_PLANEA = pose(S_VUELA, pelvis_r=(19, 7, 2), torso=(-10, -6, 2), cabeza=(-12, 0, 0), **brazo("l", -30, 20, 46, 0), **brazo("r", -40, 22, 44, 0), **pies((.10, -.42, .22, -70, 4, .1), (.12, .28, .46, -34, 6, .2)))
S_CIMA = pose(pelvis=(0, 0, 0), pelvis_r=(16, -10, 3), torso=(4, -12, 3), cabeza=(14, 0, 0), clav_l=(8, 4), clav_r=(12, -14), **brazo("l", 38, 30, 58, 0), mano_r=(.62, .30, .06), codo_r=(.75, .75, .3), giro_r=20, recta_r=1, muneca_r=0, puno_l=.35, puno_r=1, **pies((.13, -.38, .34, -62, 6, .2), (.15, .28, .44, -24, 10, .2)))
# cae con el puño cargado sobre la cabeza y lo clava al tocar
S_CAE = pose(pelvis=(0, 0, -.02), pelvis_r=(25, -22, 4), torso=(12, -22, 6), cabeza=(28, 0, 0), clav_l=(8, 10), clav_r=(18, -18), **brazo("l", 62, 22, 34, 0), mano_r=(.42, .24, .48), codo_r=(.85, .55, .2), giro_r=20, recta_r=1, muneca_r=0, puno_l=.3, puno_r=1, **pies((.17, .22, .26, -14, 10, .3), (.19, -.34, .40, -56, 16, .2)))
S_CAE2 = pose(S_CAE, pelvis_r=(29, -26, 4), torso=(16, -28, 6), cabeza=(32, 0, 0), clav_r=(20, -22), mano_r=(.42, .32, .50))
S_TOCA = lambda: mano_en(pose(pelvis=(.01, .06, -.30), pelvis_r=(27, -4, 0), torso=(28, 8, 2), cabeza=(18, 0, 0), clav_l=(10, -6), clav_r=(4, 14), **brazo("l", -26, 26, 60, 0), codo_r=(.9, .5, .3), giro_r=10, puno_l=.6, puno_r=1, recta_r=1, muneca_r=0, **pies((.20, .27, 0, -4, 14), (.22, -.24, 0, -48, 24))), "r", (-.31, -.46, .50))
S_HUNDE = lambda: mano_en(pose(pelvis=(.02, .10, -.575), pelvis_r=(32, -14, 0), torso=(37, 12, 3), cabeza=(14, 0, 0), clav_l=(6, -16), clav_r=(-2, 14), **brazo("l", -84, 12, 40, 0), codo_r=(.9, .5, .3), giro_r=10, puno_l=.8, puno_r=1, recta_r=1, muneca_r=0, **pies((.20, .27, 0, 0, 14), (.22, -.24, 0, -62, 24))), "r", (-.30, -.42, .175))
S_AGUANTA = lambda: mano_en(pose(S_HUNDE(), pelvis=(.02, .10, -.545), pelvis_r=(30, -15, 0), torso=(33, 9, 3), cabeza=(-6, 0, 0), clav_l=(3, -12), **brazo("l", -70, 16, 38, 0)), "r", (-.30, -.42, .175))
S_SUBE = pose(pelvis=(.005, .04, -.24), pelvis_r=(16, -14, 0), torso=(20, 6, 0), cabeza=(6, 0, 0), clav_l=(0, -4), clav_r=(0, 4), **brazo("l", -18, 26, 32), **brazo("r", -6, 24, 46), puno_l=.85, puno_r=1, **pies((.20, .27, 0, 0, 14), (.22, -.24, 0, -40, 28)))
S_YERGUE = pose(pelvis=(.004, .0, -.075), pelvis_r=(5, -14, 0), torso=(3, 6, 0), cabeza=(-3, 0, 0), clav_l=(4, 0), clav_r=(4, 0), **brazo("l", 4, 26, 20), **brazo("r", 0, 24, 21), puno_l=.8, puno_r=.95, **H0)
def con_talon(p, an): return (*p[:3], min(p[3], float(an)), p[4])      # pie apoyado con el talón levantado
_aterriza, _cae = [], []
def super_caer(t):
    if not _cae: _cae.append(capas([(0, S_CIMA), (.40, S_CAE), (.86, S_CAE2), (1.0, S_TOCA())], 1.6))
    return _cae[0](t)
def super_aterrizar(t):
    """Aterrizaje con el puño en el suelo. Se arma al usarlo porque necesita las medidas del esqueleto."""
    if not _aterriza:
        f, iz, de = capas([(0, S_TOCA()), (.045, S_HUNDE()), (.12, S_HUNDE()), (.36, S_AGUANTA()), (.62, S_SUBE), (.86, S_YERGUE), (32 / 30, Q0)], fijo=("mano_r", "codo_r")), pasos((.20, .27, 14), [(.80, .96, *IZ0, .03, -14, 6)]), pasos((.22, -.24, 24), [(.56, .76, *DE0, .06, -44, 0)])
        tal = curva([0, .045, .40, .62], [-48, -62, -60, -44]); PUNO = (-.30, -.42, .175)
        def clava(t):      # el puño no se mueve del suelo mientras el cuerpo se asienta y empieza a subir
            c = f(t); w = smoothstep(.02, .045, t) * (1 - smoothstep(.36, .52, t)); g = mano_en(c, "r", PUNO)["mano_r"]; return pose(c, mano_r=tuple(np.array(c["mano_r"]) * (1 - w) + np.array(g) * w))
        _aterriza.append(lambda t: pose(clava(t), **pies(iz(t), con_talon(de(t), tal(t)) if t < .56 else de(t))))
    return _aterriza[0](t)
T_PATINA, T_DERRAPE = .60, 32 / 30       # lo que tarda en pararse desde la velocidad máxima; y con la incorporación
_derrape = []
def derrapar(t):
    """Frenazo desde la carrera extrema: se pone de lado, patina bajo con la mano rozando el suelo y se incorpora con un paso."""
    if not _derrape:
        LE = dict(clav_l=(6, 4), puno_l=.35, puno_r=.15, recta_r=.3, muneca_r=-24, codo_r=(.7, .8, .3), giro_r=0)
        A = pose(pelvis=(0, .16, -.26), pelvis_r=(-8, -40, 0), torso=(10, 8, 0), cabeza=(6, 2, 0), **brazo("l", 46, 40, 44, 0), **brazo("r", -40, 30, 50, 0), puno_l=.5, puno_r=.6)
        B = lambda z, ip, g: mano_en(pose(pelvis=(.02, .22, z), pelvis_r=(ip, g, 4), torso=(30, 4, 14), cabeza=(8, 6, -4), **brazo("l", 64, 26, 58, 0), **LE), "r", (-.40, .40, .13))
        C = pose(pelvis=(.01, .10, -.22), pelvis_r=(6, -30, 0), torso=(16, 8, 3), cabeza=(5, 2, 0), **brazo("l", 22, 34, 34, 0), **brazo("r", -14, 28, 36, 0), puno_l=.6, puno_r=.8)
        f = capas([(0, A), (.12, B(-.46, 8, -58)), (.40, B(-.48, 6, -60)), (.55, B(-.44, 10, -52)), (.76, C), (.92, SUBE2), (T_DERRAPE, Q0)], .7, fijo=("mano_r", "codo_r"))
        iz = pasos((.16, .50, -34), [(.62, .82, *IZ0, .06, -20, 10)]); de = pasos((.24, -.18, 58), [(.80, .97, *DE0, .05, -24, 2)]); _derrape.append((f, iz, de))
    f, iz, de = _derrape[0]; k = (math.sin(t * 74) + .5 * math.sin(t * 131)) * max(0, 1 - t / T_PATINA); q = f(t)
    return pose(q, pelvis=tuple(np.array(q["pelvis"]) + (0, 0, .004 * k)), **pies(iz(t), de(t)))
def girar_clip(s): f = girar(s); return lambda t: f(t / .60)

MOVIMIENTO = {"reposo": (6.4, reposo)}
for _n, (_v, _d) in MARCHA.items(): MOVIMIENTO[_n] = (_d, (lambda f, d: lambda t: f(t / d))(marcha(_v), _d))
ZANCADA = {n: marcha(v).zancada for n, (v, _) in MARCHA.items()}
MOVIMIENTO |= {"girar_izq": (.60, girar_clip(1)), "girar_der": (.60, girar_clip(-1)), "frenar_izq": (T_FRENAR, frenar("l")), "frenar_der": (T_FRENAR, frenar("r")),
    "salto_preparar": (4 / 30, claves(PREPARA)), "salto_subir": (T_SUBE, capas([(0, ESTIRA), (.13, SUBE), (T_SUBE, CIMA)])), "salto_caer": (T_CAE, capas([(0, CIMA), (.20, CAE), (T_CAE, TOCA)])),
    "salto_aterrizar": (T_ATERRIZA, capas([(0, TOCA), (.085, HUNDE), (.17, HUNDE2), (.40, SUBE2), (T_ATERRIZA, Q0)])),
    "super_preparar": (.3, claves([(0, Q0), (.17, S_AGACHA), (.3, S_TIEMBLA)])), "super_subir": (1.0, capas([(0, S_SALE), (.12, S_VUELA), (.66, S_PLANEA), (1.0, S_CIMA)], 1.6)),
    "super_caer": (1.0, super_caer), "super_aterrizar": (32 / 30, super_aterrizar), "derrapar": (T_DERRAPE, derrapar)}

# ================================================================ golpe
# Tres puñetazos que se encadenan con el mismo botón. Tiempos (salida, impacto) copiados en src/heroe.js -> GOLPES.
# Referencia de movimiento: puño cargado alto junto a la cabeza, zancada en el aire con la cadera por delante del puño,
# brazo que sigue de largo tras el impacto y, en el último, giro agachado que sale en diagonal hacia arriba.
# Entre la salida y el impacto el juego adelanta la raíz: en ese tramo los dos pies van en el aire.
P0 = reposo(0)
GD = dict(giro_r=20, puno_r=1, recta_r=1, muneca_r=0); GI = dict(giro_l=20, puno_l=1, recta_l=1, muneca_l=0)
def golpe_clip(lista, exacto, iz, de, tal):
    """lista de poses del cuerpo + huellas (pasos) + curva de talón del pie de atrás."""
    tal = curva(*tal); f = []
    def g(t):
        if not f: f.append(capas([(a, p() if callable(p) else p) for a, p in lista], exacto=exacto))      # al usarlo: las poses que apuntan a un punto necesitan las medidas del esqueleto
        return pose(f[0](t), **pies(iz(t), con_talon(de(t), tal(t))))
    return g
# 1 · directo de derecha
D_CARGA = pose(P0, pelvis=(-.05, .09, -.17), pelvis_r=(12, -36, 3), torso=(14, -24, 5), cabeza=(6, 0, 0), clav_r=(12, -14), clav_l=(4, 12), mano_r=(.46, .26, .02), codo_r=(.85, .7, .35), **GD, mano_l=(-.02, -.82, -.04), codo_l=(.8, -.1, -.55), giro_l=0, puno_l=.35, muneca_l=-12, recta_l=.8)
D_TOPE = pose(D_CARGA, pelvis=(-.07, .13, -.235), pelvis_r=(17, -48, 4), torso=(20, -38, 7), clav_r=(18, -24), mano_r=(.42, .34, .20), cabeza=(8, 0, 0))
D_VUELA = pose(D_TOPE, pelvis=(-.01, -.10, -.150), pelvis_r=(20, 2, 0), torso=(18, -34, 4), clav_r=(16, -24), mano_r=(.46, .30, .18), mano_l=(.16, -.62, -.20), puno_l=.8)
D_DA_ = pose(pelvis=(.035, -.225, -.235), pelvis_r=(12, 34, -3), torso=(13, 40, -4), cabeza=(8, 2, 0), clav_r=(4, 32), clav_l=(0, -18), mano_r=(.45, -.93, .07), codo_r=(.75, .2, -.55), giro_r=62, puno_r=1, recta_r=1, muneca_r=0, mano_l=(.44, .42, -.30), codo_l=(.6, 1, .2), **GI)
D_DA = lambda: mano_en(D_DA_, "r", (-.05, -1.3, 1.02))      # brazo estirado al frente, a la altura del pecho
D_EMPUJA = lambda: mano_en(pose(D_DA_, pelvis=(.045, -.265, -.255), torso=(16, 48, -5), clav_r=(3, 38)), "r", (.02, -1.3, .98))
D_SIGUE = pose(D_DA_, pelvis=(.055, -.255, -.225), pelvis_r=(17, 42, -4), torso=(24, 54, -7), cabeza=(9, 8, 0), clav_r=(0, 30), mano_r=(.16, -.80, -.34), codo_r=(.95, .1, .1), giro_r=44, mano_l=(.50, .34, -.16))
VUELVE = pose(pelvis=(.01, -.08, -.105), pelvis_r=(7, 4, 0), torso=(9, 16, 0), cabeza=(4, 3, 0), mano_r=(.30, -.42, -.62), giro_r=30, mano_l=(.42, -.06, -.70), puno_l=.9, puno_r=1)
golpe = golpe_clip([(0, P0), (.12, D_CARGA), (.27, D_TOPE), (.335, D_TOPE), (.385, D_VUELA), (.44, D_DA), (.54, D_EMPUJA), (.70, D_SIGUE), (.80, D_SIGUE), (1.0, VUELVE), (1.2, P0)], .44,
    pasos(IZ0, [(.20, .44, .15, .60, 4, .20, -30, 14), (.94, 1.12, *IZ0, .05, -16, 8)]), pasos(DE0, [(.31, .46, .22, -.36, 32, .13, -58, -34), (.80, .98, *DE0, .05, -40, 0)]), ([0, .10, .30, .48, .80, .98], [0, 0, -34, -48, -46, 0]))
# 2 · cruzado de izquierda: sale de la torsión en que quedó el directo
C_DA_ = pose(pelvis=(-.03, -.215, -.235), pelvis_r=(12, -34, 3), torso=(13, -42, 5), cabeza=(8, -2, 0), clav_l=(4, 34), clav_r=(2, -20), mano_l=(.45, -.93, .07), codo_l=(.75, .2, -.55), giro_l=62, puno_l=1, recta_l=1, muneca_l=0, mano_r=(.44, .30, -.02), codo_r=(.8, .8, .2), **GD)
C_CARGA = pose(D_SIGUE, pelvis=(.05, -.17, -.245), torso=(22, 58, -7), clav_l=(12, -22), mano_l=(.46, .32, .10), codo_l=(.85, .7, .35), mano_r=(.30, -.70, -.20))
C_DA = lambda: mano_en(C_DA_, "l", (.05, -1.3, 1.02))
C_EMPUJA = lambda: mano_en(pose(C_DA_, pelvis=(-.04, -.250, -.255), torso=(16, -50, 6), clav_l=(3, 40)), "l", (-.02, -1.3, .98))
C_SIGUE = pose(C_DA_, pelvis=(-.05, -.235, -.230), pelvis_r=(17, -40, 4), torso=(24, -54, 8), cabeza=(9, -6, 0), clav_l=(0, 30), mano_l=(.18, -.80, -.32), codo_l=(.95, .1, .1), giro_l=44, mano_r=(.46, .30, -.10))
C_VUELVE = pose(VUELVE, pelvis_r=(7, -18, 0), torso=(9, -6, 0), mano_l=(.30, -.42, -.62), mano_r=(.44, -.02, -.74))
E1I, E1D = (.15, .60, 4), (.22, -.36, 32)      # postura abierta en la que se encadenan los golpes
golpe_izq = golpe_clip([(0, D_SIGUE), (.09, C_CARGA), (.13, C_CARGA), (.21, C_DA), (.31, C_EMPUJA), (.46, C_SIGUE), (.56, C_SIGUE), (.78, C_VUELVE), (1.0, P0)], .21,
    pasos(E1I, [(.07, .21, *E1I, .09, -14, 12), (.74, .92, *IZ0, .05, -16, 8)]), pasos(E1D, [(.09, .23, *E1D, .07, -58, -40), (.58, .76, *DE0, .05, -40, 0)]), ([0, .58, .76], [-46, -46, 0]))
# 3 · ascendente: se recoge girado y bajo, y explota en diagonal hacia arriba
U_CARGA = pose(C_SIGUE, pelvis=(-.07, -.02, -.400), pelvis_r=(26, -46, 6), torso=(30, -44, 9), cabeza=(-2, 0, 0), clav_r=(-4, -14), mano_r=(.50, .34, -.62), codo_r=(.6, 1, .2), giro_r=10, mano_l=(.10, -.66, .02), codo_l=(.9, -.1, -.4), puno_l=.6)
U_SALE = pose(U_CARGA, pelvis=(-.02, -.12, -.300), pelvis_r=(20, 0, 2), torso=(20, -34, 5), mano_r=(.46, .06, -.74), mano_l=(.24, -.52, -.16))
U_DA_ = pose(pelvis=(.02, -.20, -.100), pelvis_r=(4, 34, -3), torso=(-2, 38, -4), cabeza=(-8, 2, 0), clav_r=(10, 26), clav_l=(0, -18), mano_r=(.26, -.80, .22), codo_r=(.55, .1, -.85), giro_r=-40, puno_r=1, recta_r=1, muneca_r=0, mano_l=(.46, .36, -.44), codo_l=(.6, 1, .2), **GI)
U_DA = lambda: mano_en(U_DA_, "r", (.06, -.78, 1.36))
U_ARRIBA = pose(U_DA_, pelvis=(.03, -.19, -.010), pelvis_r=(-3, 44, -5), torso=(-12, 44, -8), cabeza=(-22, 4, 0), clav_r=(24, 12), mano_r=(.52, -.24, .80), codo_r=(.9, -.2, -.3), giro_r=-20, mano_l=(.52, .40, -.52))
U_BAJA = pose(U_ARRIBA, pelvis=(.02, -.13, -.120), pelvis_r=(5, 20, -1), torso=(5, 26, -2), cabeza=(0, 3, 0), clav_r=(8, 10), mano_r=(.70, -.52, -.06), codo_r=(.9, .3, -.2), giro_r=20, mano_l=(.46, .06, -.72))
golpe_alto = golpe_clip([(0, C_SIGUE), (.13, U_CARGA), (.20, U_CARGA), (.245, U_SALE), (.30, U_DA), (.40, U_ARRIBA), (.62, pose(U_ARRIBA, pelvis=(.03, -.18, -.025), torso=(-9, 42, -7))), (.86, U_BAJA), (1.06, VUELVE), (1.25, P0)], .30,
    pasos(E1I, [(.16, .30, *E1I, .10, -18, 10), (1.0, 1.17, *IZ0, .05, -16, 8)]), pasos(E1D, [(.18, .32, .22, -.26, 30, .08, -60, -50), (.86, 1.04, *DE0, .05, -40, 0)]), ([0, .20, .32, .42, .62, .86, 1.04], [-46, -56, -56, -66, -62, -44, 0]))
# 4 · ráfaga: ocho puños en bucle, alternando mano y altura, sobre la misma postura abierta. El juego la reproduce de 1,3 a 2,3 veces más deprisa.
RAF_N, RAF_T = 8, .20                       # puños por vuelta y segundos de clip entre impactos: copiados en src/heroe.js -> RAFAGA
RAF_P = [(-.10, 1.10), (.12, 1.24), (-.26, 1.30), (.24, 1.00), (-.02, 1.36), (.04, .92), (-.22, .94), (.26, 1.32)]      # (lado, altura) de cada puño; pares = derecha
def _rafaga(k):
    x, z = RAF_P[k % RAF_N]; d = k % 2 == 0; s = 1 if d else -1; a, b = ("r", "l") if d else ("l", "r"); v = (z - 1.12) * 30
    c = pose(pelvis=(.022 * s, -.175, -.225 - .02 * (k % 4 > 1)), pelvis_r=(13, 15 * s, -2 * s), torso=(15 - v * .7, 27 * s, -4 * s), cabeza=(7, 3 * s, 0), **{f"clav_{a}": (4 + v * .4, 32), f"clav_{b}": (2, -18), f"codo_{a}": (.8, .2, -.5), f"giro_{a}": 60,
        f"mano_{b}": (.40, .16, -.10 + .10 * (k % 3 - 1)), f"codo_{b}": (.62, .9, -.1), f"giro_{b}": 14, "puno_l": 1, "puno_r": 1, "recta_l": 1, "recta_r": 1, "muneca_l": 0, "muneca_r": 0})
    return mano_en(c, a, (x, -1.3, z))
_raf = []
def rafaga(t):
    if not _raf:
        L = []
        for k in range(-3, RAF_N + 3):
            c, sig, ti = _rafaga(k % RAF_N), _rafaga((k + 1) % RAF_N), (k + .5) * RAF_T; L += [(ti, c), (ti + .045, pose(c, pelvis_r=tuple(np.array(c["pelvis_r"]) * (1, 1.1, 1))))]      # el brazo aguanta un instante fuera: se lee aunque vaya deprisa
        _raf.append(claves(L))
    return pose(_raf[0](t % (RAF_N * RAF_T)), **pies((*E1I[:2], 0, 0, E1I[2]), (*E1D[:2], 0, -46, E1D[2])))
# 5 · golpe final: se hunde y se retuerce con el puño muy atrás, mira desde abajo, y sale en una zancada larguísima que se queda clavada
SR_BAJA = pose(pelvis=(-.05, .00, -.36), pelvis_r=(24, -40, 4), torso=(26, -34, 8), cabeza=(-2, 4, 0), clav_r=(10, -20), clav_l=(2, 16), mano_r=(.50, .44, -.06), codo_r=(.7, .9, .35), **GD, mano_l=(.02, -.80, -.22), codo_l=(.9, -.1, -.35), giro_l=10, puno_l=.4, muneca_l=-10, recta_l=.8)
SR_TOPE = pose(SR_BAJA, pelvis=(-.07, .04, -.43), pelvis_r=(28, -54, 5), torso=(30, -44, 10), cabeza=(-10, 6, 0), clav_r=(14, -28), mano_r=(.44, .54, .06))
SR_VUELA = pose(SR_TOPE, pelvis=(-.01, -.12, -.27), pelvis_r=(24, 0, 1), torso=(22, -40, 6), mano_r=(.48, .40, .08), mano_l=(.18, -.58, -.24), puno_l=.8, cabeza=(4, 2, 0))
SR_DA_ = pose(D_DA_, pelvis=(.04, -.27, -.36), pelvis_r=(16, 38, -3), torso=(16, 46, -5), cabeza=(6, 2, 0), clav_r=(4, 38), mano_l=(.48, .46, -.22))
SR_DA = lambda: mano_en(SR_DA_, "r", (-.02, -1.5, .95))
SR_CLAVA = lambda: mano_en(pose(SR_DA_, pelvis=(.05, -.32, -.39), pelvis_r=(18, 44, -4), torso=(20, 54, -6)), "r", (.02, -1.6, .90))
SR_SUBE = pose(D_SIGUE, pelvis=(.03, -.16, -.20), pelvis_r=(12, 24, -2), torso=(16, 30, -3), mano_l=(.46, .10, -.50))
SR_I, SR_D = (.15, .80, 4), (.22, -.52, 30)
golpe_serio = golpe_clip([(0, lambda: _rafaga(1)), (.14, SR_BAJA), (.26, SR_TOPE), (.335, SR_TOPE), (.385, SR_VUELA), (.44, SR_DA), (.56, SR_CLAVA), (.95, SR_CLAVA), (1.18, SR_SUBE), (1.45, VUELVE), (1.7, P0)], .44,
    pasos(E1I, [(.31, .46, *SR_I, .13, -34, 16), (1.12, 1.36, *IZ0, .07, -20, 8)]), pasos(E1D, [(.32, .47, *SR_D, .10, -62, -52), (1.00, 1.20, *DE0, .07, -46, 0)]), ([0, .14, .30, .47, .95, 1.2], [-46, -40, -50, -60, -60, 0]))
GOLPES = {"golpe": (1.2, golpe), "golpe_izq": (1.0, golpe_izq), "golpe_alto": (1.25, golpe_alto), "rafaga": (RAF_N * RAF_T, rafaga), "golpe_serio": (1.7, golpe_serio)}
CLIPS = MOVIMIENTO | GOLPES

def matrices(c):
    """Pose -> matrix_basis por hueso (espacio local de Blender)."""
    R, P = esqueleto(c); out = {}; W = {}
    for n in NOM:
        M = np.eye(4); M[:3, :3] = R[n] @ REP[n][:3, :3]; M[:3, 3] = P[n]; W[n] = M; p = HU[n][0]
        L = np.linalg.inv(REP[p]) @ REP[n] if p else REP[n]; out[n] = np.linalg.inv(L) @ (np.linalg.inv(W[p]) @ M if p else M)
    return out

def escribir_clips(ao, clips, sc=None):
    """Crea una acción y una pista NLA por clip (reemplaza las del mismo nombre)."""
    import bpy
    (sc or bpy.context.scene).render.fps = FPS; REP.clear(); REP.update({b.name: np.array(b.matrix_local) for b in ao.data.bones}); ao.animation_data_create()
    for pb in ao.pose.bones: pb.rotation_mode = "QUATERNION"
    for t in list(ao.animation_data.nla_tracks):
        if t.name in clips: ao.animation_data.nla_tracks.remove(t)
    for nom, (dur, f) in clips.items():
        if nom in bpy.data.actions: bpy.data.actions.remove(bpy.data.actions[nom])
        ac = bpy.data.actions.new(nom); ac.use_fake_user = True; ao.animation_data.action = ac; n = max(4, round(dur * FPS)); prev = {}      # la última clave cae justo en la duración, aunque no sea fotograma entero
        for i in range(n + 1):
            fr = i / n * dur * FPS
            for h, M in matrices(f(i / n * dur)).items():
                pb = ao.pose.bones[h]; l, q, _ = Matrix(M.tolist()).decompose()
                if h in prev and prev[h].dot(q) < 0: q.negate()
                prev[h] = q; pb.rotation_quaternion = q; pb.keyframe_insert("rotation_quaternion", frame=fr)
                if h == "pelvis": pb.location = l; pb.keyframe_insert("location", frame=fr)
        t = ao.animation_data.nla_tracks.new(); t.name = nom; t.strips.new(nom, 0, ac); t.mute = nom != "reposo"
    ao.animation_data.action = None
def exportar_glb(ruta):
    import bpy
    bpy.ops.export_scene.gltf(filepath=ruta, export_format="GLB", export_animation_mode="NLA_TRACKS", export_image_format="WEBP", export_image_quality=86, export_vertex_color="ACTIVE", export_normals=True, export_tangents=False, export_skins=True, export_influence_nb=4, export_optimize_animation_size=True, export_def_bones=False, export_morph=True, export_morph_normal=False, export_morph_tangent=False, export_yup=True)
