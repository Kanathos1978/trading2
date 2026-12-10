import wave
import shutil
import pytest
from anim90.guion import Linea, parsear_fountain
from anim90.proyecto import Proyecto
from anim90 import voces
from anim90.voces import PerfilVoz, cadena_ffmpeg, resolver_audio, hoja_grabacion, duracion_wav


def _proy(tmp_path):
    (tmp_path / "proyecto.yaml").write_text("titulo: X\n")
    return Proyecto.cargar(tmp_path)


def test_cadena_tono_usa_asetrate_y_atempo():
    c = cadena_ffmpeg(PerfilVoz("x", filtros={"tono": 3}))
    assert "asetrate=48000*1.18921" in c and "atempo=0.84090" in c


def test_cadena_sin_filtros_es_valida():
    assert cadena_ffmpeg(PerfilVoz("x")).startswith("aresample=48000")


def test_sin_grabacion_ni_espeak_da_silencio_estimado(tmp_path, monkeypatch):
    monkeypatch.setattr(voces, "ESPEAK", None)
    proy = _proy(tmp_path)
    l = Linea("DININ", "uno dos tres cuatro cinco seis siete ocho nueve diez once doce trece", [], False, False,
              "ep01_e02_l001_DININ")
    ruta = resolver_audio(proy, l)
    assert ruta.exists()
    assert duracion_wav(ruta) == pytest.approx(13 / 2.6, abs=0.1)


def test_grabacion_tiene_prioridad(tmp_path, monkeypatch):
    monkeypatch.setattr(voces, "ESPEAK", None)
    proy = _proy(tmp_path)
    d = tmp_path / "grabaciones" / "ep01"
    d.mkdir(parents=True)
    with wave.open(str(d / "ep01_e02_l001_DININ.wav"), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(44100)
        w.writeframes(b"\x00\x10" * 44100 * 2)
    l = Linea("DININ", "hola", [], False, False, "ep01_e02_l001_DININ")
    assert duracion_wav(resolver_audio(proy, l)) == pytest.approx(2.0, abs=0.05)


def test_senas_no_tiene_audio(tmp_path):
    l = Linea("DININ", "hola", ["señas"], False, True, "ep01_e02_l001_DININ")
    assert resolver_audio(_proy(tmp_path), l) is None


def test_hoja_grabacion(tmp_path):
    ep = parsear_fountain("INT. SALA #4#\n\nDININ\n(susurrando)\nHola.\n")
    destino = hoja_grabacion(ep, tmp_path)
    texto = destino.read_text(encoding="utf-8")
    assert "ep01_e04_l001_DININ" in texto and "susurrando" in texto and "Hola." in texto


@pytest.mark.skipif(shutil.which("espeak-ng") is None, reason="sin espeak-ng")
def test_voz_provisional_con_espeak(tmp_path):
    l = Linea("DININ", "Medianoche. La hora señalada.", [], False, False, "ep01_e02_l001_DININ")
    d = duracion_wav(resolver_audio(_proy(tmp_path), l))
    assert 1.0 < d < 5.0
