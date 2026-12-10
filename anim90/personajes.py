"""Repositorio de personajes: cada personaje es un archivo YAML con su aspecto fijo."""
from __future__ import annotations

from dataclasses import dataclass, field

PALETA_DEFECTO = {
    "piel": "#3a2d52", "sombra_piel": "#241b36", "pelo": "#f2eef8", "sombra_pelo": "#b8aecb",
    "ojos": "#ff3434", "ropa": "#1f1c27", "ropa2": "#34303f", "capa": "#16131c",
    "detalle": "#8a3fd1", "metal": "#7d8aa3", "contorno": "#0b0910",
}


@dataclass
class Personaje:
    id: str
    nombre: str
    alias: list[str] = field(default_factory=list)
    cuerpo: str = "normal"          # bebe|delgado|normal|musculoso|imponente
    sexo: str = "m"                 # m|f
    altura: float = 1.0
    paleta: dict = field(default_factory=dict)
    pelo: str = "largo"             # largo|trenzado|corto|despeinado|capucha
    ropa: str = "armadura"          # armadura|tunica|tunica_embarazada|harapos|capa_noble|panales
    armas: list[str] = field(default_factory=list)
    rasgos: list[str] = field(default_factory=list)
    pose_defecto: str = "de_pie"
    voz: str | None = None
    descripcion: str = ""

    def __post_init__(self):
        self.paleta = {**PALETA_DEFECTO, **(self.paleta or {})}
        self.alias = [a.upper() for a in self.alias]

    @classmethod
    def desde_dict(cls, d: dict) -> "Personaje":
        campos = {k: v for k, v in d.items() if k in cls.__dataclass_fields__}
        return cls(**campos)

    @classmethod
    def generico(cls, nombre_guion: str) -> "Personaje":
        from .guion import id_nombre
        return cls(id=id_nombre(nombre_guion).lower(), nombre=nombre_guion.title(), alias=[nombre_guion])
