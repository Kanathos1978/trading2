"""Render del episodio: planos → fotogramas (cairo) → segmentos por escena (ffmpeg) → MP4 final."""
from __future__ import annotations

import dataclasses
import hashlib
import json
import logging
import math
import os
import re
import shutil
import subprocess
import tempfile
from multiprocessing import get_context
from pathlib import Path

import cairo
import numpy as np

from . import youtube
from .audio import DESFASE_VOZ, envolvente, mezclar
from .dibujo_escenario import dibujar_escenario, plano_frontal
from .dibujo_personaje import POSE, dibujar_personaje
from .efectos import PostProceso, infravision
from .escenarios import CAVERNA_DEFECTO, Escenario
from .guion import Linea, parsear_fountain
from .importar import importar_biblia
from .personajes import Personaje
from .planificador import planificar
from .voces import duracion_wav, resolver_audio

log = logging.getLogger("anim90")
VERSION_MOTOR = "2"
SUELO = 980
ALTO_PERSONAJE = 620
FUNDIDO = 0.35


# --------------------------------------------------------------------------- utilidades
def leer_guion(ruta: Path) -> str:
    ruta = Path(ruta)
    if ruta.suffix.lower() == ".pdf":
        if shutil.which("pdftotext"):
            texto = subprocess.run(["pdftotext", "-layout", str(ruta), "-"], capture_output=True, text=True,
                                   check=True).stdout
        else:
            try:
                from pypdf import PdfReader
            except ImportError:
                raise SystemExit("Para leer PDF instala pypdf (pip install pypdf) o poppler (pdftotext)")
            texto = "\n".join(p.extract_text() or "" for p in PdfReader(str(ruta)).pages)
        return importar_biblia(texto)
    texto = ruta.read_text(encoding="utf-8")
    if "PARTE I" in texto and "ESCENA " in texto:
        return importar_biblia(texto)
    return texto


def numero_episodio(ruta: Path) -> int:
    m = re.search(r"ep(?:isodio)?[_ -]?(\d+)", Path(ruta).stem, re.IGNORECASE)
    return int(m.group(1)) if m else 1


