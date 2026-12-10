"""Repositorio de voces (se completa en la tarea de voces)."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class PerfilVoz:
    id: str
    voicemod_voz: str | None = None
    espeak: dict = field(default_factory=dict)
    filtros: dict = field(default_factory=dict)

    @classmethod
    def desde_dict(cls, d: dict) -> "PerfilVoz":
        return cls(**{k: v for k, v in d.items() if k in cls.__dataclass_fields__})
