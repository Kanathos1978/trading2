"""Dibujo vectorial de personajes estilo serie de TV de los 90 (cairo).

Coordenadas locales: pies en (0, 0), cabeza hacia y negativa, altura total = 1.
El personaje mira hacia +x; `mirando=-1` lo refleja.
Estética: contorno negro grueso, color plano + una sombra dura, ojos brillantes.
"""
from __future__ import annotations

import math

import cairo

from .personajes import Personaje

POSES = ["de_pie", "brazos_cruzados", "senalar", "en_guardia", "conjurar",
         "arrodillado", "manos_juntas", "senas", "sentado"]
EXPRESIONES = ["neutral", "enfadado", "triste", "sorprendido", "sonrisa_malvada",
               "asustado", "cansado", "desprecio", "susurro"]

OL = 0.0085                      # grosor de contorno (unidades locales)
NEGRO = (0.04, 0.03, 0.06)
BRAZO_SUP, ANTEBRAZO = 0.17, 0.155
MUSLO, ESPINILLA = 0.24, 0.22

EXPR = {
    "neutral":         dict(ojo=1.0, ceja=0, alto=0.0, curva=0.0, asim=0),
    "enfadado":        dict(ojo=0.75, ceja=24, alto=-0.003, curva=-0.006, asim=0),
    "triste":          dict(ojo=0.7, ceja=-20, alto=0.002, curva=-0.007, asim=0),
    "sorprendido":     dict(ojo=1.3, ceja=-6, alto=0.01, curva=0.0, asim=0),
    "sonrisa_malvada": dict(ojo=0.7, ceja=16, alto=0.0, curva=0.009, asim=1),
    "asustado":        dict(ojo=1.35, ceja=-22, alto=0.008, curva=-0.004, asim=0),
    "cansado":         dict(ojo=0.42, ceja=-8, alto=-0.002, curva=-0.003, asim=0),
    "desprecio":       dict(ojo=0.6, ceja=12, alto=0.0, curva=-0.003, asim=1),
    "susurro":         dict(ojo=0.8, ceja=6, alto=0.0, curva=0.0, asim=0),
}

CUERPO = {
    "delgado":   dict(hombro=0.085, cintura=0.055, cadera=0.065, brazo=0.026, pierna=0.032),
    "normal":    dict(hombro=0.10, cintura=0.064, cadera=0.068, brazo=0.030, pierna=0.036),
    "musculoso": dict(hombro=0.125, cintura=0.072, cadera=0.072, brazo=0.039, pierna=0.042),
    "imponente": dict(hombro=0.132, cintura=0.082, cadera=0.088, brazo=0.041, pierna=0.046),
}

# Ángulos en grados: 0 = hacia abajo, positivo = hacia delante. (hombro, codo)
# a = brazo trasero, b = brazo delantero; pa/pb = piernas (muslo, rodilla); dy = bajada de cadera
POSE = {
    "de_pie":          dict(a=(10, 8), b=(-8, 12), pa=(-4, 0), pb=(5, 0), dy=0.0),
    "brazos_cruzados": dict(a=(22, 108), b=(16, 114), pa=(-5, 0), pb=(6, 0), dy=0.0),
    "senalar":         dict(a=(8, 10), b=(84, 4), pa=(-5, 0), pb=(8, 0), dy=0.0),
    "en_guardia":      dict(a=(38, 72), b=(58, 55), pa=(-16, 8), pb=(18, -6), dy=0.015),
    "conjurar":        dict(a=(25, 45), b=(150, 12), pa=(-6, 0), pb=(8, 0), dy=0.0),
    "arrodillado":     dict(a=(12, 30), b=(30, 70), pa=(4, -92), pb=(86, -86), dy=0.24),
    "manos_juntas":    dict(a=(16, 126), b=(22, 122), pa=(-3, 0), pb=(4, 0), dy=0.0),
    "senas":           dict(a=(30, 95), b=(45, 80), pa=(-4, 0), pb=(5, 0), dy=0.0),
    "sentado":         dict(a=(22, 62), b=(26, 66), pa=(82, -84), pb=(88, -86), dy=0.24),
}

ARMAS_EN_MANO_SIEMPRE = {"latigo_serpientes", "ballesta_mano", "varita"}


# --------------------------------------------------------------------------- utilidades
def rgb(h: str) -> tuple[float, float, float]:
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def mezclar(a: str, b: str, f: float) -> tuple[float, float, float]:
    ca, cb = rgb(a), rgb(b)
    return tuple(x * (1 - f) + y * f for x, y in zip(ca, cb))


def _color(ctx, c):
    ctx.set_source_rgb(*(rgb(c) if isinstance(c, str) else c))


