import pytest
import yaml
from anim90.guion import parsear_fountain
from anim90.proyecto import Proyecto
from anim90.planificador import planificar

GUION = """Title: Prueba

# BLOQUE 1: Conspiración [[bloque 00:00-01:00]]

INT. CASA DO'URDEN - SALA DE AUDIENCIAS #4#

Dinin entra con arrogancia. BRIZA acaricia su látigo, pero MATRONA MALICIA la detiene.

DININ
La Casa DeVir se refugia tras su verja.

BRIZA
(furiosa)
Atacaremos antes del resplandor.

ZAKNAFEIN
(desde las sombras, con desprecio)
De acuerdo con la costumbre.

EXT. CALLEJÓN #3#

EL SIN ROSTRO se arrodilla ante Dinin.

EL SIN ROSTRO
(subtítulos - lenguaje de señas)
¿Has traído mi paga, segundo hijo?
"""


@pytest.fixture
def proyecto(tmp_path):
    for d in ("personajes", "escenarios"):
        (tmp_path / d).mkdir()
    for pid, alias in (("dinin", ["DININ"]), ("briza", ["BRIZA"]), ("malicia", ["MATRONA MALICIA"]),
                       ("zaknafein", ["ZAKNAFEIN"]), ("sin_rostro", ["EL SIN ROSTRO"])):
        (tmp_path / "personajes" / f"{pid}.yaml").write_text(yaml.safe_dump({"id": pid, "nombre": pid, "alias": alias}))
    return Proyecto.cargar(tmp_path)


def _planos(proyecto, ajustar=False):
    ep = parsear_fountain(GUION)
    dur = {}
    for e in ep.escenas:
        for el in e.elementos:
            if hasattr(el, "id"):
                dur[el.id] = 2.0
    return planificar(ep, proyecto, dur, ajustar_bloques=ajustar)


def test_titulo_y_reparto_desde_acciones(proyecto):
    planos = _planos(proyecto)
    assert planos[0].tipo == "titulo" and planos[0].dur == 4
    sala = [p for p in planos if p.escena is not None and p.escena.numero == 4]
    ids = [a.personaje_id for a in sala[0].reparto]
    assert ids[:3] == ["dinin", "briza", "malicia"] and "zaknafein" in ids


def test_izquierda_mira_a_la_derecha(proyecto):
    p = [p for p in _planos(proyecto) if p.reparto][0]
    for a in p.reparto:
        assert a.mirando == (1 if a.x <= 960 else -1)


def test_acotacion_cambia_expresion_del_que_habla(proyecto):
    p = [p for p in _planos(proyecto) if p.linea is not None and p.linea.personaje == "BRIZA"][0]
    briza = [a for a in p.reparto if a.personaje_id == "briza"][0]
    assert briza.expresion == "enfadado" and p.foco == "briza"
    assert p.dur == pytest.approx(2.35)


def test_senas_con_subtitulo_y_pose(proyecto):
    p = [p for p in _planos(proyecto) if p.subtitulo][0]
    sr = [a for a in p.reparto if a.personaje_id == "sin_rostro"][0]
    assert sr.pose == "senas" and p.audio is None and p.subtitulo.startswith("¿Has traído")


def test_accion_arrodillarse(proyecto):
    planos = [p for p in _planos(proyecto) if p.escena is not None and p.escena.numero == 3]
    sr = [a for a in planos[0].reparto if a.personaje_id == "sin_rostro"][0]
    assert sr.pose == "arrodillado"


def test_ajuste_de_bloque(proyecto):
    planos = _planos(proyecto, ajustar=True)
    total = sum(p.dur for p in planos if p.tipo != "titulo")
    assert total == pytest.approx(60, abs=1)
    # los inicios son acumulativos
    for a, b in zip(planos, planos[1:]):
        assert b.inicio == pytest.approx(a.inicio + a.dur)