def _suave(x: float) -> float:
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def _texto_contorno(ctx, texto, x, y, tam, relleno, contorno=10, fuente="DejaVu Serif"):
    ctx.select_font_face(fuente, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(tam)
    ext = ctx.text_extents(texto)
    x0 = x - ext.width / 2 - ext.x_bearing
    ctx.move_to(x0 + tam * 0.06, y + tam * 0.06)
    ctx.text_path(texto)
    ctx.set_source_rgba(0, 0, 0, 0.6)
    ctx.fill()
    ctx.move_to(x0, y)
    ctx.text_path(texto)
    ctx.set_line_width(contorno)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ctx.set_source_rgb(0.03, 0.02, 0.05)
    ctx.stroke_preserve()
    ctx.set_source(relleno)
    ctx.fill()


def _partir(texto: str, ancho: int = 48) -> list[str]:
    lineas, actual = [], ""
    for p in texto.split():
        if len(actual) + len(p) + 1 > ancho and actual:
            lineas.append(actual)
            actual = p
        else:
            actual = f"{actual} {p}".strip()
    return lineas + ([actual] if actual else [])


# --------------------------------------------------------------------------- dibujante
class Dibujante:
    def __init__(self, proyecto, ancho: int, alto: int, fps: int, estilo: dict, postproceso: bool = True):
        self.proyecto, self.W, self.H, self.fps = proyecto, ancho, alto, fps
        self.surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, ancho, alto)
        self.ctx = cairo.Context(self.surf)
        self.capa = None
        self.pp = PostProceso(ancho, alto, estilo.get("grano", 0.05), estilo.get("vhs", True),
                              estilo.get("vineta", 0.35)) if postproceso else None
        self.envs: dict[str, np.ndarray] = {}
        self.imagenes: dict[str, cairo.ImageSurface] = {}

    # ---- cámara
    def _actor(self, plano, pid):
        return next((a for a in plano.reparto if a.personaje_id == pid), None)

    def _cabeza_y(self, actor) -> float:
        p = self.proyecto.personajes.get(actor.personaje_id)
        altura = p.altura if p else 1.0
        bebe = p is not None and p.cuerpo == "bebe"
        dy = POSE.get(actor.pose, POSE["de_pie"])["dy"] if not bebe else 0
        return SUELO - ((0.72 if bebe else 0.91) - dy) * ALTO_PERSONAJE * altura

    def camara(self, plano, tl: float):
        e = _suave(tl / max(plano.dur, 0.01))
        orden = (plano.cam or {}).get("orden", "").lower()
        tipo, foco = plano.tipo, plano.foco
        m = re.match(r"(primer_plano|medio|general)\s*(.*)", orden)
        if m:
            tipo = m.group(1)
            if m.group(2):
                pid = self.proyecto.personaje_por_nombre(m.group(2)).id
                foco = pid if self._actor(plano, pid) else foco
        a = self._actor(plano, foco) if foco else None
        if tipo == "primer_plano" and a:
            z = 3.0 + 0.12 * e
            return a.x + a.mirando * 25, self._cabeza_y(a) + 25, z
        if tipo == "medio" and a:
            otros = [o for o in plano.reparto if o is not a]
            o = min(otros, key=lambda o: abs(o.x - a.x)) if otros else None
            if o is not None and abs(o.x - a.x) < 760:
                z = min(2.0, max(1.3, 1920 / (abs(o.x - a.x) + 560)))
                cx = (a.x + o.x) / 2
            else:
                z, cx = 1.9, a.x + a.mirando * 80
            z += 0.04 * e
            alto_vis = 1080 / z
            return cx, min(SUELO + 80 - alto_vis / 2, 330 + alto_vis / 2), z
        zm = re.search(r"zoom\s+([\d.]+)", orden)
        z = 1.0 + ((float(zm.group(1)) - 1.0) if zm else 0.05) * e
        cx = 960.0
        if "paneo der" in orden:
            cx = 860 + 200 * e
        elif "paneo izq" in orden:
            cx = 1060 - 200 * e
        return cx, 540.0, z

    def _transformar(self, ctx, cx, cy, z):
        alto_vis = 1080 / z
        ancho_vis = alto_vis * self.W / self.H
        cy = min(cy, 1280 - alto_vis / 2)
        s = self.H / alto_vis
        ctx.scale(s, s)
        ctx.translate(-(cx - ancho_vis / 2), -(cy - alto_vis / 2))

    # ---- piezas
    def _boca(self, plano, actor, tl) -> int:
        if plano.foco != actor.personaje_id or plano.audio is None or (plano.linea and plano.linea.senas):
            return 0
        clave = str(plano.audio)
        if clave not in self.envs:
            self.envs[clave] = envolvente(Path(plano.audio), self.fps)
        env = self.envs[clave]
        i = int((tl - DESFASE_VOZ) * self.fps)
        return int(env[i]) if 0 <= i < len(env) else 0

    def _fondo(self, ctx, esc: Escenario, t):
        if esc.imagen:
            ruta = Path(self.proyecto.raiz) / esc.imagen
            if str(ruta) not in self.imagenes:
                self.imagenes[str(ruta)] = cairo.ImageSurface.create_from_png(str(ruta))
            img = self.imagenes[str(ruta)]
            ctx.save()
            ctx.scale(1920 / img.get_width(), 1080 / img.get_height())
            ctx.set_source_surface(img, 0, 0)
            ctx.paint()
            ctx.restore()
        else:
            dibujar_escenario(ctx, esc, t)

    def _personajes(self, ctx, plano, tl, t):
        for a in sorted(plano.reparto, key=lambda a: a.personaje_id == plano.foco):
            p = self.proyecto.personajes.get(a.personaje_id) or Personaje.generico(a.personaje_id)
            fase = (t + (sum(map(ord, a.personaje_id)) % 7) * 0.53) % 3.9
            dibujar_personaje(ctx, p, a.x, SUELO, ALTO_PERSONAJE, a.pose, a.expresion,
                              self._boca(plano, a, tl), fase < 0.13, a.mirando, t)

    def _titulo(self, ctx, plano, tl):
        e = _suave(tl / plano.dur)
        ctx.save()
        self._transformar(ctx, 960, 540, 1.0 + 0.08 * e)
        dibujar_escenario(ctx, CAVERNA_DEFECTO, tl)
        ctx.restore()
        ctx.save()
        ctx.scale(self.H / 1080, self.H / 1080)          # espacio de 1080 de alto, centrado
        ctx.translate((self.W * 1080 / self.H - 1920) / 2, 0)
        g = cairo.LinearGradient(0, 380, 0, 560)
        g.add_color_stop_rgb(0, 0.85, 0.75, 1.0)
        g.add_color_stop_rgb(0.5, 0.62, 0.32, 0.95)
        g.add_color_stop_rgb(1, 0.92, 0.2, 0.45)
        escala = 0.9 + 0.1 * _suave(tl / 1.2)
        ctx.translate(960, 500)
        ctx.scale(escala, escala)
        _texto_contorno(ctx, (plano.texto or "").upper(), 0, 0, 150, g, 16)
        if plano.subtitulo:
            _texto_contorno(ctx, plano.subtitulo, 0, 150, 62, cairo.SolidPattern(1, 0.85, 0.4), 9,
                            "DejaVu Sans")
        ctx.restore()

    def _subtitulo(self, ctx, texto):
        lineas = _partir(texto)
        tam = self.H * 0.045
        ctx.select_font_face("DejaVu Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        ctx.set_font_size(tam)
        alto_caja = tam * 1.35 * len(lineas) + tam * 0.6
        y0 = self.H * 0.93 - alto_caja
        ctx.set_source_rgba(0, 0, 0, 0.55)
        ctx.rectangle(self.W * 0.12, y0, self.W * 0.76, alto_caja)
        ctx.fill()
        for i, l in enumerate(lineas):
            ext = ctx.text_extents(l)
            ctx.move_to(self.W / 2 - ext.width / 2 - ext.x_bearing, y0 + tam * 1.2 + i * tam * 1.35)
            ctx.set_source_rgb(1, 0.95, 0.7)
            ctx.show_text(l)

    # ---- fotograma
    def dibujar(self, plano, tl: float, t: float, n: int, fundido: float = 1.0, post: bool = True) -> np.ndarray:
        ctx = self.ctx
        ctx.save()
        ctx.set_source_rgb(0, 0, 0)
        ctx.paint()
        if plano.tipo == "titulo":
            self._titulo(ctx, plano, tl)
        else:
            esc = self.proyecto.escenarios.get(plano.escenario_id) or CAVERNA_DEFECTO
            cx, cy, z = self.camara(plano, tl)
            ctx.save()
            self._transformar(ctx, cx, cy, z)
            self._fondo(ctx, esc, t)
            self._personajes(ctx, plano, tl, t)
            plano_frontal(ctx, esc, t)
            ctx.restore()
            if plano.efecto == "infravision":
                self.surf.flush()
                if self.capa is None:
                    self.capa = cairo.ImageSurface(cairo.FORMAT_ARGB32, self.W, self.H)
                c2 = cairo.Context(self.capa)
                c2.set_operator(cairo.OPERATOR_CLEAR)
                c2.paint()
                c2.set_operator(cairo.OPERATOR_OVER)
                self._transformar(c2, cx, cy, z)
                self._personajes(c2, plano, tl, t)
                self.capa.flush()
                mascara = np.ndarray((self.H, self.W, 4), np.uint8, self.capa.get_data())[..., 3].copy()
                buf = np.ndarray((self.H, self.W, 4), np.uint8, self.surf.get_data())
                infravision(buf, mascara)
                self.surf.mark_dirty()
            if plano.subtitulo:
                self._subtitulo(ctx, plano.subtitulo)
        ctx.restore()
        self.surf.flush()
        buf = np.ndarray((self.H, self.W, 4), np.uint8, self.surf.get_data())
        out = self.pp.aplicar(buf, n) if (self.pp and post) else buf.copy()
        if fundido < 1.0:
            out[..., :3] = (out[..., :3].astype(np.float32) * fundido).astype(np.uint8)
        return out


# --------------------------------------------------------------------------- segmentos
def _clave_segmento(planos, proyecto, cfg) -> str:
    ids = {a.personaje_id for p in planos for a in p.reparto}
    datos = {
        "v": VERSION_MOTOR, "cfg": cfg,
        "planos": [{k: (str(v) if k == "audio" else v) for k, v in dataclasses.asdict(p).items()
                    if k not in ("escena", "inicio")} | {"esc": p.escena.numero if p.escena else None}
                   for p in planos],
        "pers": {i: dataclasses.asdict(proyecto.personajes[i]) for i in sorted(ids) if i in proyecto.personajes},
        "esc": {p.escenario_id: dataclasses.asdict(proyecto.escenarios[p.escenario_id])
                for p in planos if p.escenario_id in proyecto.escenarios},
    }
    return hashlib.sha1(json.dumps(datos, sort_keys=True, default=str).encode()).hexdigest()[:16]


def _render_segmento(args):
    planos, proyecto, cfg, destino = args
    W, H, fps, fps_salida = cfg["ancho"], cfg["alto"], cfg["fps"], cfg["fps_salida"]
    dib = Dibujante(proyecto, W, H, fps, cfg["estilo"], postproceso=not cfg["preview"] or cfg["estilo"].get("en_preview", False))
    vf = f"fps={fps_salida}"
    if cfg["formato"] == "4:3":
        ancho_final = int(math.ceil(H * 16 / 9 / 2) * 2)
        vf += f",pad={ancho_final}:{H}:(ow-iw)/2:0:black"
    tmp = destino.with_suffix(".tmp.mp4")
    proc = subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{W}x{H}",
         "-r", str(fps), "-i", "-", "-vf", vf, "-c:v", "libx264",
         "-preset", "ultrafast" if cfg["preview"] else "medium", "-crf", "26" if cfg["preview"] else "19",
         *([] if cfg["preview"] else ["-maxrate", "10M", "-bufsize", "20M"]),
         "-pix_fmt", "yuv420p", "-r", str(fps_salida), "-f", "mp4", str(tmp)], stdin=subprocess.PIPE)
    total = sum(round(p.dur * fps) for p in planos)
    t_base = (planos[0].escena.numero * 13.7) if planos[0].escena else 0.0
    n = 0
    for p in planos:
        for k in range(round(p.dur * fps)):
            tl = k / fps
            fade = min(1.0, (n + 1) / (FUNDIDO * fps), (total - n) / (FUNDIDO * fps))
            frame = dib.dibujar(p, tl, t_base + n / fps, n, fade)
            proc.stdin.write(frame.tobytes())
            n += 1
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError(f"ffmpeg falló al codificar {destino.name}")
    tmp.replace(destino)
    return destino