def forma(ctx, trazar, color, sombra=None, corte=-0.02, contorno=True, ol=OL):
    """Rellena una forma con color plano, sombra dura a la izquierda de `corte` y contorno."""
    trazar()
    _color(ctx, color)
    if sombra is not None:
        ctx.fill_preserve()
        ctx.save()
        ctx.clip()
        _color(ctx, sombra)
        ctx.rectangle(-10, -10, 10 + corte, 20)
        ctx.fill()
        ctx.restore()
    else:
        ctx.fill()
    if contorno:
        trazar()
        ctx.set_line_width(ol)
        ctx.set_line_join(cairo.LINE_JOIN_ROUND)
        _color(ctx, NEGRO)
        ctx.stroke()


def miembro(ctx, puntos, ancho, color):
    """Miembro como trazo grueso con contorno (truco clásico de cut-out)."""
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    for w, c in ((ancho + 2 * OL, NEGRO), (ancho, color)):
        ctx.move_to(*puntos[0])
        for p in puntos[1:]:
            ctx.line_to(*p)
        ctx.set_line_width(w)
        _color(ctx, c)
        ctx.stroke()


def _dir(grados: float) -> tuple[float, float]:
    r = math.radians(grados)
    return math.sin(r), math.cos(r)


def _cadena(origen, angulos, largos):
    pts, ang = [origen], 0.0
    x, y = origen
    for a, l in zip(angulos, largos):
        ang += a
        dx, dy = _dir(ang)
        x, y = x + dx * l, y + dy * l
        pts.append((x, y))
    return pts, ang


# --------------------------------------------------------------------------- personaje
def dibujar_personaje(ctx, p: Personaje, x, y_pies, escala, pose="de_pie", expresion="neutral",
                      boca=0, parpadeo=False, mirando=1, t=0.0):
    ctx.save()
    ctx.translate(x, y_pies)
    s = escala * p.altura
    ctx.scale(s * (1 if mirando >= 0 else -1), s)
    pal = p.paleta
    if p.cuerpo == "bebe":
        _bebe(ctx, p, expresion, boca, parpadeo, t)
        ctx.restore()
        return
    dims = dict(CUERPO.get(p.cuerpo, CUERPO["normal"]))
    if p.sexo == "f":
        dims["hombro"] -= 0.012
        dims["cintura"] -= 0.008
        dims["cadera"] += 0.012
    pz = dict(POSE.get(pose, POSE["de_pie"]))
    if pose == "senas":
        pz["a"] = (30 + 25 * math.sin(t * 5.1), 95 + 25 * math.sin(t * 7.3))
        pz["b"] = (45 + 25 * math.sin(t * 6.2 + 1), 80 + 30 * math.sin(t * 4.4))
    dy = pz["dy"]
    resp = 0.004 * math.sin(t * 2 * math.pi / 3.6)
    y_sh, y_w, y_h = -0.80 + dy + resp, -0.60 + dy, -0.48 + dy
    hombro_a, hombro_b = (-dims["hombro"] * 0.7, y_sh + 0.012), (dims["hombro"] * 0.55, y_sh + 0.012)
    con_tunica = p.ropa.startswith("tunica")
    armas = list(p.armas)
    en_mano = pose in ("en_guardia",) or (pose == "senalar" and "ballesta_mano" in armas)

    # 1. capa y pelo trasero
    if p.ropa == "capa_noble" or "capa" in p.rasgos:
        _capa(ctx, pal, dims, y_sh, rayas=p.ropa == "capa_noble")
    _pelo_trasero(ctx, p, dy + resp)
    if "cimitarras" in armas and not en_mano:
        _vaina(ctx, pal, -dims["cadera"] - 0.01, y_h - 0.02, 215)

    # 2. brazo trasero
    pts_a, ang_a = _cadena(hombro_a, pz["a"], (BRAZO_SUP, ANTEBRAZO))
    _brazo(ctx, p, pts_a, dims["brazo"] * 0.92, sombra=True)
    _armas_mano(ctx, p, armas, pts_a[-1], ang_a, en_mano, t, trasera=True)

    # 3. piernas / túnica
    cad_a, cad_b = (-0.03, y_h), (0.03, y_h)
    if not con_tunica:
        for cad, (m, r) in ((cad_a, pz["pa"]), (cad_b, pz["pb"])):
            pts, ang = _cadena(cad, (m, r), (MUSLO, ESPINILLA))
            miembro(ctx, pts[:2] + [_mix(pts[1], pts[2], 0.55)], dims["pierna"], rgb(pal["ropa2"]))
            bota = [_mix(pts[1], pts[2], 0.5), pts[2]]
            miembro(ctx, bota, dims["pierna"] * 1.1, rgb(pal["capa"]))
            dx = 0.035 if abs(ang) < 60 else 0.0
            miembro(ctx, [pts[2], (pts[2][0] + dx, pts[2][1])], dims["pierna"] * 0.9, rgb(pal["capa"]))
    # 4. torso
    _torso(ctx, p, dims, y_sh, y_w, y_h, con_tunica, dy)
    if "latigo" in armas:
        _latigo_enrollado(ctx, pal, dims["cintura"] * 0.6, y_w + 0.03)

    # 5. cabeza
    ctx.save()
    hablar = 0.004 * abs(math.sin(t * 9)) if boca else 0.0
    ctx.translate(0, dy + resp - hablar)
    _cabeza(ctx, p, expresion, boca, parpadeo)
    ctx.restore()

    # 6. brazo delantero
    pts_b, ang_b = _cadena(hombro_b, pz["b"], (BRAZO_SUP, ANTEBRAZO))
    _brazo(ctx, p, pts_b, dims["brazo"], sombra=False)
    _armas_mano(ctx, p, armas, pts_b[-1], ang_b, en_mano, t, trasera=False)
    if "cimitarras" in armas and not en_mano:
        _vaina(ctx, pal, dims["cadera"] * 0.6, y_h - 0.015, 150)
    ctx.restore()


