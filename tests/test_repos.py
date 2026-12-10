import logging
import pytest
import yaml
from anim90.proyecto import Proyecto


@pytest.fixture
def proyecto(tmp_path):
    (tmp_path / "personajes").mkdir()
    (tmp_path / "escenarios").mkdir()
    (tmp_path / "voces").mkdir()
    (tmp_path / "proyecto.yaml").write_text(yaml.safe_dump({"titulo": "Prueba"}))
    (tmp_path / "personajes" / "malicia.yaml").write_text(yaml.safe_dump({
        "id": "malicia", "nombre": "Matrona Malicia", "alias": ["MATRONA MALICIA", "MALICIA"],
        "cuerpo": "delgado", "ropa": "tunica_embarazada", "paleta": {"ojos": "#ff0000"}}))
    (tmp_path / "escenarios" / "sala.yaml").write_text(yaml.safe_dump({
        "id": "sala_audiencias", "tipo": "interior", "coincide": ["SALA DE AUDIENCIAS"]}))
    (tmp_path / "escenarios" / "casa.yaml").write_text(yaml.safe_dump({
        "id": "casa", "tipo": "interior", "coincide": ["CASA DO'URDEN"]}))
    return Proyecto.cargar(tmp_path)


def test_personaje_por_alias(proyecto):
    p = proyecto.personaje_por_nombre("MATRONA MALICIA")
    assert p.id == "malicia" and p.paleta["ojos"] == "#ff0000"
    assert p.paleta["piel"]  # la paleta se completa con valores por defecto
    assert proyecto.personaje_por_nombre("Malicia").id == "malicia"


def test_personaje_desconocido_es_generico_con_aviso(proyecto, caplog):
    with caplog.at_level(logging.WARNING):
        p = proyecto.personaje_por_nombre("NALFEIN")
    assert p.id == "nalfein" and p.nombre == "Nalfein"
    assert "NALFEIN" in caplog.text


def test_escenario_por_subcadena_mas_larga(proyecto):
    e = proyecto.escenario_para("INT. CASA DO'URDEN - SALA DE AUDIENCIAS")
    assert e.id == "sala_audiencias"


def test_escenario_desconocido_es_caverna(proyecto, caplog):
    with caplog.at_level(logging.WARNING):
        e = proyecto.escenario_para("EXT. LUGAR RARO")
    assert e.tipo == "caverna" and "LUGAR RARO" in caplog.text


def test_raiz_relativa_se_resuelve(tmp_path, monkeypatch):
    (tmp_path / "serie").mkdir()
    monkeypatch.chdir(tmp_path)
    assert Proyecto.cargar("serie").raiz.is_absolute()
