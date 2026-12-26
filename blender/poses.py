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
            return brazo(l, m(3, -2, -6, -14) + m(21, 32, 44, 58) * b, m(24, 68, 92, 84) + m(9, 14, 16) * r, m(13, 15, 16, 20), m(12, 22, 30) + m(4, 8, 12) * b)
        return pose(pelvis=(m(.020, .014, .010) * cad, m(0, -.01, -.02, -.05), alt), pelvis_r=(m(2, 6, 8, 18) + m(.8, 1.5, 2) * rebote, -m(6, 9, 12) * g, m(2.6, 3, 3.4) * cad), torso=(m(3, 5, 7, 17) - m(.6, 1.5, 2.5) * math.cos(2 * (a - medio) - .7), m(11, 18, 25, 30) * math.cos(a - .30), -m(3.2, 4, 4.6) * cad),
            cabeza=(m(1, 3, 5, 9) + m(.6, 1.2, 1.6) * math.cos(2 * (a - medio) - 1.2), m(1, 1.5, 2) * math.cos(a - .5), m(.4, .8, 1) * cad), clav_l=(m(.5, 1.5, 3) * rebote, -m(3, 6, 9) * math.cos(a - .3)), clav_r=(m(.5, 1.5, 3) * rebote, m(3, 6, 9) * math.cos(a - .3)),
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
        [-.10, 0, 5, 9, 5, -12, -26, 24, 86, 18], [-.125, .055, -3, 9, 0, -10, 8, 16, 66, 27], [-.165, .10, -7, 3, 2, -4, 26, 4, 54, 36], [-.150, .075, -3, -7, 6, 5, 16, 14, 48, 33], [-.125, .02, 3, -9, 9, 5, 4, 15, 42, 26], [-.088, -.004, 5, -6, 7, 3, 6, 12, 34, 19], [-.066, 0, 4.4, -1, 5.5, 1, 8, 8, 30, 16], [-.056, 0, 4, 0, 5, 0, 8, 8, 28, 15]]))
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
AGACHA = pose(pelvis=(0, .075, -.265), pelvis_r=(20, -10, 0), torso=(17, 4, 0), cabeza=(-4, 0, 0), clav_l=(-2, -8), clav_r=(-2, -8), **brazo("l", -42, 26, 22, 0), **brazo("r", -46, 26, 22, 0), puno_l=.85, puno_r=.95, giro_l=10, giro_r=10, **H0)
ESTIRA = pose(pelvis=(0, -.05, .045), pelvis_r=(3, -8, 0), torso=(-3, 4, 0), cabeza=(-8, 0, 0), clav_l=(12, 6), clav_r=(12, 6), **brazo("l", 60, 46, 34, 0), **brazo("r", 48, 50, 34, 0), puno_l=.85, puno_r=.95, **pies((.165, .17, 0, -52, 8), (.17, -.10, 0, -56, 18)))
SUBE = pose(pelvis=(0, -.02, .02), pelvis_r=(7, 4, 0), torso=(6, -6, 0), cabeza=(-2, 0, 0), clav_l=(9, 4), clav_r=(9, 4), **brazo("l", 58, 66, 34), **brazo("r", 14, 70, 40), puno_l=.8, puno_r=.95, **pies((.14, -.20, .20, -50, 6, .4), (.15, .20, .36, -22, 10, .3)))
CIMA = pose(pelvis=(0, 0, .0), pelvis_r=(9, 5, 0), torso=(9, -6, 0), cabeza=(5, 0, 0), clav_l=(7, 2), clav_r=(7, 2), **brazo("l", 34, 54, 50, 4), **brazo("r", 0, 58, 54, 4), puno_l=.65, puno_r=.8, **pies((.15, -.22, .25, -44, 8, .4), (.16, .19, .33, -14, 12, .3)))
CAE = pose(pelvis=(0, .01, -.01), pelvis_r=(7, -2, 0), torso=(8, 0, 0), cabeza=(10, 0, 0), clav_l=(9, 0), clav_r=(9, 0), **brazo("l", 18, 40, 62, 0), **brazo("r", 2, 44, 62, 0), puno_l=.5, puno_r=.65, **pies((.17, .12, .10, -22, 9, .4), (.19, -.02, .13, -20, 24, .4)))
TOCA = pose(pelvis=(0, .02, -.055), pelvis_r=(8, -8, 0), torso=(8, 3, 0), cabeza=(8, 0, 0), clav_l=(7, 0), clav_r=(7, 0), **brazo("l", 12, 36, 58, 0), **brazo("r", 0, 40, 58, 0), puno_l=.5, puno_r=.65, **pies((*IZ0[:2], 0, -10, 10), (*DE0[:2], 0, -14, 36)))
HUNDE = pose(pelvis=(.01, .085, -.270), pelvis_r=(19, -12, 0), torso=(19, 5, 0), cabeza=(2, 0, 0), clav_l=(-3, 2), clav_r=(-3, 2), **brazo("l", 16, 40, 34), **brazo("r", -4, 44, 36), puno_l=.8, puno_r=.95, **H0)
SUBE2 = pose(pelvis=(.004, .012, -.090), pelvis_r=(7, -14, 0), torso=(8, 6, 0), cabeza=(3, 0, 0), clav_l=(1, 0), clav_r=(1, 0), **brazo("l", 12, 32, 17), **brazo("r", 4, 28, 18), puno_l=.8, puno_r=.92, **H0)
PREPARA = [(0, Q0), (4 / 30, AGACHA)]; T_SUBE, T_CAE, T_ATERRIZA = 1 / 3, 1 / 3, .60