def _mix(a, b, f):
    return a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f


def _brazo(ctx, p, pts, ancho, sombra):
    pal = p.paleta
    manga = pal["ropa"] if p.ropa.startswith("tunica") or p.ropa == "harapos" else pal["ropa2"]
    col = rgb(manga) if not sombra else mezclar(manga, "#000000", 0.25)
    miembro(ctx, pts[:2], ancho, col)
    miembro(ctx, [pts[1], _mix(pts[1], pts[2], 0.6)], ancho * 0.9, col)
    piel = rgb(pal["piel"]) if not sombra else rgb(pal["sombra_piel"])
    miembro(ctx, [_mix(pts[1], pts[2], 0.6), pts[2]], ancho * 0.8, piel)
    hx, hy = pts[2]
    forma(ctx, lambda: ctx.arc(hx, hy, ancho * 0.62, 0, 2 * math.pi), piel)


def _torso(ctx, p, d, y_sh, y_w, y_h, con_tunica, dy):
    pal = p.paleta
    hs, cw, hp = d["hombro"], d["cintura"], d["cadera"]
    # cuello
    forma(ctx, lambda: ctx.rectangle(-0.012, y_sh - 0.035, 0.026, 0.05), pal["piel"], pal["sombra_piel"], 0.0)
    if con_tunica:
        bajo_x = hp + 0.075 + (0.05 if dy > 0.1 else 0)

        def tunica():
            ctx.move_to(-hs, y_sh + 0.01)
            ctx.curve_to(-hs * 0.6, y_sh - 0.02, hs * 0.6, y_sh - 0.02, hs, y_sh + 0.01)
            ctx.line_to(cw + 0.01, y_w)
            ctx.line_to(bajo_x, -0.005)
            ctx.curve_to(bajo_x * 0.4, 0.012, -bajo_x * 0.4, 0.012, -bajo_x + 0.02, -0.005)
            ctx.line_to(-cw - 0.01, y_w)
            ctx.close_path()
        forma(ctx, tunica, pal["ropa"], pal["ropa2"], -0.015)
        # ribete y faja
        ctx.set_line_width(0.006)
        _color(ctx, pal["detalle"])
        ctx.move_to(0.005, y_sh + 0.02)
        ctx.line_to(0.02, -0.01)
        ctx.stroke()
        forma(ctx, lambda: ctx.rectangle(-cw - 0.012, y_w - 0.012, 2 * cw + 0.026, 0.022), pal["detalle"])
        if p.ropa == "tunica_embarazada":
            def tripa():
                ctx.move_to(cw * 0.3, y_w - 0.02)
                ctx.curve_to(cw + 0.075, y_w - 0.01, cw + 0.08, y_w + 0.11, cw * 0.4, y_w + 0.13)
            ctx.set_line_width(OL)
            _color(ctx, NEGRO)
            tripa()
            ctx.stroke()
        return

    def torso():
        ctx.move_to(-hs, y_sh + 0.005)
        ctx.curve_to(-hs * 0.5, y_sh - 0.025, hs * 0.5, y_sh - 0.025, hs, y_sh + 0.005)
        ctx.line_to(cw, y_w)
        ctx.line_to(hp, y_h)
        ctx.line_to(-hp, y_h)
        ctx.line_to(-cw, y_w)
        ctx.close_path()
    forma(ctx, torso, pal["ropa"], mezclar(pal["ropa"], "#000000", 0.55), -0.03)
    if p.ropa in ("armadura", "capa_noble"):
        # escamas / malla
        ctx.set_line_width(0.003)
        _color(ctx, pal["metal"])
        for fila in range(5):
            yy = y_sh + 0.035 + fila * 0.035
            ancho = hs - (hs - cw) * (fila / 5)
            n = 5
            for i in range(n):
                xx = -ancho + (2 * ancho) * (i + 0.5) / n
                ctx.arc(xx, yy, 0.012, 0.2, math.pi - 0.2)
                ctx.new_sub_path()
            ctx.stroke()
        # hombreras
        for sx in (-1, 1):
            forma(ctx, lambda sx=sx: _elipse(ctx, sx * hs * 0.85, y_sh + 0.012, 0.036, 0.024),
                  pal["metal"], mezclar(pal["metal"], "#000000", 0.45), sx * hs * 0.85 - 0.01)
    if p.ropa == "harapos":
        def faldon():
            ctx.move_to(-cw, y_w)
            ctx.line_to(cw, y_w)
            ctx.line_to(hp + 0.02, y_h + 0.12)
            for i in range(7):
                xx = hp + 0.02 - (2 * hp + 0.04) * (i + 0.5) / 7
                ctx.line_to(xx, y_h + (0.09 if i % 2 == 0 else 0.13))
            ctx.line_to(-hp - 0.02, y_h + 0.12)
            ctx.close_path()
        forma(ctx, faldon, pal["ropa"], pal["ropa2"], -0.02)
    # cinturón
    forma(ctx, lambda: ctx.rectangle(-cw - 0.006, y_w + 0.02, 2 * cw + 0.012, 0.02), pal["capa"])
    forma(ctx, lambda: ctx.rectangle(-0.012, y_w + 0.018, 0.024, 0.024), pal["detalle"])


