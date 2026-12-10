"""Convierte la 'biblia de producción' del usuario (texto de PDF) a Fountain."""
from __future__ import annotations

import re

R_BLOQUE = re.compile(r"^(BLOQUE\s+\d+\s*:.*?)\s*\((\d+:\d+)\s*-\s*(\d+:\d+)\)\s*$")
R_ESCENA = re.compile(r"^ESCENA\s+(\d+)\.\s*(.+)$")
R_PROMPT = re.compile(r"^Prompt Google Flow:\s*(.*)$", re.IGNORECASE)
R_SFX = re.compile(r"^Audio\s*/\s*SFX:\s*(.*)$", re.IGNORECASE)
R_ACCION = re.compile(r"^Acci[oó]n:\s*(.*)$", re.IGNORECASE)
R_VO = re.compile(r"^VOZ EN OFF \(([^)]+)\):\s*(.*)$")
R_DIALOGO = re.compile(r"^([A-ZÁÉÍÓÚÑÜ][A-ZÁÉÍÓÚÑÜ'’ .]*?):\s*(.*)$")
R_PAGINA = re.compile(r"^Página \d+ de \d+$")
R_PAREN_INICIAL = re.compile(r"^\(([^)]*)\)\s*(.*)$")


def importar_biblia(texto: str) -> str:
    lineas = [l.strip() for l in texto.splitlines()]
    titulo = ""
    for l in lineas:
        m = re.match(r"^SERIE:\s*(.+?)(\s*\(.*\))?$", l)
        if m:
            titulo = m.group(1).strip()
            break
    episodio = ""
    for l in lineas:
        if m := re.search(r"Episodio\s+(\d+)\s*:\s*[\"“]?([^\"”]+)[\"”]?", l):
            episodio = f"Episodio {m.group(1)}: {m.group(2).strip()}"
            break

    elementos: list[dict] = []  # {"tipo":..., "texto":..., ...}
    dentro = False
    for l in lineas:
        if not l or R_PAGINA.match(l):
            continue
        if l.startswith("PARTE II"):
            break
        if l.startswith("PARTE I"):
            dentro = True
            continue
        if not dentro:
            continue
        if m := R_BLOQUE.match(l):
            elementos.append({"tipo": "bloque", "texto": m.group(1).strip(), "t": (m.group(2), m.group(3))})
        elif m := R_ESCENA.match(l):
            elementos.append({"tipo": "escena", "num": m.group(1), "texto": m.group(2).strip()})
        elif m := R_PROMPT.match(l):
            elementos.append({"tipo": "prompt", "texto": m.group(1)})
        elif m := R_SFX.match(l):
            elementos.append({"tipo": "sfx", "texto": m.group(1)})
        elif m := R_ACCION.match(l):
            elementos.append({"tipo": "accion", "texto": m.group(1)})
        elif m := R_VO.match(l):
            elementos.append({"tipo": "dialogo", "nombre": m.group(1).strip() + " (V.O.)", "texto": m.group(2)})
        elif (m := R_DIALOGO.match(l)) and any(c.isalpha() for c in m.group(1)):
            elementos.append({"tipo": "dialogo", "nombre": m.group(1).strip(), "texto": m.group(2)})
        elif elementos:
            elementos[-1]["texto"] = (elementos[-1]["texto"] + " " + l).strip()

    salida = [f"Title: {titulo or 'Sin título'}"] + ([f"Episode: {episodio}"] if episodio else []) + [""]
    for e in elementos:
        t = re.sub(r"\s+", " ", e["texto"]).strip()
        if e["tipo"] == "bloque":
            a, b = e["t"]
            salida += [f"# {t} [[bloque {a}-{b}]]", ""]
        elif e["tipo"] == "escena":
            salida += [f"{t} #{e['num']}#", ""]
        elif e["tipo"] in ("prompt", "sfx"):
            salida += [f"[[{e['tipo']}: {t}]]", ""]
        elif e["tipo"] == "accion":
            salida += ["!" + t if t == t.upper() else t, ""]
        else:
            bloque = [e["nombre"].upper()]
            if m := R_PAREN_INICIAL.match(t):
                bloque.append(f"({m.group(1).strip()})")
                t = m.group(2)
            bloque.append(t)
            salida += bloque + [""]
    return "\n".join(salida)