# ================================================================ superfuerza
def mano_en(c, lado, punto):
    """Coloca la muñeca en un punto del mundo (respecto a la raíz) y devuelve la pose."""
    R, P = esqueleto(c); s = 1 if lado == "l" else -1; t = R["spine_03"].T @ (np.array(punto, float) - P[f"upperarm_{lado}"]) / (L1B + L2B); return pose(c, **{f"mano_{lado}": (t[0] * s, t[1], t[2])})
S_AGACHA = pose(pelvis=(0, .12, -.40), pelvis_r=(30, -10, 0), torso=(26, 4, 0), cabeza=(-8, 0, 0), clav_l=(-4, -14), clav_r=(-4, -14), **brazo("l", -62, 22, 30, 0), **brazo("r", -66, 22, 30, 0), puno_l=1, puno_r=1, giro_l=0, giro_r=0, **pies((.21, .24, 0, 0, 12), (.24, -.12, 0, -14, 34)))
S_TIEMBLA = pose(S_AGACHA, pelvis=(0, .13, -.44), pelvis_r=(33, -10, 0), torso=(28, 4, 0))
S_SALE = pose(pelvis=(0, -.04, .05), pelvis_r=(2, -6, 0), torso=(-9, 6, 0), cabeza=(-24, 0, 0), clav_l=(0, -8), clav_r=(20, 8), **brazo("l", -26, 24, 20, 0), **brazo("r", 138, 34, 16, 0), puno_l=1, puno_r=1, **pies((.11, .05, 0, -60, 6), (.13, -.12, 0, -62, 10)))
S_VUELA = pose(pelvis=(0, 0, .03), pelvis_r=(10, -8, 0), torso=(-6, 9, 0), cabeza=(-20, 0, 0), clav_l=(0, -8), clav_r=(20, 8), **brazo("l", -34, 30, 24, 0), **brazo("r", 146, 26, 14, 0), puno_l=1, puno_r=1, **pies((.10, -.22, .10, -66, 6, .2), (.13, .10, .34, -52, 8, .2)))
S_CIMA = pose(pelvis=(0, 0, 0), pelvis_r=(14, 4, 0), torso=(12, -6, 0), cabeza=(14, 0, 0), clav_l=(8, 0), clav_r=(8, 0), **brazo("l", 16, 42, 74, 0), **brazo("r", 26, 52, 70, 0), puno_l=.6, puno_r=.8, **pies((.15, -.26, .30, -56, 10, .3), (.17, .20, .40, -20, 12, .3)))
S_CAE = pose(pelvis=(0, 0, -.02), pelvis_r=(22, 6, 0), torso=(18, -6, 0), cabeza=(26, 0, 0), clav_l=(12, -4), clav_r=(12, -4), **brazo("l", -26, 34, 78, 0), **brazo("r", -14, 46, 74, 0), puno_l=.5, puno_r=1, **pies((.18, .16, .22, -10, 12, .3), (.20, -.22, .30, -48, 20, .3)))
S_TOCA = pose(pelvis=(0, .02, -.10), pelvis_r=(14, -8, 0), torso=(16, -4, 0), cabeza=(18, 0, 0), clav_l=(10, 0), clav_r=(10, 0), **brazo("l", -20, 34, 70, 0), **brazo("r", 40, 60, 40, 0), puno_l=.7, puno_r=1, **pies((.20, .27, 0, -4, 14), (.22, -.24, 0, -36, 24)))
S_HUNDE = lambda: mano_en(pose(pelvis=(.02, .10, -.55), pelvis_r=(30, -16, 0), torso=(34, 8, 3), cabeza=(10, 0, 0), clav_l=(4, -14), clav_r=(-2, 10), **brazo("l", -78, 14, 42, 0), codo_r=(.9, .5, .3), giro_r=10, puno_l=.8, puno_r=1, recta_r=1, muneca_r=0, **pies((.20, .27, 0, 0, 14), (.22, -.24, 0, -62, 24))), "r", (-.30, -.42, .14))
S_AGUANTA = lambda: mano_en(pose(S_HUNDE(), pelvis=(.02, .10, -.53), pelvis_r=(29, -16, 0), torso=(32, 8, 3), cabeza=(2, 0, 0)), "r", (-.30, -.42, .14))
S_SUBE = pose(pelvis=(.005, .03, -.22), pelvis_r=(14, -14, 0), torso=(16, 6, 0), cabeza=(2, 0, 0), clav_l=(0, -4), clav_r=(0, 4), **brazo("l", -14, 30, 26), **brazo("r", 14, 40, 24), puno_l=.9, puno_r=1, **pies((.19, .265, 0, 0, 11), (.215, -.15, 0, -22, 32)))
_aterriza = []
def super_aterrizar(t):
    """Aterrizaje con el puño en el suelo. Se arma al usarlo porque necesita las medidas del esqueleto."""
    if not _aterriza: _aterriza.append(claves([(0, S_TOCA), (.09, S_HUNDE()), (.38, S_AGUANTA()), (.72, S_SUBE), (32 / 30, Q0)]))
    return _aterriza[0](t)
