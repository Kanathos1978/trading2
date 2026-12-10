"""Repositorio de escenarios (fondos procedurales definidos en YAML)."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Escenario:
    id: str
    tipo: str = "caverna"           # caverna|ciudad|interior|callejon|balcon
    coincide: list[str] = field(default_factory=list)
    paleta: dict = field(default_factory=dict)
    props: list[str] = field(default_factory=list)
    ambiente: str = "caverna"       # sonido ambiente procedural
    efecto: str | None = None       # p. ej. infravision
    semilla: int = 1
    imagen: str | None = None       # fondo pintado opcional (PNG)

    def __post_init__(self):
        self.coincide = [c.upper() for c in self.coincide]

    @classmethod
    def desde_dict(cls, d: dict) -> "Escenario":
        return cls(**{k: v for k, v in d.items() if k in cls.__dataclass_fields__})


CAVERNA_DEFECTO = Escenario(id="caverna", tipo="caverna")