# --------------------------------------------------------------------------- episodio
def render_episodio(proyecto, guion_path, salida=None, escenas=None, preview=False, formato=None,
                    ajustar=False, tam=None, procesos=None) -> dict:
    guion_path = Path(guion_path)
    raiz = Path(proyecto.raiz)
    num = numero_episodio(guion_path)
    ep = parsear_fountain(leer_guion(guion_path), num)
    if not ep.titulo or ep.titulo == "Sin título":
        ep.titulo = proyecto.config.get("titulo", "Sin título")
    conf = proyecto.config
    formato = formato or conf.get("formato", "16:9")
    W, H = tam or ((640, 360) if preview else tuple(conf["resolucion"]))
    if formato == "4:3":
        W = int(round(H * 4 / 3 / 2) * 2)
    fps = int(conf.get("fps_dibujo", 12))
    cfg = {"ancho": W, "alto": H, "fps": fps, "fps_salida": int(conf.get("fps_salida", 24)),
           "formato": formato, "estilo": conf.get("estilo", {}), "preview": preview}

    # audio de cada línea
    duraciones, audios = {}, {}
    for esc in ep.escenas:
        if escenas is not None and esc.numero not in escenas:
            continue
        for el in esc.elementos:
            if isinstance(el, Linea):
                ruta = resolver_audio(proyecto, el)
                if ruta is not None:
                    audios[el.id] = ruta
                    duraciones[el.id] = duracion_wav(ruta) + DESFASE_VOZ
    planos = planificar(ep, proyecto, duraciones, ajustar_bloques=ajustar, audios=audios, escenas=escenas)
    t = 0.0
    for p in planos:                      # duraciones exactas en fotogramas de dibujo
        p.dur = max(1, round(p.dur * fps)) / fps
        p.inicio = t
        t += p.dur
    total = t

    # segmentos por escena
    grupos: list[list] = []
    for p in planos:
        if grupos and p.escena is not None and grupos[-1][0].escena is p.escena:
            grupos[-1].append(p)
        else:
            grupos.append([p])
    dir_seg = raiz / "cache" / "segmentos"
    dir_seg.mkdir(parents=True, exist_ok=True)
    trabajos, rutas = [], []
    for g in grupos:
        destino = dir_seg / f"{_clave_segmento(g, proyecto, cfg)}.mp4"
        rutas.append(destino)
        if not destino.exists():
            trabajos.append((g, proyecto, cfg, destino))
    n_proc = procesos or min(len(trabajos), os.cpu_count() or 2, 6)
    if trabajos:
        log.info("Dibujando %d escenas (%d procesos)…", len(trabajos), max(1, n_proc))
        if n_proc > 1 and len(trabajos) > 1:
            with get_context("spawn").Pool(n_proc) as pool:
                pool.map(_render_segmento, trabajos)
        else:
            for tr in trabajos:
                _render_segmento(tr)

    # montaje final
    salida = Path(salida) if salida else raiz / "salida"
    salida.mkdir(parents=True, exist_ok=True)
    sufijo = f"_escenas{min(escenas)}-{max(escenas)}" if escenas else ""
    nombre = f"ep{num:02d}{sufijo}" + ("_preview" if preview else "")
    with tempfile.TemporaryDirectory() as td:
        lista = Path(td) / "lista.txt"
        lista.write_text("".join(f"file '{r.as_posix()}'\n" for r in rutas))
        video = Path(td) / "video.mp4"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lista),
                        "-c", "copy", str(video)], check=True)
        mezcla = mezclar(planos, proyecto.escenarios, total, Path(td) / "mezcla.wav")
        final = salida / f"{nombre}.mp4"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(video), "-i", str(mezcla),
                        "-af", _loudnorm(mezcla), "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                        "-ar", "48000", "-shortest", "-movflags", "+faststart", str(final)], check=True)
    extras = youtube.escribir(planos, ep, salida, nombre)
    miniatura = salida / f"{nombre}_miniatura.png"
    _miniatura(proyecto, planos, ep, miniatura, fps, cfg["estilo"])
    return {"video": final, "duracion": total, "segmentos_nuevos": len(trabajos), "miniatura": miniatura,
            "planos": planos, **extras}