def derrapar(t):
    """Frenazo desde la carrera extrema: cuerpo atrás y de lado, pies clavados que patinan."""
    f = 2 * math.pi * t / .60; k = math.sin(f) + .5 * math.sin(2 * f + 1)
    return pose(pelvis=(0, .20, -.300 + .006 * k), pelvis_r=(-14, -40, 0), torso=(12, 10, .8 * k), cabeza=(6, 4, 0), clav_l=(6, 0), clav_r=(6, -8), **brazo("l", 34 + 2 * k, 50, 52, 0), **brazo("r", -34 - 2 * k, 34, 50, 0), puno_l=.5, puno_r=.9, **pies((.16, .46, 0, 6, -34), (.24, -.16, 0, 0, 58)))
def girar_clip(s): f = girar(s); return lambda t: f(t / .60)

MOVIMIENTO = {"reposo": (6.4, reposo)}
for _n, (_v, _d) in MARCHA.items(): MOVIMIENTO[_n] = (_d, (lambda f, d: lambda t: f(t / d))(marcha(_v), _d))
ZANCADA = {n: marcha(v).zancada for n, (v, _) in MARCHA.items()}
MOVIMIENTO |= {"girar_izq": (.60, girar_clip(1)), "girar_der": (.60, girar_clip(-1)), "frenar_izq": (T_FRENAR, frenar("l")), "frenar_der": (T_FRENAR, frenar("r")),
    "salto_preparar": (4 / 30, claves(PREPARA)), "salto_subir": (T_SUBE, claves([(0, ESTIRA), (.15, SUBE), (T_SUBE, CIMA)])), "salto_caer": (T_CAE, claves([(0, CIMA), (.20, CAE), (T_CAE, TOCA)])),
    "salto_aterrizar": (T_ATERRIZA, claves([(0, TOCA), (.10, HUNDE), (.17, HUNDE), (.42, SUBE2), (T_ATERRIZA, Q0)])),
    "super_preparar": (.3, claves([(0, Q0), (.17, S_AGACHA), (.3, S_TIEMBLA)])), "super_subir": (1.0, claves([(0, S_SALE), (.10, S_VUELA), (.62, pose(S_VUELA, pelvis_r=(13, -6, 0), torso=(-2, 8, 0), cabeza=(-14, 0, 0))), (1.0, S_CIMA)])),
    "super_caer": (1.0, claves([(0, S_CIMA), (.42, S_CAE), (.86, pose(S_CAE, pelvis_r=(24, 5, 0), clav_l=(14, -6))), (1.0, S_TOCA)])), "super_aterrizar": (32 / 30, super_aterrizar), "derrapar": (.60, derrapar)}