def _elipse(ctx, cx, cy, rx, ry):
    ctx.save()
    ctx.translate(cx, cy)
    ctx.scale(rx, ry)
    ctx.arc(0, 0, 1, 0, 2 * math.pi)
    ctx.restore()


def _capa(ctx, pal, d, y_sh, rayas=True):
    hs = d["hombro"]

    def capa():
        ctx.move_to(-hs - 0.01, y_sh)
        ctx.line_to(hs * 0.4, y_sh - 0.01)
        ctx.line_to(hs * 0.6, -0.12)
        ctx.curve_to(0.0, -0.09, -0.12, -0.1, -0.2, -0.13)
        ctx.close_path()
    forma(ctx, capa, pal["capa"], mezclar(pal["capa"], "#000000", 0.5), -0.08)
    if not rayas:
        return
    ctx.save()
    capa()
    ctx.clip()
    for i, col in enumerate((pal["detalle"], "#b0283c")):
        ctx.set_line_width(0.012)
        _color(ctx, col)
        ctx.move_to(-0.15 + i * 0.03, -0.12)
        ctx.line_to(-hs + 0.01 + i * 0.03, y_sh)
        ctx.stroke()
    ctx.restore()


# --------------------------------------------------------------------------- cabeza
Y_OJO = -0.912


def _cara(ctx):
    ctx.move_to(0.008, -0.826)
    ctx.curve_to(0.03, -0.836, 0.05, -0.852, 0.056, -0.88)
    ctx.curve_to(0.062, -0.91, 0.06, -0.94, 0.054, -0.955)
    ctx.curve_to(0.045, -0.99, -0.045, -0.995, -0.054, -0.955)
    ctx.curve_to(-0.06, -0.93, -0.058, -0.9, -0.05, -0.875)
    ctx.curve_to(-0.04, -0.85, -0.015, -0.832, 0.008, -0.826)
    ctx.close_path()


