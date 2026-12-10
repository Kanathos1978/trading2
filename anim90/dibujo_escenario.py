"""Escenarios procedurales estilo fondo pintado de los 90 (sin contorno, colores planos).

Se dibujan en coordenadas de mundo 1920×1080 (suelo de los personajes en y≈980) y
desbordan el cuadro para permitir zoom y paneo de cámara.
"""
from __future__ import annotations

import math
import random
from functools import lru_cache

import cairo

from .escenarios import Escenario

TIPOS = ["caverna", "ciudad", "interior", "callejon", "balcon"]
SUELO_Y = 980
X0, X1, Y0, Y1 = -300, 2220, -200, 1280

PALETAS = {
    "caverna":  dict(arriba="#06040e", abajo="#2c1b4e", lejos="#181030", media="#2a1d48", cerca="#0b0814",
                     suelo="#150f24", brillo1="#3fa8ff", brillo2="#a25bff", brillo3="#3dffc8"),
    "ciudad":   dict(arriba="#06030c", abajo="#34195a", lejos="#1e1438", media="#2e1f50", cerca="#0c0915",
                     suelo="#120d1e", brillo1="#b05cff", brillo2="#4ea0ff", brillo3="#ff3b5c"),
    "interior": dict(pared="#2a1a2c", pared2="#1c111f", suelo="#190f19", luz="#ff4a3a",
                     brillo1="#ff5040", brillo2="#9a4dff", brillo3="#ff9a4a", madera="#2e1d18"),
    "callejon": dict(arriba="#06040c", abajo="#1d2a33", pared="#181220", pared2="#0f0b15", suelo="#120e18",
                     brillo1="#4dffb0", brillo2="#9a5bff", brillo3="#4ea0ff", lejos="#141022", media="#1c1530"),
    "balcon":   dict(arriba="#06030c", abajo="#34195a", lejos="#1e1438", media="#2e1f50", cerca="#0c0915",
                     suelo="#1a1626", brillo1="#b05cff", brillo2="#4ea0ff", brillo3="#ff3b5c", mithral="#c9d3ea"),
}


def rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def _pal(e: Escenario) -> dict:
    return {**PALETAS.get(e.tipo, PALETAS["caverna"]), **(e.paleta or {})}


def _degradado(ctx, y0, y1, c0, c1, x0=X0, x1=X1):
    g = cairo.LinearGradient(0, y0, 0, y1)
    g.add_color_stop_rgb(0, *rgb(c0))
    g.add_color_stop_rgb(1, *rgb(c1))
    ctx.set_source(g)
    ctx.rectangle(x0, y0, x1 - x0, y1 - y0)
    ctx.fill()


def _brillo(ctx, x, y, r, color, alfa):
    g = cairo.RadialGradient(x, y, 0, x, y, r)
    c = rgb(color)
    g.add_color_stop_rgba(0, *c, alfa)
    g.add_color_stop_rgba(1, *c, 0)
    ctx.set_source(g)
    ctx.arc(x, y, r, 0, 2 * math.pi)
    ctx.fill()


def _poligono(ctx, pts, color, borde=None, ancho=3):
    ctx.move_to(*pts[0])
    for p in pts[1:]:
        ctx.line_to(*p)
    ctx.close_path()
    ctx.set_source_rgb(*rgb(color))
    if borde:
        ctx.fill_preserve()
        ctx.set_source_rgba(*rgb(borde), 0.22)
        ctx.set_line_width(ancho)
        ctx.stroke()
    else:
        ctx.fill()


