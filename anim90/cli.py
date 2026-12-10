"""Línea de comandos: python -m anim90 <orden> …"""
from __future__ import annotations

import argparse
import asyncio
import logging
import sys
from pathlib import Path


def _rango(texto: str | None):
    if not texto:
        return None
    nums = set()
    for parte in texto.split(","):
        a, _, b = parte.partition("-")
        nums.update(range(int(a), int(b or a) + 1))
    return nums


def _episodio(proy, guion):
    from .guion import parsear_fountain
    from .render import leer_guion, numero_episodio
    return parsear_fountain(leer_guion(Path(guion)), numero_episodio(Path(guion)))


def main(argv=None):
    ap = argparse.ArgumentParser(prog="anim90", description="Motor de animación estilo años 90")
    ap.add_argument("--proyecto", "-p", default=".", help="carpeta del proyecto de la serie")
    sub = ap.add_subparsers(dest="orden", required=True)

    s = sub.add_parser("importar", help="convierte la biblia (PDF o texto) a guion Fountain")
    s.add_argument("entrada")
    s.add_argument("-o", "--salida", required=True)

    s = sub.add_parser("hoja-modelo", help="dibuja la hoja de modelo de personajes")
    s.add_argument("personajes", nargs="*", help="ids (vacío = todos)")

    s = sub.add_parser("voces", help="repositorio de voces")
    s.add_argument("accion", choices=["hoja", "generar", "voicemod-lista"])
    s.add_argument("guion", nargs="?")

    s = sub.add_parser("atril", help="graba las líneas a través de Voicemod (PC con Voicemod)")
    s.add_argument("guion")
    s.add_argument("--personaje")
    s.add_argument("--dispositivo", type=int, help="índice del micrófono virtual de Voicemod")

    s = sub.add_parser("procesar", help="pasa las grabaciones crudas por Voicemod (cable virtual)")
    s.add_argument("guion")
    s.add_argument("--salida-disp", type=int, required=True, help="cable virtual que entra en Voicemod")
    s.add_argument("--entrada-disp", type=int, required=True, help="micrófono virtual de Voicemod")

    s = sub.add_parser("render", help="renderiza el episodio")
    s.add_argument("guion")
    s.add_argument("--escenas", help="p. ej. 1-5 o 2,4,9")
    s.add_argument("--preview", action="store_true", help="baja resolución y rápido")
    s.add_argument("--formato", choices=["16:9", "4:3"])
    s.add_argument("--ajustar-bloques", action="store_true", help="estira los planos a los tiempos de cada BLOQUE")
    s.add_argument("--procesos", type=int)
    s.add_argument("--salida")

    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    if a.orden == "importar":
        from .render import leer_guion
        texto = leer_guion(Path(a.entrada))
        Path(a.salida).parent.mkdir(parents=True, exist_ok=True)
        Path(a.salida).write_text(texto, encoding="utf-8")
        print(f"Guion escrito en {a.salida}")
        return

    from .proyecto import Proyecto
    proy = Proyecto.cargar(a.proyecto)

    if a.orden == "hoja-modelo":
        from .dibujo_personaje import hoja_modelo
        dest = Path(proy.raiz) / "salida" / "hojas_modelo"
        dest.mkdir(parents=True, exist_ok=True)
        for pid in (a.personajes or list(proy.personajes)):
            p = proy.personajes[pid]
            ruta = dest / f"{pid}.png"
            hoja_modelo(p).write_to_png(str(ruta))
            print(ruta)
    elif a.orden == "voces":
        from .guion import Linea
        from .voces import hoja_grabacion, resolver_audio
        if a.accion == "voicemod-lista":
            from .voicemod import cliente_desde_config

            async def listar():
                c = await cliente_desde_config(proy.config).conectar()
                for v in await c.voces():
                    print(f"{v.get('id')}\t{v.get('friendlyName', '')}")
                await c.cerrar()
            asyncio.run(listar())
            return
        if not a.guion:
            sys.exit("Indica el guion")
        ep = _episodio(proy, a.guion)
        if a.accion == "hoja":
            print(hoja_grabacion(ep, Path(proy.raiz) / "grabaciones" / f"ep{ep.numero:02d}"))
        else:
            for esc in ep.escenas:
                for el in esc.elementos:
                    if isinstance(el, Linea):
                        print(f"{el.id}: {resolver_audio(proy, el)}")
    elif a.orden == "atril":
        from .voicemod import atril
        atril(proy, _episodio(proy, a.guion), a.personaje, a.dispositivo)
    elif a.orden == "procesar":
        from .voicemod import procesar_grabaciones
        procesar_grabaciones(proy, _episodio(proy, a.guion), a.salida_disp, a.entrada_disp)
    elif a.orden == "render":
        from .render import render_episodio
        r = render_episodio(proy, a.guion, a.salida, _rango(a.escenas), a.preview, a.formato,
                            a.ajustar_bloques, procesos=a.procesos)
        m, s_ = divmod(int(r["duracion"]), 60)
        print(f"Vídeo: {r['video']} ({m}:{s_:02d})\nSubtítulos: {r['srt']}\nCapítulos: {r['capitulos']}\n"
              f"Miniatura: {r['miniatura']}")