def _cabeza(ctx, p, expresion, boca, parpadeo):
    pal = p.paleta
    capucha = p.pelo == "capucha"
    if capucha:
        forma(ctx, lambda: _elipse(ctx, -0.005, -0.915, 0.085, 0.1), pal["capa"],
              mezclar(pal["capa"], "#000000", 0.5), -0.03)
    # orejas
    if not capucha:
        for sx in (-1, 1):
            def oreja(sx=sx):
                ctx.move_to(sx * 0.05, -0.93)
                ctx.line_to(sx * 0.112, -0.975)
                ctx.line_to(sx * 0.052, -0.885)
                ctx.close_path()
            forma(ctx, oreja, pal["piel"] if sx > 0 else pal["sombra_piel"])
    sin_rostro = "sin_rostro" in p.rasgos
    piel, sombra = (("#d8e6c9", "#98b58c") if sin_rostro else (pal["piel"], pal["sombra_piel"]))
    forma(ctx, lambda: _cara(ctx), piel, sombra, -0.028)
    if sin_rostro:
        ctx.set_line_width(0.0025)
        _color(ctx, "#7f9e76")
        for i in range(4):
            ctx.move_to(-0.03 + i * 0.018, -0.95)
            ctx.curve_to(-0.035 + i * 0.02, -0.91, -0.02 + i * 0.017, -0.88, -0.028 + i * 0.019, -0.85)
            ctx.stroke()
    else:
        _rasgos(ctx, pal, EXPR.get(expresion, EXPR["neutral"]), expresion, boca, parpadeo, p.sexo == "f")
    if capucha:
        def borde():
            ctx.arc(-0.002, -0.9, 0.078, math.pi * 0.95, math.pi * 2.05)
        ctx.set_line_width(0.03)
        _color(ctx, NEGRO)
        borde()
        ctx.stroke()
        ctx.set_line_width(0.03 - 2 * OL)
        _color(ctx, pal["capa"])
        borde()
        ctx.stroke()
    else:
        _pelo_frontal(ctx, p)


def _ceja(ctx, p1, p2, color):
    """Ceja afilada: más gruesa en el interior."""
    nx, ny = p2[1] - p1[1], p1[0] - p2[0]
    n = math.hypot(nx, ny) or 1
    nx, ny = nx / n, ny / n

    def tr():
        ctx.move_to(p1[0] + nx * 0.004, p1[1] + ny * 0.004)
        ctx.line_to(p2[0], p2[1])
        ctx.line_to(p1[0] - nx * 0.004, p1[1] - ny * 0.004)
        ctx.close_path()
    forma(ctx, tr, color, ol=0.003)


def _rasgos(ctx, pal, e, expresion, boca, parpadeo, femenino=False):
    ojos = pal["ojos"]
    for i, ox in enumerate((-0.022, 0.028)):
        ew = 0.0135 if i else 0.012
        eh = 0.0075 * e["ojo"]
        # brillo (glow)
        g = cairo.RadialGradient(ox, Y_OJO, 0.0, ox, Y_OJO, 0.022)
        r, gg, b = rgb(ojos)
        g.add_color_stop_rgba(0, r, gg, b, 0.35)
        g.add_color_stop_rgba(1, r, gg, b, 0.0)
        ctx.set_source(g)
        ctx.arc(ox, Y_OJO, 0.022, 0, 2 * math.pi)
        ctx.fill()
        if parpadeo or e["ojo"] < 0.05:
            ctx.set_line_width(0.004)
            _color(ctx, NEGRO)
            ctx.move_to(ox - ew, Y_OJO)
            ctx.curve_to(ox - ew / 2, Y_OJO + 0.004, ox + ew / 2, Y_OJO + 0.004, ox + ew, Y_OJO)
            ctx.stroke()
        else:
            def ojo(ox=ox, ew=ew, eh=eh):
                ctx.move_to(ox - ew, Y_OJO)
                ctx.curve_to(ox - ew / 2, Y_OJO - eh * 1.4, ox + ew / 2, Y_OJO - eh * 1.4, ox + ew, Y_OJO - 0.002)
                ctx.curve_to(ox + ew / 2, Y_OJO + eh, ox - ew / 2, Y_OJO + eh, ox - ew, Y_OJO)
                ctx.close_path()
            forma(ctx, ojo, ojos, ol=0.0035)
            _color(ctx, mezclar(ojos, "#ffffff", 0.65))
            ctx.arc(ox + 0.003, Y_OJO - 0.002, 0.0032, 0, 2 * math.pi)
            ctx.fill()
            # párpado superior marcado
            ctx.set_line_width(0.005)
            _color(ctx, NEGRO)
            ctx.move_to(ox - ew - 0.002, Y_OJO + 0.001)
            ctx.curve_to(ox - ew / 2, Y_OJO - eh * 1.45, ox + ew / 2, Y_OJO - eh * 1.45, ox + ew + 0.002, Y_OJO - 0.003)
            ctx.stroke()
        # ceja
        interior = ox + (0.01 if i == 0 else -0.01)
        exterior = ox + (-0.014 if i == 0 else 0.016)
        base = Y_OJO - 0.018 - e["alto"] - (0.006 if (e["asim"] and i == 1) else 0)
        ang = math.sin(math.radians(e["ceja"]))
        p1, p2 = (interior, base + ang * 0.012), (exterior, base - ang * 0.006)
        _ceja(ctx, p1, p2, pal["pelo"])
        if femenino and not (parpadeo or e["ojo"] < 0.05):
            # pestañas en el rabillo exterior
            ctx.set_line_width(0.0035)
            _color(ctx, NEGRO)
            sx = -1 if i == 0 else 1
            for k in range(2):
                ctx.move_to(ox + sx * ew * 0.9, Y_OJO - 0.004 - k * 0.003)
                ctx.line_to(ox + sx * (ew + 0.008), Y_OJO - 0.01 - k * 0.006)
            ctx.stroke()
    # pómulo marcado (rasgo anguloso drow)
    ctx.set_line_width(0.0025)
    _color(ctx, NEGRO)
    ctx.move_to(0.04, -0.892)
    ctx.line_to(0.047, -0.872)
    ctx.stroke()
    # nariz
    ctx.set_line_width(0.0035)
    _color(ctx, NEGRO)
    ctx.move_to(0.008, -0.905)
    ctx.line_to(0.017, -0.878)
    ctx.line_to(0.006, -0.874)
    ctx.stroke()
    # boca
    mx, my, mw = 0.008, -0.853, 0.014
    curva = e["curva"]
    if expresion == "susurro" and boca:
        forma(ctx, lambda: _elipse(ctx, mx, my, 0.006, 0.005 + 0.002 * boca), "#2a0910", ol=0.003)
    elif boca <= 0:
        ctx.set_line_width(0.0055 if femenino else 0.004)
        _color(ctx, pal.get("labios", "#4a1f52") if femenino else NEGRO)
        ctx.move_to(mx - mw, my - curva * 0.6)
        ctx.curve_to(mx - mw / 3, my + curva, mx + mw / 3, my + curva, mx + mw, my - curva * (1.6 if e["asim"] else 0.6))
        ctx.stroke()
    else:
        alto = 0.0045 * boca

        def bocaf():
            ctx.move_to(mx - mw, my - curva * 0.6)
            ctx.curve_to(mx - mw / 3, my + curva * 0.5, mx + mw / 3, my + curva * 0.5, mx + mw, my - curva * 0.6)
            ctx.curve_to(mx + mw / 2, my + alto * 1.6, mx - mw / 2, my + alto * 1.6, mx - mw, my - curva * 0.6)
            ctx.close_path()
        forma(ctx, bocaf, "#2a0910", ol=0.0035)
        if boca >= 2:
            _color(ctx, "#a8303f")
            _elipse(ctx, mx, my + alto * 0.9, mw * 0.45, alto * 0.35)
            ctx.fill()


