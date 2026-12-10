"""Repositorio de voces y resolución del audio de cada línea.

Orden de resolución (el render nunca depende de Voicemod):
1. voces_procesadas/<ep>/<id>.wav  — ya pasada por Voicemod (atril o procesado)
2. grabaciones/<ep>/<id>.wav       — tu grabación cruda + filtros locales del personaje
3. espeak-ng                       — voz provisional sintética + filtros locales
4. silencio con duración estimada  — 2,6 palabras por segundo
"""
from __future__ import annotations

import csv
import hashlib
import json
import logging
import shutil
import subprocess
import wave
from dataclasses import dataclass, field
from pathlib import Path

log = logging.getLogger("anim90")

ESPEAK = shutil.which("espeak-ng")
TASA = 48000
PALABRAS_POR_SEG = 2.6


@dataclass
class PerfilVoz:
    id: str
    nombre: str = ""
    voicemod_voz: str | None = None          # id de la voz en Voicemod (p. ej. "nv-demon")
    espeak: dict = field(default_factory=dict)   # {voz: "es", tono: 0-99, velocidad: ppm} solo para la voz provisional
    filtros: dict = field(default_factory=dict)  # tono, grave, agudo, eco, coro, vibrato, distorsion, volumen

    @classmethod
    def desde_dict(cls, d: dict) -> "PerfilVoz":
        return cls(**{k: v for k, v in d.items() if k in cls.__dataclass_fields__})


PERFIL_DEFECTO = PerfilVoz("defecto")


def cadena_ffmpeg(p: PerfilVoz) -> str:
    f = p.filtros or {}
    partes = [f"aresample={TASA}"]
    tono = float(f.get("tono", 0))
    if tono:
        r = 2 ** (tono / 12)
        partes += [f"asetrate={TASA}*{r:.5f}", f"aresample={TASA}"]
        tempo = 1 / r
        while tempo < 0.5:
            partes.append("atempo=0.5")
            tempo /= 0.5
        partes.append(f"atempo={tempo:.5f}")
    if f.get("grave"):
        partes.append(f"bass=g={float(f['grave'])}")
    if f.get("agudo"):
        partes.append(f"treble=g={float(f['agudo'])}")
    if f.get("distorsion"):
        bits = max(4, int(16 - 10 * float(f["distorsion"])))
        partes.append(f"acrusher=bits={bits}:mix={min(1.0, float(f['distorsion'])):.2f}:mode=log")
    if f.get("coro"):
        partes.append("chorus=0.6:0.9:50|60:0.4|0.32:0.25|0.4:2|2.3")
    if f.get("vibrato"):
        partes.append(f"vibrato=f=5:d={min(1.0, float(f['vibrato'])):.2f}")
    if f.get("eco"):
        e = float(f["eco"])
        partes.append(f"aecho=0.8:0.85:70|140|260:{0.35 * e:.2f}|{0.25 * e:.2f}|{0.15 * e:.2f}")
    if f.get("volumen"):
        partes.append(f"volume={float(f['volumen'])}dB")
    partes += ["highpass=f=70", "alimiter=limit=0.95"]
    return ",".join(partes)


def duracion_wav(ruta: Path) -> float:
    with wave.open(str(ruta), "rb") as w:
        return w.getnframes() / w.getframerate()


def escribir_silencio(ruta: Path, segundos: float):
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(ruta), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(TASA)
        w.writeframes(b"\x00\x00" * int(segundos * TASA))


def _ffmpeg(entrada: Path, salida: Path, filtros: str):
    salida.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(entrada), "-af", filtros,
                    "-ac", "1", "-ar", str(TASA), "-sample_fmt", "s16", str(salida)], check=True)


def perfil_de(proyecto, personaje_guion: str) -> PerfilVoz:
    p = proyecto.personaje_por_nombre(personaje_guion)
    return proyecto.voces.get(p.voz or p.id) or proyecto.voces.get(p.id) or PERFIL_DEFECTO


def carpeta_episodio(linea_id: str) -> str:
    return linea_id.split("_", 1)[0]


def resolver_audio(proyecto, linea) -> Path | None:
    if linea.senas or not linea.texto:
        return None
    perfil = perfil_de(proyecto, linea.personaje)
    ep = carpeta_episodio(linea.id)
    raiz = Path(proyecto.raiz)
    procesada = raiz / "voces_procesadas" / ep / f"{linea.id}.wav"
    cruda = raiz / "grabaciones" / ep / f"{linea.id}.wav"
    cache = raiz / "cache" / "voces"

    if procesada.exists():
        origen, filtros = procesada, f"aresample={TASA},alimiter=limit=0.95"
    elif cruda.exists():
        origen, filtros = cruda, cadena_ffmpeg(perfil)
    else:
        origen, filtros = None, cadena_ffmpeg(perfil)

    clave = json.dumps([str(origen), origen.stat().st_mtime if origen else 0, linea.texto, filtros,
                        perfil.espeak, ESPEAK is not None], sort_keys=True)
    salida = cache / f"{linea.id}_{hashlib.sha1(clave.encode()).hexdigest()[:10]}.wav"
    if salida.exists():
        return salida

    if origen is not None:
        _ffmpeg(origen, salida, filtros)
    elif ESPEAK:
        tmp = cache / f"{linea.id}_espeak.wav"
        tmp.parent.mkdir(parents=True, exist_ok=True)
        e = perfil.espeak or {}
        subprocess.run([ESPEAK, "-v", str(e.get("voz", "es")), "-p", str(e.get("tono", 45)),
                        "-s", str(e.get("velocidad", 150)), "-w", str(tmp), linea.texto], check=True)
        _ffmpeg(tmp, salida, filtros)
        tmp.unlink(missing_ok=True)
    else:
        palabras = max(1, len(linea.texto.split()))
        log.warning("Sin grabación ni espeak-ng para %s: silencio de %.1f s", linea.id, palabras / PALABRAS_POR_SEG)
        escribir_silencio(salida, palabras / PALABRAS_POR_SEG)
    return salida


def hoja_grabacion(episodio, destino: Path) -> Path:
    """CSV para grabar: qué decir, con qué intención y con qué nombre guardar cada archivo."""
    from .guion import Linea
    destino = Path(destino)
    destino.mkdir(parents=True, exist_ok=True)
    ruta = destino / f"hoja_grabacion_ep{episodio.numero:02d}.csv"
    with open(ruta, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["archivo", "personaje", "escena", "intencion", "texto"])
        for esc in episodio.escenas:
            for el in esc.elementos:
                if isinstance(el, Linea) and not el.senas:
                    w.writerow([f"{el.id}.wav", el.personaje, esc.numero, ", ".join(el.acotaciones), el.texto])
    return ruta