# --------------------------------------------------------------------------- geometría cacheada
@lru_cache(maxsize=64)
def _geom(tipo: str, semilla: int):
    r = random.Random(semilla * 7919 + len(tipo))
    g = {}
    g["estalactitas"] = [[(r.uniform(X0, X1), r.uniform(60, 160), r.uniform(120, 420)) for _ in range(n)]
                         for n in (26, 16, 8)]
    g["estalagmitas"] = [[(r.uniform(X0, X1), r.uniform(80, 200), r.uniform(150, 520)) for _ in range(n)]
                         for n in (22, 12)]
    g["setas"] = [(r.uniform(X0, X1), r.uniform(0.5, 1.2), r.randint(1, 3)) for _ in range(30)]
    g["gotas"] = [(r.uniform(0, 1920), r.uniform(0, 1), r.uniform(0.6, 1.4)) for _ in range(14)]
    torres = []
    for capa, (n, alt) in enumerate(((30, (260, 520)), (18, (380, 760)))):
        fila = []
        for _ in range(n):
            x = r.uniform(X0, X1)
            if abs(x - 960) < 140:
                continue
            h = r.uniform(*alt)
            w = r.uniform(60, 140) * (0.7 if capa == 0 else 1.0)
            ventanas = [(r.uniform(-0.3, 0.3), r.uniform(0.15, 0.85), r.randint(1, 3)) for _ in range(r.randint(3, 9))]
            fila.append((x, w, h, ventanas))
        torres.append(fila)
    g["torres"] = torres
    g["libros"] = [(r.uniform(14, 26), r.uniform(0.7, 1.0), r.randint(0, 5)) for _ in range(160)]
    g["grietas"] = [(r.uniform(-1, 1), r.uniform(-1, 1)) for _ in range(9)]
    return g


# --------------------------------------------------------------------------- capas
def _estalactitas(ctx, lista, color, borde=None, escala=1.0, techo=Y0):
    for x, w, l in lista:
        w, l = w * escala, l * escala
        _poligono(ctx, [(x - w / 2, techo), (x - w * 0.22, techo + 120 + l * 0.6), (x, techo + 200 + l),
                        (x + w * 0.25, techo + 120 + l * 0.55), (x + w / 2, techo)], color, borde)


def _estalagmitas(ctx, lista, color, base, borde=None):
    for x, w, h in lista:
        _poligono(ctx, [(x - w / 2, base), (x - w * 0.2, base - h * 0.55), (x, base - h),
                        (x + w * 0.22, base - h * 0.6), (x + w / 2, base)], color, borde)


def _setas(ctx, setas, pal, t, base, escala=1.0, max_n=30):
    for i, (x, s, c) in enumerate(setas[:max_n]):
        s *= escala
        color = pal["brillo" + str(c)]
        pulso = 0.35 + 0.15 * math.sin(t * 1.7 + i)
        _brillo(ctx, x, base - 40 * s, 140 * s, color, pulso)
        _poligono(ctx, [(x - 8 * s, base), (x - 6 * s, base - 45 * s), (x + 6 * s, base - 45 * s), (x + 9 * s, base)],
                  "#cfc4dd")
        ctx.save()
        ctx.translate(x, base - 45 * s)
        ctx.scale(34 * s, 20 * s)
        ctx.arc(0, 0, 1, math.pi, 2 * math.pi)
        ctx.close_path()
        ctx.restore()
        ctx.set_source_rgb(*rgb(color))
        ctx.fill()


def _caverna(ctx, e, pal, t, g, con_suelo=True):
    _degradado(ctx, Y0, Y1, pal["arriba"], pal["abajo"])
    _brillo(ctx, 960, 650, 1100, pal["brillo2"], 0.12)
    _estalactitas(ctx, g["estalactitas"][0], pal["lejos"], escala=0.8)
    _estalagmitas(ctx, g["estalagmitas"][0], pal["lejos"], 900)
    _setas(ctx, g["setas"], pal, t, 905, 0.5, 14)
    _estalactitas(ctx, g["estalactitas"][1], pal["media"], borde=pal["brillo2"], escala=1.0)
    _estalagmitas(ctx, g["estalagmitas"][1], pal["media"], 960, borde=pal["brillo1"])
    if con_suelo:
        _degradado(ctx, 930, Y1, pal["suelo"], "#05030a")
        _setas(ctx, g["setas"][14:], pal, t, 975, 0.9, 8)
    if "setas" in e.props:
        for i, (x, s, c) in enumerate(g["setas"][:6]):
            xx = 140 + i * 330
            _brillo(ctx, xx, 520, 380, pal["brillo" + str(c)], 0.25)
            _poligono(ctx, [(xx - 30, 985), (xx - 22, 520), (xx + 22, 520), (xx + 34, 985)], "#2a2238")
            ctx.save()
            ctx.translate(xx, 520)
            ctx.scale(190, 110)
            ctx.arc(0, 0, 1, math.pi, 2 * math.pi)
            ctx.close_path()
            ctx.restore()
            ctx.set_source_rgb(*rgb(pal["brillo" + str(c)]))
            ctx.fill()
    # goteo animado
    for x, fase, vel in g["gotas"]:
        y = ((t * vel * 0.5 + fase) % 1.0) * 1000
        ctx.set_source_rgba(*rgb(pal["brillo1"]), 0.6)
        ctx.arc(x, y, 3, 0, 2 * math.pi)
        ctx.fill()