def _pelo_trasero(ctx, p, dy):
    pal = p.paleta
    ctx.save()
    ctx.translate(0, dy)
    if p.pelo == "largo":
        def pelo():
            ctx.move_to(-0.06, -0.97)
            ctx.curve_to(-0.02, -1.02, 0.05, -1.01, 0.065, -0.95)
            ctx.curve_to(0.075, -0.85, 0.07, -0.76, 0.05, -0.68)
            ctx.line_to(-0.02, -0.66)
            ctx.line_to(-0.06, -0.69)
            ctx.line_to(-0.1, -0.67)
            ctx.curve_to(-0.095, -0.8, -0.085, -0.9, -0.06, -0.97)
            ctx.close_path()
        forma(ctx, pelo, pal["pelo"], pal["sombra_pelo"], 0.0)
    elif p.pelo == "trenzado":
        for i in range(7):
            yy = -0.9 + i * 0.045
            forma(ctx, lambda yy=yy: _elipse(ctx, -0.055 - i * 0.004, yy, 0.022, 0.026),
                  pal["pelo"], pal["sombra_pelo"], -0.06 - i * 0.004)
            if i % 2:
                forma(ctx, lambda yy=yy: ctx.arc(-0.05 - i * 0.004, yy, 0.007, 0, 2 * math.pi), pal["metal"], ol=0.003)
    ctx.restore()


