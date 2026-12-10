import cairo
import numpy as np
import pytest
from anim90.escenarios import Escenario
from anim90.dibujo_escenario import dibujar_escenario, TIPOS, plano_frontal
from anim90.efectos import PostProceso, infravision


def _buf(w=320, h=180):
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    return s, cairo.Context(s)


@pytest.mark.parametrize("tipo", TIPOS)
def test_cada_tipo_de_escenario_dibuja(tipo):
    s, ctx = _buf()
    ctx.scale(320 / 1920, 180 / 1080)
    e = Escenario("x", tipo=tipo, props=["trono", "velas", "altar_arana", "estanterias", "espejo", "setas", "narbondel"])
    dibujar_escenario(ctx, e, t=1.0)
    plano_frontal(ctx, e, t=1.0)
    a = np.ndarray((180, 320, 4), np.uint8, s.get_data())
    assert (a[..., 3] == 255).mean() > 0.99          # cubre todo el cuadro
    assert a[..., :3].std() > 3                      # no es un color plano


def test_postproceso_conserva_forma_y_tipo():
    buf = np.full((180, 320, 4), 128, np.uint8)
    pp = PostProceso(320, 180, grano=0.08, vhs=True, vineta=0.4)
    out = pp.aplicar(buf, 3)
    assert out.shape == buf.shape and out.dtype == np.uint8
    assert not np.array_equal(out, buf)


def test_infravision_cambia_colores():
    buf = np.zeros((10, 10, 4), np.uint8)
    buf[..., :3] = 200
    out = infravision(buf.copy())
    assert out.shape == buf.shape and not np.array_equal(out[..., :3], buf[..., :3])
