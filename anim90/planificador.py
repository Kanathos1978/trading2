"""Convierte un Episodio en una lista de planos con duración, reparto, poses y expresiones."""
from __future__ import annotations

import copy
import math
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

from .guion import Accion, Escena, Linea, Nota

DUR_TITULO = 4.0
DUR_APERTURA = 3.0
MARGEN_LINEA = 0.35

EXPR_CLAVES = [
    ("susurr", "susurro"), ("grit", "enfadado"), ("furios", "enfadado"), ("enfad", "enfadado"),
    ("rabia", "enfadado"), ("voz gruesa", "enfadado"), ("desprecio", "desprecio"), ("ironia", "desprecio"),
    ("sonrisa", "sonrisa_malvada"), ("perfid", "sonrisa_malvada"), ("arrogan", "sonrisa_malvada"),
    ("exhaust", "cansado"), ("cansad", "cansado"), ("triste", "triste"), ("llor", "triste"),
    ("alarma", "sorprendido"), ("sorpre", "sorprendido"), ("atonit", "sorprendido"),
    ("aterr", "asustado"), ("miedo", "asustado"),
]
POSE_ACOTACION = [("apunta", "senalar"), ("señala", "senalar"), ("senala", "senalar")]
POSE_ACCION = [("arrodill", "arrodillado"), ("sentad", "sentado"), ("en su trono", "sentado"),
               ("desenvain", "en_guardia"), ("lidera el asalto", "en_guardia"), ("ataca", "en_guardia"),
               ("conjura", "conjurar"), ("hechizo", "conjurar"), ("invoca", "conjurar"),
               ("cruza los brazos", "brazos_cruzados")]


def _norm(s: str) -> str:
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()


@dataclass
class Actor:
    personaje_id: str
    x: float
    pose: str = "de_pie"
    expresion: str = "neutral"
    mirando: int = 1


@dataclass
class Plano:
    escena: Escena | None
    inicio: float
    dur: float
    tipo: str                         # titulo | general | medio | primer_plano
    foco: str | None = None           # personaje_id del que habla
    linea: Linea | None = None
    audio: Path | None = None
    reparto: list[Actor] = field(default_factory=list)
    efecto: str | None = None
    subtitulo: str | None = None
    escenario_id: str | None = None
    cam: dict | None = None
    texto: str | None = None          # texto de pantalla (título)


def _expresion(acotaciones) -> str | None:
    t = _norm(" ".join(acotaciones))
    for clave, ex in EXPR_CLAVES:
        if clave in t:
            return ex
    return None


def _alias_regex(proyecto):
    tabla = []
    for p in proyecto.personajes.values():
        for a in set(p.alias + [p.nombre.upper(), p.id.upper()]):
            if a:
                tabla.append((re.compile(r"(?<![A-Z])" + re.escape(_norm(a).upper()) + r"(?![A-Z])"), p.id))
    tabla.sort(key=lambda x: -len(x[0].pattern))
    return tabla


def _mencionados(texto: str, tabla) -> list[tuple[int, str]]:
    t = _norm(texto).upper()
    encontrados = {}
    for rx, pid in tabla:
        m = rx.search(t)
        if m and (pid not in encontrados or m.start() < encontrados[pid]):
            encontrados[pid] = m.start()
    return sorted((pos, pid) for pid, pos in encontrados.items())


def _reparto_escena(escena: Escena, proyecto, tabla) -> list[str]:
    orden: list[str] = []
    for el in escena.elementos:
        if isinstance(el, Nota) and el.clave == "en escena":
            return [proyecto.personaje_por_nombre(n.strip().rsplit(" ", 1)[0] if n.strip().endswith((" izq", " der", " centro")) else n.strip()).id
                    for n in el.valor.split(",") if n.strip()]
    for el in escena.elementos:
        if isinstance(el, Accion):
            for _, pid in _mencionados(el.texto, tabla):
                if pid not in orden:
                    orden.append(pid)
        elif isinstance(el, Linea) and not el.vo:
            pid = proyecto.personaje_por_nombre(el.personaje).id
            if pid not in orden:
                orden.append(pid)
    return orden


def _posiciones(n: int) -> list[float]:
    if n == 1:
        return [960.0]
    if n == 2:
        return [700.0, 1220.0]
    return [400 + i * (1120 / (n - 1)) for i in range(n)]