def _pelo_frontal(ctx, p):
    pal = p.paleta
    estilo = p.pelo

    def casquete():
        ctx.move_to(-0.062, -0.9)
        ctx.curve_to(-0.07, -0.99, 0.0, -1.025, 0.05, -0.995)
        if estilo == "corto":
            ctx.line_to(0.03, -1.045)   # cresta noble
            ctx.line_to(0.064, -0.985)
        elif estilo == "despeinado":
            for i, (xx, yy) in enumerate(((0.035, -1.04), (0.05, -1.0), (0.075, -1.02), (0.066, -0.98))):
                ctx.line_to(xx, yy)
        ctx.curve_to(0.07, -0.97, 0.066, -0.94, 0.06, -0.925)
        # flequillo
        pasos = 6
        for i in range(pasos + 1):
            xx = 0.06 - (0.122 * i / pasos)
            yy = -0.955 + (0.012 if i % 2 == 0 else -0.004)
            if estilo == "despeinado":
                yy += 0.012 if i % 2 == 0 else 0
            ctx.line_to(xx, yy)
        ctx.line_to(-0.062, -0.9)
        ctx.close_path()
    forma(ctx, casquete, pal["pelo"], pal["sombra_pelo"], -0.02)
    if estilo in ("largo", "trenzado"):
        def mechon():
            ctx.move_to(-0.064, -0.93)
            ctx.curve_to(-0.075, -0.88, -0.07, -0.83, -0.06, -0.8)
            ctx.line_to(-0.05, -0.84)
            ctx.curve_to(-0.055, -0.88, -0.055, -0.91, -0.05, -0.93)
            ctx.close_path()
        forma(ctx, mechon, pal["sombra_pelo"])
    if estilo == "trenzado":
        for xx in (-0.03, 0.0, 0.03):
            forma(ctx, lambda xx=xx: ctx.arc(xx, -0.99 + abs(xx) * 0.6, 0.006, 0, 2 * math.pi), pal["metal"], ol=0.003)


# --------------------------------------------------------------------------- armas
def _armas_mano(ctx, p, armas, mano, ang, en_mano, t, trasera):
    pal = p.paleta
    for arma in armas:
        if arma == "cimitarras" and en_mano:
            _hoja(ctx, pal, mano, ang + (25 if trasera else -10), 0.21, curva=True)
        elif arma == "espada_corta" and en_mano and not trasera:
            _hoja(ctx, pal, mano, ang, 0.15, curva=False)
        elif arma == "ballesta_mano" and not trasera:
            _ballesta(ctx, pal, mano, ang)
        elif arma == "varita" and not trasera:
            _varita(ctx, pal, mano, ang)
        elif arma == "latigo_serpientes" and not trasera:
            _latigo_serpientes(ctx, pal, mano, t)


def _rotar_en(ctx, mano, ang_grados):
    ctx.save()
    ctx.translate(*mano)
    # dirección de la mano: (sin a, cos a) -> ángulo cairo = atan2(cos, sin)
    dx, dy = _dir(ang_grados)
    ctx.rotate(math.atan2(dy, dx))


def _hoja(ctx, pal, mano, ang, largo, curva):
    _rotar_en(ctx, mano, ang)

    def hoja():
        ctx.move_to(0.0, -0.007)
        if curva:
            ctx.curve_to(largo * 0.5, -0.012, largo * 0.85, -0.02, largo, -0.045)
            ctx.curve_to(largo * 0.8, -0.005, largo * 0.4, 0.008, 0.0, 0.007)
        else:
            ctx.line_to(largo, -0.006)
            ctx.line_to(largo + 0.02, 0.0)
            ctx.line_to(largo, 0.006)
            ctx.line_to(0.0, 0.007)
        ctx.close_path()
    forma(ctx, hoja, pal["metal"], None, ol=0.005)
    ctx.set_line_width(0.003)
    _color(ctx, "#e6ecff")
    ctx.move_to(0.02, -0.006)
    ctx.line_to(largo * 0.85, -0.016 if curva else -0.004)
    ctx.stroke()
    forma(ctx, lambda: ctx.rectangle(-0.004, -0.02, 0.008, 0.04), pal["detalle"], ol=0.004)
    forma(ctx, lambda: ctx.rectangle(-0.04, -0.006, 0.036, 0.012), pal["capa"], ol=0.004)
    ctx.restore()


def _vaina(ctx, pal, x, y, ang):
    _rotar_en(ctx, (x, y), ang)
    forma(ctx, lambda: ctx.rectangle(-0.02, -0.008, 0.15, 0.016), pal["capa"], ol=0.005)
    forma(ctx, lambda: ctx.rectangle(-0.06, -0.006, 0.03, 0.012), pal["detalle"], ol=0.004)
    ctx.restore()


def _ballesta(ctx, pal, mano, ang):
    _rotar_en(ctx, mano, ang)
    forma(ctx, lambda: ctx.rectangle(-0.01, -0.008, 0.07, 0.016), pal["capa"], ol=0.004)
    ctx.set_line_width(0.008)
    _color(ctx, NEGRO)
    ctx.move_to(0.055, -0.04)
    ctx.curve_to(0.07, -0.02, 0.07, 0.02, 0.055, 0.04)
    ctx.stroke()
    ctx.set_line_width(0.0015)
    _color(ctx, (0.8, 0.8, 0.85))
    ctx.move_to(0.055, -0.04)
    ctx.line_to(0.02, 0.0)
    ctx.line_to(0.055, 0.04)
    ctx.stroke()
    ctx.restore()


