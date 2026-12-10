import cairo
import numpy as np
import pytest
from anim90.personajes import Personaje
from anim90.dibujo_personaje import dibujar_personaje, hoja_modelo, POSES, EXPRESIONES

PERSONAJES = [
    Personaje("zak", "Zak", cuerpo="musculoso", pelo="largo", ropa="armadura", armas=["cimitarras", "latigo"]),
    Personaje("mal", "Mal", sexo="f", cuerpo="delgado", pelo="trenzado", ropa="tunica_embarazada"),
    Personaje("bri", "Bri", sexo="f", cuerpo="imponente", pelo="largo", ropa="armadura", armas=["latigo_serpientes"]),
    Personaje("sr", "Sin Rostro", pelo="capucha", ropa="tunica", rasgos=["sin_rostro"]),
    Personaje("din", "Din", pelo="corto", ropa="capa_noble", armas=["ballesta_mano", "espada_corta"]),
    Personaje("mas", "Mas", pelo="despeinado", ropa="harapos", armas=["ballesta_mano"]),
    Personaje("bebe", "Bebé", cuerpo="bebe", ropa="panales", altura=0.3, paleta={"ojos": "#c9a0ff"}),
]


def _pixeles(p, pose, expr, boca):
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, 300, 400)
    ctx = cairo.Context(s)
    dibujar_personaje(ctx, p, x=150, y_pies=390, escala=360, pose=pose, expresion=expr,
                      boca=boca, parpadeo=False, mirando=1, t=0.5)
    return np.ndarray((400, 300, 4), np.uint8, s.get_data())


@pytest.mark.parametrize("p", PERSONAJES, ids=lambda p: p.id)
def test_todas_las_poses_y_expresiones_dibujan(p):
    for pose in POSES:
        for expr in EXPRESIONES:
            a = _pixeles(p, pose, expr, boca=2)
            visibles = a[..., 3] > 0
            assert visibles.sum() > 1500, (pose, expr)
            # contorno negro presente
            oscuros = visibles & (a[..., :3].max(axis=2) < 30)
            assert oscuros.sum() > 200, (pose, expr)


def test_mirando_izquierda_es_espejo():
    p = PERSONAJES[0]
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, 300, 400)
    ctx = cairo.Context(s)
    dibujar_personaje(ctx, p, 150, 390, 360, "senalar", "neutral", 0, False, -1, 0.0)
    a = np.ndarray((400, 300, 4), np.uint8, s.get_data())
    cols = np.where(a[..., 3].any(axis=0))[0]
    assert cols.min() < 150 - 60  # el brazo que señala sale hacia la izquierda


def test_hoja_modelo():
    s = hoja_modelo(PERSONAJES[1])
    assert s.get_width() >= 1600 and s.get_height() >= 900