# ================================================================ golpe
# puñetazo: reposo -> anticipación -> golpe -> congelado -> seguimiento -> recuperación
P0 = reposo(0)
ANT1 = pose(pelvis=(-.055, .085, -.150), pelvis_r=(8, -38, 3), torso=(9, -26, 5), cabeza=(5, 2, 0), clav_r=(8, -16), clav_l=(4, 12), mano_r=(.40, .34, -.30), codo_r=(.75, .95, .45), giro_r=30, puno_r=1, recta_r=1, muneca_r=0,
    mano_l=(-.12, -.80, -.02), codo_l=(.8, -.1, -.55), giro_l=0, puno_l=.35, muneca_l=-12, recta_l=.8, pie_l=(.17, -.29, .05), pie_r_l=(12, 4), pie_r=(.235, .16, 0), pie_r_r=(0, 52))
ANT2 = pose(ANT1, pelvis=(-.075, .125, -.205), pelvis_r=(10, -46, 4), torso=(12, -36, 7), clav_r=(12, -22), mano_r=(.50, .46, -.24), pie_l=(.17, -.31, .10), pie_r_l=(16, 2))
PASO = pose(ANT2, pelvis=(-.01, -.06, -.200), pelvis_r=(12, -8, 0), torso=(12, -26, 3), pie_l=(.15, -.56, .03), pie_r_l=(10, 0), mano_r=(.42, .22, -.22), mano_l=(.05, -.70, -.20), pie_r=(.225, .22, 0), pie_r_r=(-20, 34))
GOLPE = pose(pelvis=(.035, -.215, -.215), pelvis_r=(12, 30, -3), torso=(13, 36, -4), cabeza=(6, 2, 0), clav_r=(3, 30), clav_l=(0, -16), mano_r=(.43, -.93, .07), codo_r=(.75, .2, -.55), giro_r=62, puno_r=1, recta_r=1, muneca_r=0,
    mano_l=(.36, .34, -.42), codo_l=(.45, 1, .1), giro_l=20, puno_l=1, muneca_l=0, recta_l=1, pie_l=(.15, -.60, 0), pie_r_l=(0, 2), pie_r=(.215, .30, 0), pie_r_r=(-52, 22))
GOLPE2 = pose(GOLPE, pelvis=(.045, -.245, -.225), torso=(15, 43, -5), clav_r=(3, 36), mano_r=(.50, -.90, .05))
SEGUIR = pose(GOLPE, pelvis=(.055, -.245, -.215), pelvis_r=(13, 38, -4), torso=(19, 50, -7), cabeza=(9, 10, 0), clav_r=(0, 32), mano_r=(-.02, -.78, -.42), codo_r=(.95, .1, .1), giro_r=44, puno_r=1, mano_l=(.42, .22, -.52))
VUELVE = pose(pelvis=(.01, -.10, -.110), pelvis_r=(7, 6, 0), torso=(9, 18, 0), cabeza=(4, 3, 0), mano_r=(.22, -.42, -.62), giro_r=30, mano_l=(.38, -.02, -.70), puno_l=.9, puno_r=1, pie_l=(.17, -.44, .0), pie_r_l=(0, 6), pie_r=(.22, .17, .05), pie_r_r=(-26, 32))
golpe = claves([(0, P0), (.13, ANT1), (.30, ANT2), (.36, ANT2), (.415, PASO), (.465, GOLPE), (.56, GOLPE2), (.72, SEGUIR), (.84, SEGUIR), (1.02, VUELVE), (1.25, P0)])
CLIPS = MOVIMIENTO | {"golpe": (1.25, golpe)}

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