def _varita(ctx, pal, mano, ang):
    _rotar_en(ctx, mano, ang)
    miembro(ctx, [(0, 0), (0.09, 0)], 0.006, rgb("#3a2a1a"))
    g = cairo.RadialGradient(0.095, 0, 0, 0.095, 0, 0.04)
    r, gg, b = rgb(pal["detalle"])
    g.add_color_stop_rgba(0, 1, 1, 1, 0.9)
    g.add_color_stop_rgba(0.3, r, gg, b, 0.7)
    g.add_color_stop_rgba(1, r, gg, b, 0.0)
    ctx.set_source(g)
    ctx.arc(0.095, 0, 0.04, 0, 2 * math.pi)
    ctx.fill()
    ctx.restore()


def _latigo_serpientes(ctx, pal, mano, t):
    hx, hy = mano
    forma(ctx, lambda: ctx.rectangle(hx - 0.007, hy - 0.03, 0.014, 0.05), pal["metal"], ol=0.004)
    verde = rgb("#4c8a3c")
    for i in range(5):
        pts = []
        for k in range(9):
            f = k / 8
            x = hx + (i - 2) * 0.012 * f * 3 + 0.02 * math.sin(t * 6 + i * 1.3 + f * 5) * f
            y = hy + 0.02 + f * 0.17
            pts.append((x, y))
        miembro(ctx, pts, 0.008, verde)
        forma(ctx, lambda x=pts[-1][0], y=pts[-1][1]: _elipse(ctx, x, y + 0.006, 0.009, 0.012), "#4c8a3c", ol=0.003)


def _latigo_enrollado(ctx, pal, x, y):
    ctx.set_line_width(0.012)
    _color(ctx, NEGRO)
    for r in (0.03, 0.022):
        ctx.arc(x, y + 0.04, r, 0, 2 * math.pi)
        ctx.stroke()
    ctx.set_line_width(0.006)
    _color(ctx, "#5a3a22")
    for r in (0.03, 0.022):
        ctx.arc(x, y + 0.04, r, 0, 2 * math.pi)
        ctx.stroke()


# --------------------------------------------------------------------------- bebé
def _bebe(ctx, p, expresion, boca, parpadeo, t):
    pal = p.paleta
    forma(ctx, lambda: _elipse(ctx, 0, -0.33, 0.2, 0.33), pal["ropa"], pal["ropa2"], -0.05)
    ctx.set_line_width(0.012)
    _color(ctx, pal["detalle"])
    for k in range(3):
        ctx.arc(0, -0.33, 0.08 + k * 0.05, 0.4, 2.7)
        ctx.stroke()
    ctx.save()
    ctx.translate(0, -0.72 + 0.01 * math.sin(t * 2))
    ctx.scale(3.0, 3.0)
    ctx.translate(0, 0.91)
    _cabeza(ctx, p, expresion, boca, parpadeo)
    ctx.restore()


# --------------------------------------------------------------------------- hoja de modelo
def hoja_modelo(p: Personaje) -> cairo.ImageSurface:
    ancho, alto = 2400, 1400
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, ancho, alto)
    ctx = cairo.Context(s)
    ctx.set_source_rgb(*rgb("#4b4560"))
    ctx.paint()
    ctx.set_source_rgb(1, 1, 1)
    ctx.select_font_face("DejaVu Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(48)
    ctx.move_to(30, 60)
    ctx.show_text(f"HOJA DE MODELO — {p.nombre}")
    ctx.set_font_size(20)
    celda = ancho / len(POSES)
    for i, pose in enumerate(POSES):
        cx = celda * (i + 0.5)
        dibujar_personaje(ctx, p, cx, 760, 600, pose, "neutral", 0, False, 1, 0.3)
        ctx.set_source_rgb(1, 1, 1)
        ctx.move_to(cx - 60, 800)
        ctx.show_text(pose)
    celda = ancho / len(EXPRESIONES)
    bebe = p.cuerpo == "bebe"
    s_obj = 300 / (0.17 * (3.0 if bebe else 1.0))   # cabeza de ~300 px
    centro = 0.72 if bebe else 0.91
    for i, ex in enumerate(EXPRESIONES):
        cx = celda * (i + 0.5)
        ctx.save()
        ctx.rectangle(celda * i + 6, 830, celda - 12, 520)
        ctx.clip()
        ctx.set_source_rgb(*rgb("#5c5574"))
        ctx.paint()
        dibujar_personaje(ctx, p, cx, 1090 + centro * s_obj, s_obj / p.altura, "de_pie", ex,
                          2 if i % 2 else 0, False, 1, 0.3)
        ctx.restore()
        ctx.set_source_rgb(1, 1, 1)
        ctx.move_to(cx - 60, 1385)
        ctx.show_text(ex)
    return s