def _ciudad(ctx, e, pal, t, g, con_suelo=True):
    _degradado(ctx, Y0, Y1, pal["arriba"], pal["abajo"])
    _estalactitas(ctx, g["estalactitas"][0], pal["lejos"], escala=0.9)
    for capa, (color, base) in enumerate(((pal["lejos"], 860), (pal["media"], 900))):
        for x, w, h, ventanas in g["torres"][capa]:
            _poligono(ctx, [(x - w / 2, base), (x - w * 0.35, base - h * 0.7), (x - w * 0.1, base - h),
                            (x + w * 0.1, base - h), (x + w * 0.35, base - h * 0.7), (x + w / 2, base)], color)
            for i, (vx, vy, c) in enumerate(ventanas):
                px, py = x + vx * w, base - vy * h
                col = pal["brillo" + str(c)]
                parpadeo = 0.55 + 0.25 * math.sin(t * 0.9 + i + x)
                _brillo(ctx, px, py, 22 if capa else 14, col, parpadeo)
                ctx.set_source_rgb(*rgb(col))
                ctx.rectangle(px - 4, py - 7, 8, 14)
                ctx.fill()
    # Narbondel: pilar central, su brillo marca la hora
    calor = float(_pal(e).get("narbondel", 0.0))
    _poligono(ctx, [(900, 900), (915, Y0), (1005, Y0), (1020, 900)], pal["media"])
    if calor > 0:
        g2 = cairo.LinearGradient(0, 900, 0, 900 - 900 * calor)
        g2.add_color_stop_rgba(0, 1, 0.25, 0.1, 0.9)
        g2.add_color_stop_rgba(1, 1, 0.25, 0.1, 0.0)
        ctx.set_source(g2)
        ctx.rectangle(905, 0, 110, 900)
        ctx.fill()
    if con_suelo:
        # mirador: saliente de roca en primer término
        _poligono(ctx, [(X0, 940), (600, 925), (1100, 950), (1500, 930), (X1, 945), (X1, Y1), (X0, Y1)], pal["cerca"])
        ctx.set_source_rgba(*rgb(pal["brillo1"]), 0.5)
        ctx.set_line_width(4)
        ctx.move_to(X0, 940)
        for p in ((600, 925), (1100, 950), (1500, 930), (X1, 945)):
            ctx.line_to(*p)
        ctx.stroke()


