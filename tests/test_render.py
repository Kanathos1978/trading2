import json
import subprocess
import pytest
import yaml
from anim90.proyecto import Proyecto
from anim90.render import render_episodio

GUION = """Title: Prueba

# BLOQUE 1: Inicio [[bloque 00:00-00:10]]

INT. SALA DE AUDIENCIAS #1#

DININ entra en la sala.

DININ
(susurrando)
Medianoche.

VIERNA
(subtítulos - lenguaje de señas)
La hora señalada.
"""


@pytest.fixture
def proyecto(tmp_path):
    for d in ("personajes", "escenarios", "guiones"):
        (tmp_path / d).mkdir()
    (tmp_path / "proyecto.yaml").write_text(yaml.safe_dump({"titulo": "Prueba"}))
    (tmp_path / "personajes" / "dinin.yaml").write_text(yaml.safe_dump({"id": "dinin", "nombre": "Dinin", "alias": ["DININ"]}))
    (tmp_path / "escenarios" / "sala.yaml").write_text(yaml.safe_dump(
        {"id": "sala", "tipo": "interior", "coincide": ["SALA DE AUDIENCIAS"], "props": ["velas"]}))
    (tmp_path / "guiones" / "ep01.fountain").write_text(GUION)
    return Proyecto.cargar(tmp_path)


def _probe(ruta):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(ruta)],
                       capture_output=True, text=True, check=True)
    return json.loads(r.stdout)


def test_render_preview_completo(proyecto):
    res = render_episodio(proyecto, proyecto.raiz / "guiones" / "ep01.fountain", preview=True, tam=(320, 180))
    info = _probe(res["video"])
    tipos = sorted(s["codec_type"] for s in info["streams"])
    assert tipos == ["audio", "video"]
    assert float(info["format"]["duration"]) == pytest.approx(res["duracion"], abs=0.5)
    assert res["srt"].exists() and "Medianoche." in res["srt"].read_text(encoding="utf-8")
    assert res["capitulos"].read_text(encoding="utf-8").startswith("00:00")
    assert res["miniatura"].exists()
    assert res["segmentos_nuevos"] >= 2

    res2 = render_episodio(proyecto, proyecto.raiz / "guiones" / "ep01.fountain", preview=True, tam=(320, 180))
    assert res2["segmentos_nuevos"] == 0


def test_ajuste_de_bloques_alarga_el_video(proyecto):
    res = render_episodio(proyecto, proyecto.raiz / "guiones" / "ep01.fountain", preview=True, tam=(160, 90),
                          ajustar=True)
    assert res["duracion"] == pytest.approx(14, abs=1)   # 4 s de título + 10 s de bloque


def test_cli_rango_de_escenas():
    from anim90.cli import _rango
    assert _rango("1-3,7") == {1, 2, 3, 7}


def _lufs(ruta):
    import re as _re
    r = subprocess.run(["ffmpeg", "-i", str(ruta), "-af", "ebur128=framelog=quiet", "-f", "null", "-"],
                       capture_output=True, text=True)
    return float(_re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr)[-1])


def test_volumen_normalizado_para_youtube(proyecto):
    res = render_episodio(proyecto, proyecto.raiz / "guiones" / "ep01.fountain", preview=True, tam=(160, 90),
                          ajustar=True)
    assert _lufs(res["video"]) == pytest.approx(-14, abs=1.0)
