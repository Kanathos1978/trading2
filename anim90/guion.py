"""Modelo de guion y parser Fountain (con anotaciones propias [[...]])."""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

ENCABEZADO_RE = re.compile(r"^(INT|EXT|INT\./EXT|I/E|EST)[\. ]", re.IGNORECASE)
NUM_ESCENA_RE = re.compile(r"\s*#(\d+)#\s*$")
NOTA_RE = re.compile(r"^\[\[(.+)\]\]$")
BLOQUE_TIEMPO_RE = re.compile(r"\[\[bloque\s+(\d+):(\d+)\s*-\s*(\d+):(\d+)\]\]", re.IGNORECASE)
EXTENSION_RE = re.compile(r"\s*\((V\.O\.|O\.S\.|O\.C\.|CONT'D)\)\s*$", re.IGNORECASE)
PAREN_INTERNO_RE = re.compile(r"\s*\(([^)]*)\)\s*")


@dataclass
class Bloque:
    titulo: str
    inicio: float | None = None
    fin: float | None = None


@dataclass
class Linea:
    personaje: str
    texto: str
    acotaciones: list[str]
    vo: bool
    senas: bool
    id: str


@dataclass
class Accion:
    texto: str


@dataclass
class Nota:
    clave: str
    valor: str


@dataclass(eq=False)
class Escena:
    numero: int
    encabezado: str
    elementos: list = field(default_factory=list)
    bloque: Bloque | None = None


@dataclass
class Episodio:
    titulo: str
    numero: int
    escenas: list[Escena]
    bloques: list[Bloque]
    meta: dict = field(default_factory=dict)


def id_nombre(nombre: str) -> str:
    """'MATRONA MALICIA' -> 'MATRONA_MALICIA' (sin tildes ni apóstrofos)."""
    s = unicodedata.normalize("NFKD", nombre).encode("ascii", "ignore").decode()
    s = re.sub(r"[^A-Za-z0-9]+", "_", s.replace("'", "")).strip("_")
    return s.upper()


def _es_personaje(linea: str) -> bool:
    if ENCABEZADO_RE.match(linea) or linea.startswith(("#", "[[", "(", "!")):
        return False
    base = EXTENSION_RE.sub("", linea)
    return any(c.isalpha() for c in base) and base == base.upper() and len(base) < 40


def _nota(contenido: str) -> Nota:
    if ":" in contenido:
        k, v = contenido.split(":", 1)
    else:
        k, _, v = contenido.partition(" ")
    return Nota(k.strip().lower(), v.strip())


def _parrafos(texto: str) -> list[list[str]]:
    parrafos, actual = [], []
    for linea in texto.splitlines():
        if linea.strip():
            actual.append(linea.strip())
        elif actual:
            parrafos.append(actual)
            actual = []
    if actual:
        parrafos.append(actual)
    return parrafos


def parsear_fountain(texto: str, numero_episodio: int = 1) -> Episodio:
    parrafos = _parrafos(texto)
    meta: dict[str, str] = {}
    # Portada: primer párrafo con líneas "Clave: valor"
    if parrafos and all(re.match(r"^[A-Za-z][\w ]*:\s", l) for l in parrafos[0]):
        for l in parrafos.pop(0):
            k, v = l.split(":", 1)
            meta[k.strip().lower()] = v.strip()

    escenas: list[Escena] = []
    bloques: list[Bloque] = []
    bloque: Bloque | None = None
    escena: Escena | None = None
    contador = 0

    def escena_actual() -> Escena:
        nonlocal escena
        if escena is None:
            escena = Escena(len(escenas) + 1, "", [], bloque)
            escenas.append(escena)
        return escena

    for p in parrafos:
        cabeza = p[0]
        if cabeza.startswith("#") and not cabeza.startswith("#" * 2 + "#"):
            t = BLOQUE_TIEMPO_RE.search(cabeza)
            titulo = BLOQUE_TIEMPO_RE.sub("", cabeza).lstrip("#").strip()
            bloque = Bloque(titulo)
            if t:
                m1, s1, m2, s2 = map(int, t.groups())
                bloque.inicio, bloque.fin = m1 * 60 + s1, m2 * 60 + s2
            bloques.append(bloque)
            continue
        if ENCABEZADO_RE.match(cabeza) or cabeza.startswith("."):
            m = NUM_ESCENA_RE.search(cabeza)
            numero = int(m.group(1)) if m else len(escenas) + 1
            encabezado = NUM_ESCENA_RE.sub("", cabeza).lstrip(".").strip()
            escena = Escena(numero, encabezado, [], bloque)
            escenas.append(escena)
            contador = 0
            for resto in p[1:]:
                escena.elementos.append(Accion(resto))
            continue
        if all(NOTA_RE.match(l) for l in p):
            for l in p:
                escena_actual().elementos.append(_nota(NOTA_RE.match(l).group(1)))
            continue
        if len(p) > 1 and _es_personaje(cabeza):
            vo = bool(re.search(r"\(V\.O\.\)", cabeza, re.IGNORECASE))
            nombre = EXTENSION_RE.sub("", cabeza).strip()
            acotaciones, partes = [], []
            for l in p[1:]:
                if l.startswith("(") and l.endswith(")"):
                    acotaciones.append(l[1:-1].strip())
                else:
                    acotaciones.extend(a.strip() for a in PAREN_INTERNO_RE.findall(l))
                    partes.append(PAREN_INTERNO_RE.sub(" ", l).strip())
            texto_linea = re.sub(r"\s+", " ", " ".join(partes)).strip()
            esc = escena_actual()
            contador += 1
            lid = f"ep{numero_episodio:02d}_e{esc.numero:02d}_l{contador:03d}_{id_nombre(nombre)}"
            senas = any("señas" in a.lower() for a in acotaciones)
            esc.elementos.append(Linea(nombre, texto_linea, acotaciones, vo, senas, lid))
            continue
        escena_actual().elementos.append(Accion(" ".join(p).removeprefix("!")))

    titulo = meta.get("title", "Sin título")
    return Episodio(titulo, numero_episodio, escenas, bloques, meta)