def _medir_lufs(wav: Path, filtro: str | None = None) -> float:
    cmd = ["ffmpeg", "-hide_banner", "-i", str(wav)]
    cmd += ["-af", (filtro + "," if filtro else "") + "ebur128=framelog=quiet", "-f", "null", "-"]
    r = subprocess.run(cmd, capture_output=True, text=True)
    valores = re.findall(r"I:\s+(-?[\d.]+|-inf) LUFS", r.stderr)
    return float(valores[-1]) if valores and valores[-1] != "-inf" else float("-inf")


def _loudnorm(wav: Path, objetivo: float = -14.0) -> str:
    """Compresión suave + ganancia medida + limitador a -1,5 dBTP, ajustado en varias pasadas."""
    comp = "acompressor=threshold=-26dB:ratio=3:attack=8:release=200"
    lim = f"alimiter=limit={10 ** (-1.5 / 20):.4f}:level=false"
    medido = _medir_lufs(wav, comp)
    if medido == float("-inf"):
        return comp
    ganancia = objetivo - medido
    for _ in range(4):
        filtro = f"{comp},volume={ganancia:.2f}dB,{lim}"
        diff = objetivo - _medir_lufs(wav, filtro)
        if abs(diff) < 0.3:
            break
        ganancia += diff
    return f"{comp},volume={ganancia:.2f}dB,{lim}"


def _miniatura(proyecto, planos, ep, ruta: Path, fps, estilo):
    candidatos = [p for p in planos if p.tipo == "primer_plano"] or [p for p in planos if p.tipo == "medio"] or planos
    p = candidatos[0]
    dib = Dibujante(proyecto, 1280, 720, fps, estilo, postproceso=False)
    dib.dibujar(p, p.dur / 2, p.dur / 2, 0)
    if p.tipo != "titulo":
        ctx = dib.ctx
        g = cairo.LinearGradient(0, 560, 0, 690)
        g.add_color_stop_rgb(0, 0.85, 0.75, 1.0)
        g.add_color_stop_rgb(1, 0.92, 0.2, 0.45)
        _texto_contorno(ctx, ep.titulo.upper(), 640, 670, 96, g, 12)
    dib.surf.write_to_png(str(ruta))
