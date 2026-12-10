"""Carga un proyecto de serie: configuración + repositorios."""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from .escenarios import CAVERNA_DEFECTO, Escenario
from .personajes import Personaje

log = logging.getLogger("anim90")

CONFIG_DEFECTO = {
    "titulo": "Sin título",
    "resolucion": [1920, 1080],
    "fps_dibujo": 12,
    "fps_salida": 24,
    "formato": "16:9",
    "estilo": {"grano": 0.05, "vhs": True, "vineta": 0.35},
}


def _leer_dir(d: Path) -> list[dict]:
    if not d.is_dir():
        return []
    return [yaml.safe_load(f.read_text(encoding="utf-8")) or {} for f in sorted(d.glob("*.yaml"))]


@dataclass
class Proyecto:
    raiz: Path
    config: dict
    personajes: dict[str, Personaje] = field(default_factory=dict)
    escenarios: dict[str, Escenario] = field(default_factory=dict)
    voces: dict = field(default_factory=dict)

    @classmethod
    def cargar(cls, raiz) -> "Proyecto":
        raiz = Path(raiz).resolve()
        cfg_path = raiz / "proyecto.yaml"
        cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8")) if cfg_path.exists() else {}
        config = {**CONFIG_DEFECTO, **(cfg or {})}
        config["estilo"] = {**CONFIG_DEFECTO["estilo"], **config.get("estilo", {})}
        pers = {d["id"]: Personaje.desde_dict(d) for d in _leer_dir(raiz / "personajes")}
        escs = {d["id"]: Escenario.desde_dict(d) for d in _leer_dir(raiz / "escenarios")}
        from .voces import PerfilVoz  # import tardío: voces depende de proyecto
        voces = {d["id"]: PerfilVoz.desde_dict(d) for d in _leer_dir(raiz / "voces")}
        return cls(raiz, config, pers, escs, voces)

    def personaje_por_nombre(self, nombre: str) -> Personaje:
        clave = nombre.strip().upper()
        for p in self.personajes.values():
            if clave == p.id.upper() or clave in p.alias:
                return p
        log.warning("Personaje sin ficha en personajes/: %s (se usa uno genérico)", clave)
        p = Personaje.generico(clave)
        self.personajes[p.id] = p
        return p

    def escenario_para(self, encabezado: str) -> Escenario:
        enc = encabezado.upper()
        mejor, largo = None, 0
        for e in self.escenarios.values():
            for c in e.coincide:
                if c in enc and len(c) > largo:
                    mejor, largo = e, len(c)
        if mejor is None:
            log.warning("Sin escenario para '%s': se usa la caverna por defecto", encabezado)
            return CAVERNA_DEFECTO
        return mejor