def planificar(ep, proyecto, duraciones: dict, ajustar_bloques: bool = False, audios: dict | None = None,
               escenas=None) -> list[Plano]:
    audios = audios or {}
    tabla = _alias_regex(proyecto)
    planos = [Plano(None, 0, DUR_TITULO, "titulo", texto=ep.titulo,
                    subtitulo=ep.meta.get("episode") or ep.meta.get("episodio"))]
    for escena in ep.escenas:
        if escenas is not None and escena.numero not in escenas:
            continue
        esc_def = proyecto.escenario_para(escena.encabezado)
        efecto = esc_def.efecto
        ids = _reparto_escena(escena, proyecto, tabla)
        actores = {}
        for pid, x in zip(ids, _posiciones(len(ids))):
            pers = proyecto.personajes.get(pid)
            actores[pid] = Actor(pid, x, pers.pose_defecto if pers else "de_pie", "neutral", 1 if x <= 960 else -1)
        alternar = 0
        cam_pendiente = None
        primeros = len(planos)

        def nuevo(tipo, dur, **kw):
            nonlocal cam_pendiente
            p = Plano(escena, 0, dur, tipo, reparto=[copy.copy(a) for a in actores.values()], efecto=efecto,
                      escenario_id=esc_def.id, cam=cam_pendiente, **kw)
            cam_pendiente = None
            planos.append(p)
            return p

        for el in escena.elementos:
            if isinstance(el, Nota):
                if el.clave == "cam":
                    cam_pendiente = {"orden": el.valor}
                elif el.clave == "efecto":
                    efecto = el.valor.strip() or None
                elif el.clave == "pose":
                    nombre, _, pose = el.valor.rpartition(" ")
                    pid = proyecto.personaje_por_nombre(nombre).id
                    if pid in actores:
                        actores[pid].pose = pose
                elif el.clave == "pausa":
                    nuevo("general", float(el.valor or 1))
                continue
            if isinstance(el, Accion):
                for frase in re.split(r"(?<=[.!?])\s+", el.texto):
                    menc = _mencionados(frase, tabla)
                    if menc:
                        nf = _norm(frase)
                        for clave, pose in POSE_ACCION:
                            if clave in nf and menc[0][1] in actores:
                                actores[menc[0][1]].pose = pose
                palabras = len(el.texto.split())
                nuevo("general", min(8.0, max(2.5, palabras / 2.8)))
                continue
            if isinstance(el, Linea):
                if len(planos) == primeros:
                    nuevo("general", DUR_APERTURA)
                pid = proyecto.personaje_por_nombre(el.personaje).id
                if el.vo or pid not in actores:
                    nuevo("general", duraciones.get(el.id, 2.0) + MARGEN_LINEA, linea=el, audio=audios.get(el.id))
                    continue
                actor = actores[pid]
                pose_previa = actor.pose
                ex = _expresion(el.acotaciones) or "neutral"
                actor.expresion = ex
                na = _norm(" ".join(el.acotaciones))
                for clave, pose in POSE_ACOTACION:
                    if clave in na:
                        actor.pose = pose
                if el.senas:
                    actor.pose = "senas"
                    dur = max(2.5, 0.9 * math.ceil(len(el.texto.split()) / 3))
                    nuevo("medio", dur, foco=pid, linea=el, subtitulo=el.texto)
                else:
                    tipo = "medio" if alternar % 2 == 0 else "primer_plano"
                    nuevo(tipo, duraciones.get(el.id, 2.0) + MARGEN_LINEA, foco=pid, linea=el,
                          audio=audios.get(el.id))
                alternar += 1
                actor.expresion = "neutral"
                if el.senas:
                    actor.pose = pose_previa
        if len(planos) == primeros:
            nuevo("general", DUR_APERTURA)

    if ajustar_bloques:
        _ajustar(planos, ep)
    t = 0.0
    for p in planos:
        p.inicio = t
        t += p.dur
    return planos


def _ajustar(planos: list[Plano], ep):
    for b in ep.bloques:
        if b.inicio is None or b.fin is None:
            continue
        del_bloque = [p for p in planos if p.escena is not None and p.escena.bloque is b]
        if not del_bloque:
            continue
        natural = sum(p.dur for p in del_bloque)
        extra = (b.fin - b.inicio) - natural
        if extra <= 0:
            continue
        estirables = [p for p in del_bloque if p.tipo == "general" and p.linea is None]
        if not estirables:
            estirables = [p for p in del_bloque if p.tipo == "general"] or del_bloque
        base = sum(p.dur for p in estirables)
        for p in estirables:
            p.dur += extra * p.dur / base