def _interior(ctx, e, pal, t, g):
    _degradado(ctx, Y0, 900, pal["pared2"], pal["pared"])
    # bloques de piedra
    ctx.set_source_rgba(0, 0, 0, 0.25)
    ctx.set_line_width(3)
    for fila, y in enumerate(range(-200, 900, 90)):
        ctx.move_to(X0, y)
        ctx.line_to(X1, y)
        for x in range(X0 + (fila % 2) * 90, X1, 180):
            ctx.move_to(x, y)
            ctx.line_to(x, y + 90)
    ctx.stroke()
    # arcos y columnas
    for x in (120, 1800):
        _poligono(ctx, [(x - 70, 900), (x - 55, Y0), (x + 55, Y0), (x + 70, 900)], "#140b16")
    ctx.set_source_rgba(0, 0, 0, 0.35)
    ctx.set_line_width(60)
    ctx.arc(960, 260, 840, math.pi, 2 * math.pi)
    ctx.stroke()
    # suelo en perspectiva
    _degradado(ctx, 900, Y1, pal["suelo"], "#050306")
    ctx.set_source_rgba(1, 1, 1, 0.05)
    ctx.set_line_width(2)
    for i in range(-12, 13):
        ctx.move_to(960 + i * 60, 900)
        ctx.line_to(960 + i * 260, Y1)
    for y in (930, 980, 1050, 1150):
        ctx.move_to(X0, y)
        ctx.line_to(X1, y)
    ctx.stroke()
    props = set(e.props)
    if "estanterias" in props:
        for xs in (260, 1320):
            _poligono(ctx, [(xs, 200), (xs + 420, 200), (xs + 420, 900), (xs, 900)], pal["madera"])
            x, fila = xs + 12, 0
            for w, alto, c in g["libros"]:
                if x + w > xs + 408:
                    x, fila = xs + 12, fila + 1
                    if fila > 4:
                        break
                y_base = 330 + fila * 135
                cols = ("#5a2230", "#24345a", "#3d2a55", "#2c4a35", "#6a4a22", "#4a1f3d")
                ctx.set_source_rgb(*rgb(cols[c]))
                ctx.rectangle(x, y_base - 110 * alto, w - 3, 110 * alto)
                ctx.fill()
                x += w
    if "espejo" in props:
        _poligono(ctx, [(820, 220), (1100, 220), (1100, 640), (820, 640)], "#151020")
        _poligono(ctx, [(840, 240), (1080, 240), (1080, 620), (840, 620)], "#3a4a6a")
        ctx.set_source_rgba(0.9, 0.95, 1, 0.8)
        ctx.set_line_width(3)
        for dx, dy in g["grietas"]:
            ctx.move_to(960, 430)
            ctx.line_to(960 + dx * 120, 430 + dy * 190)
        ctx.stroke()
    if "telaranas" in props:
        for cx, cy in ((-40, -60), (1960, -60)):
            ctx.set_source_rgba(*rgb(pal["brillo2"]), 0.5)
            ctx.set_line_width(2)
            for k in range(9):
                a = math.pi * k / 8
                ctx.move_to(cx, cy)
                ctx.line_to(cx + math.cos(a) * 500 * (1 if cx < 0 else -1), cy + math.sin(a) * 500)
            for rad in range(80, 500, 70):
                ctx.arc(cx, cy, rad, 0, math.pi)
                ctx.new_sub_path()
            ctx.stroke()
    if "altar_arana" in props:
        _arana(ctx, 960, 560, 1.6, "#1a1022", pal["brillo2"], t)
        _poligono(ctx, [(760, 960), (790, 800), (1130, 800), (1160, 960)], "#24182a")
        _poligono(ctx, [(760, 800), (1160, 800), (1150, 780), (770, 780)], "#3a2840")
    if "trono" in props:
        _arana(ctx, 960, 470, 1.0, "#120a14", pal["brillo2"], t)
        _poligono(ctx, [(820, 960), (820, 560), (870, 480), (960, 440), (1050, 480), (1100, 560), (1100, 960)], "#1d1020")
        _poligono(ctx, [(850, 960), (850, 600), (1070, 600), (1070, 960)], "#4a1d52")
        _poligono(ctx, [(800, 760), (1120, 760), (1120, 800), (800, 800)], "#2a1730")
    if "velas" in props:
        for x in (420, 1500):
            _candelabro(ctx, x, pal, t)


def _arana(ctx, x, y, s, color, brillo, t):
    _brillo(ctx, x, y, 260 * s, brillo, 0.18)
    ctx.set_line_width(14 * s)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_source_rgb(*rgb(color))
    for lado in (-1, 1):
        for k in range(4):
            a = math.radians(-50 + k * 32)
            mx, my = x + lado * math.cos(a) * 120 * s, y + math.sin(a) * 90 * s - 40 * s
            ctx.move_to(x, y)
            ctx.line_to(mx, my)
            ctx.line_to(mx + lado * 60 * s, my + 120 * s)
            ctx.stroke()
    for cy, r in ((y - 20 * s, 55 * s), (y + 60 * s, 75 * s)):
        ctx.arc(x, cy, r, 0, 2 * math.pi)
        ctx.fill()
    ctx.set_source_rgb(1, 0.2, 0.25)
    for dx in (-14, 0, 14):
        ctx.arc(x + dx * s, y - 30 * s, 5 * s, 0, 2 * math.pi)
        ctx.fill()


def _candelabro(ctx, x, pal, t):
    _poligono(ctx, [(x - 8, 960), (x - 6, 640), (x + 6, 640), (x + 8, 960)], "#2b2027")
    _poligono(ctx, [(x - 60, 960), (x + 60, 960), (x + 30, 935), (x - 30, 935)], "#2b2027")
    _poligono(ctx, [(x - 70, 645), (x + 70, 645), (x + 70, 635), (x - 70, 635)], "#2b2027")
    for i, dx in enumerate((-55, 0, 55)):
        llama = 1 + 0.15 * math.sin(t * 13 + i * 2.1 + x)
        _brillo(ctx, x + dx, 590, 170 * llama, pal["luz"], 0.35)
        _poligono(ctx, [(x + dx - 9, 636), (x + dx - 9, 595), (x + dx + 9, 595), (x + dx + 9, 636)], "#d9c9b0")
        ctx.save()
        ctx.translate(x + dx, 585)
        ctx.scale(8, 18 * llama)
        ctx.arc(0, 0, 1, 0, 2 * math.pi)
        ctx.restore()
        ctx.set_source_rgb(*rgb("#ffd37a"))
        ctx.fill()


