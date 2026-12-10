"""Entregables para YouTube: subtítulos .srt, capítulos y miniatura."""
from __future__ import annotations

from pathlib import Path

from .audio import DESFASE_VOZ


def _t_srt(s: float) -> str:
    ms = int(round(s * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    sec, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{sec:02d},{ms:03d}"


def _t_cap(s: float) -> str:
    s = int(s)
    h, r = divmod(s, 3600)
    m, sec = divmod(r, 60)
    return f"{h}:{m:02d}:{sec:02d}" if h else f"{m:02d}:{sec:02d}"


def srt(planos) -> str:
    bloques, n = [], 0
    for p in planos:
        if p.linea is None or not p.linea.texto:
            continue
        n += 1
        a = p.inicio + (0 if p.linea.senas else DESFASE_VOZ)
        b = p.inicio + p.dur - 0.05
        quien = p.linea.personaje.title()
        bloques.append(f"{n}\n{_t_srt(a)} --> {_t_srt(b)}\n{quien}: {p.linea.texto}\n")
    return "\n".join(bloques)


def capitulos(planos, episodio) -> str:
    lineas = [f"00:00 {episodio.titulo}"]
    vistos = set()
    for p in planos:
        if p.escena is None:
            continue
        clave = p.escena.bloque.titulo if p.escena.bloque else p.escena.encabezado
        if clave in vistos:
            continue
        vistos.add(clave)
        t = max(p.inicio, 10 * len(lineas))  # YouTube pide capítulos de al menos 10 s
        lineas.append(f"{_t_cap(t)} {clave}")
    return "\n".join(lineas) + "\n"


def escribir(planos, episodio, carpeta: Path, nombre: str) -> dict:
    carpeta.mkdir(parents=True, exist_ok=True)
    r_srt = carpeta / f"{nombre}.srt"
    r_cap = carpeta / f"{nombre}_capitulos.txt"
    r_srt.write_text(srt(planos), encoding="utf-8")
    r_cap.write_text(capitulos(planos, episodio), encoding="utf-8")
    return {"srt": r_srt, "capitulos": r_cap}
