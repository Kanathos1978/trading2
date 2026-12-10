"""Postproceso de imagen estilo emisión de los 90: grano, viñeta, VHS e infravisión."""
from __future__ import annotations

import numpy as np


class PostProceso:
    def __init__(self, ancho: int, alto: int, grano: float = 0.05, vhs: bool = True, vineta: float = 0.35,
                 semilla: int = 90):
        self.vhs = vhs
        rng = np.random.default_rng(semilla)
        amp = int(255 * grano)
        # grano a media resolución: más parecido a película y mucho más fácil de comprimir
        self.ruido = [np.repeat(np.repeat(rng.integers(-amp, amp + 1, (alto // 2 + 1, ancho // 2 + 1, 1),
                                                       dtype=np.int16), 2, axis=0), 2, axis=1)[:alto, :ancho]
                      for _ in range(4)] if amp else None
        yy, xx = np.mgrid[0:alto, 0:ancho].astype(np.float32)
        d = ((xx / ancho - 0.5) ** 2 + (yy / alto - 0.5) ** 2) * 2.2
        mascara = 1.0 - vineta * np.clip(d, 0, 1) ** 1.5
        if vhs:
            mascara[1::2] *= 0.93          # líneas de barrido
        self.mascara = (mascara * 256).astype(np.uint16)[..., None]

    def aplicar(self, buf: np.ndarray, frame: int) -> np.ndarray:
        rgb = buf[..., :3].astype(np.uint16) * self.mascara >> 8
        rgb = rgb.astype(np.int16)
        if self.ruido is not None:
            rgb += self.ruido[frame % len(self.ruido)]
        if self.vhs:
            rgb[..., 2] = np.roll(rgb[..., 2], 3, axis=1)   # sangrado del rojo (BGRA)
            rgb[..., 0] = np.roll(rgb[..., 0], -2, axis=1)  # y del azul
        out = buf.copy()
        out[..., :3] = np.clip(rgb, 0, 255).astype(np.uint8)
        out[..., 3] = 255
        return out


def _lut(paradas):
    xs = np.array([p[0] for p in paradas], np.float32)
    cols = np.array([p[1] for p in paradas], np.float32)
    v = np.arange(256, dtype=np.float32)
    return np.stack([np.interp(v, xs, cols[:, c]) for c in range(3)], axis=1).astype(np.uint8)


# Colores en orden RGB; el buffer de cairo es BGRA
LUT_FRIO = _lut([(0, (10, 10, 40)), (90, (40, 50, 110)), (200, (90, 100, 150)), (255, (150, 160, 190))])
LUT_CALOR = _lut([(0, (180, 20, 40)), (90, (255, 90, 0)), (170, (255, 210, 0)), (255, (255, 255, 220))])


def infravision(buf: np.ndarray, mascara_vivos: np.ndarray | None = None) -> np.ndarray:
    """Visión térmica: fondo frío, seres vivos (mascara_vivos>0) calientes."""
    lum = (0.299 * buf[..., 2] + 0.587 * buf[..., 1] + 0.114 * buf[..., 0]).astype(np.uint8)
    frio = LUT_FRIO[lum]
    if mascara_vivos is not None:
        calor = LUT_CALOR[np.clip(255 - lum.astype(np.int16) // 2, 0, 255).astype(np.uint8)]
        a = (mascara_vivos.astype(np.float32) / 255)[..., None]
        color = (frio * (1 - a) + calor * a).astype(np.uint8)
    else:
        color = frio
    buf[..., 0], buf[..., 1], buf[..., 2] = color[..., 2], color[..., 1], color[..., 0]
    return buf