def _callejon(ctx, e, pal, t, g):
    _degradado(ctx, Y0, Y1, pal["arriba"], pal["abajo"])
    _estalactitas(ctx, g["estalactitas"][0], pal["lejos"], escala=0.7)
    # torre de Sorcere: aguja esbelta al fondo
    _brillo(ctx, 960, 400, 500, pal["brillo1"], 0.15)
    _poligono(ctx, [(880, 900), (905, 160), (960, -150), (1015, 160), (1040, 900)], pal["media"])
    for i in range(8):
        y = 820 - i * 90
        _brillo(ctx, 960, y, 30, pal["brillo1"], 0.6 + 0.2 * math.sin(t * 2 + i))
        ctx.set_source_rgb(*rgb(pal["brillo1"]))
        ctx.rectangle(954, y - 12, 12, 24)
        ctx.fill()
    # paredes del callejón en perspectiva
    for lado in (-1, 1):
        borde_x = 960 + lado * 360
        lejos_x = 960 + lado * 2000
        _poligono(ctx, [(borde_x, 120), (lejos_x, Y0 - 300), (lejos_x, Y1), (borde_x, 930)], pal["pared"])
        ctx.set_source_rgba(0, 0, 0, 0.35)
        ctx.set_line_width(3)
        for f in (0.15, 0.35, 0.55, 0.75):
            ctx.move_to(borde_x, 120 + (930 - 120) * f)
            ctx.line_to(lejos_x, (Y0 - 300) + (Y1 - Y0 + 300) * f)
        ctx.stroke()
        for k in range(3):
            xx = borde_x + lado * (80 + k * 170)
            _brillo(ctx, xx, 520, 110, pal["brillo2" if k % 2 else "brillo3"], 0.35)
            _poligono(ctx, [(xx - 25, 560), (xx + 25, 560), (xx + 25, 470), (xx - 25, 470)], pal["pared2"])
    _degradado(ctx, 925, Y1, pal["suelo"], "#030205")


def _balcon(ctx, e, pal, t, g):
    _ciudad(ctx, e, pal, t, g, con_suelo=False)
    _poligono(ctx, [(X0, 930), (X1, 930), (X1, Y1), (X0, Y1)], pal["suelo"])
    ctx.set_source_rgba(*rgb(pal["mithral"]), 0.4)
    ctx.set_line_width(2)
    for x in range(X0, X1, 120):
        ctx.move_to(x, 930)
        ctx.line_to(x - 200, Y1)
    ctx.stroke()


DIBUJANTES = {"caverna": _caverna, "ciudad": _ciudad, "interior": _interior,
              "callejon": _callejon, "balcon": _balcon}


def dibujar_escenario(ctx, e: Escenario, t: float):
    pal = _pal(e)
    g = _geom(e.tipo, e.semilla)
    DIBUJANTES.get(e.tipo, _caverna)(ctx, e, pal, t, g)


def plano_frontal(ctx, e: Escenario, t: float):
    """Elementos por delante de los personajes (barandilla, niebla, estalactitas cercanas)."""
    pal = _pal(e)
    g = _geom(e.tipo, e.semilla)
    if e.tipo == "balcon":
        mith = pal["mithral"]
        _poligono(ctx, [(X0, 1040), (X1, 1040), (X1, 1062), (X0, 1062)], mith)
        for x in range(X0, X1, 70):
            _poligono(ctx, [(x - 7, 1062), (x + 7, 1062), (x + 7, Y1), (x - 7, Y1)], mith)
            ctx.set_source_rgba(0, 0, 0, 0.35)
            ctx.rectangle(x + 1, 1062, 6, Y1 - 1062)
            ctx.fill()
    if e.tipo in ("caverna", "ciudad"):
        _estalactitas(ctx, g["estalactitas"][2], pal.get("cerca", "#0b0814"), escala=1.2, techo=Y0 - 100)
    if "niebla" in e.props:
        for i in range(6):
            x = (i * 420 + t * 25) % 2600 - 300
            _brillo(ctx, x, 960, 360, pal.get("brillo1", "#88aaff"), 0.12)
