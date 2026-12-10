"""Mezcla de audio: voces en su sitio + ambiente procedural por escena + cortinilla del título."""
from __future__ import annotations

import wave
from pathlib import Path

import numpy as np

TASA = 48000
DESFASE_VOZ = 0.12          # la voz entra un poco después del corte


def leer_wav(ruta: Path) -> np.ndarray:
    with wave.open(str(ruta), "rb") as w:
        datos = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
        if w.getnchannels() > 1:
            datos = datos.reshape(-1, w.getnchannels()).mean(axis=1)
        if w.getframerate() != TASA:
            n = int(len(datos) * TASA / w.getframerate())
            datos = np.interp(np.linspace(0, len(datos) - 1, n), np.arange(len(datos)), datos).astype(np.float32)
    return datos


def escribir_wav(ruta: Path, datos: np.ndarray):
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(ruta), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(TASA)
        w.writeframes((np.clip(datos, -1, 1) * 32767).astype(np.int16).tobytes())


def envolvente(ruta: Path, fps: int) -> np.ndarray:
    """Nivel de boca (0-3) por fotograma de dibujo, a partir del volumen de la voz."""
    d = leer_wav(ruta)
    paso = TASA // fps
    n = max(1, len(d) // paso)
    rms = np.sqrt(np.mean(d[: n * paso].reshape(n, paso) ** 2, axis=1)) if len(d) >= paso else np.zeros(1)
    ref = np.percentile(rms, 95) if rms.max() > 0 else 1.0
    nivel = rms / (ref + 1e-9)
    return np.digitize(nivel, [0.15, 0.4, 0.7]).astype(np.int8)


# --------------------------------------------------------------------------- ambientes
def _marron(n, rng):
    b = np.cumsum(rng.standard_normal(n).astype(np.float32))
    b -= np.convolve(b, np.ones(2400, np.float32) / 2400, mode="same")
    return b / (np.abs(b).max() + 1e-9)


def _goteo(n, rng, cada=2.5):
    out = np.zeros(n, np.float32)
    t = np.arange(int(0.09 * TASA)) / TASA
    pos = 0
    while True:
        pos += int(rng.uniform(0.4, 2.0) * cada * TASA)
        if pos >= n:
            break
        f = rng.uniform(1100, 2300)
        gota = np.sin(2 * np.pi * (f * t - 3000 * t ** 2)) * np.exp(-t * 55) * rng.uniform(0.08, 0.2)
        for retardo, g in ((0, 1.0), (0.23, 0.35), (0.51, 0.15)):
            i = pos + int(retardo * TASA)
            j = min(n, i + len(gota))
            if i < n:
                out[i:j] += gota[: j - i] * g
    return out


def _dron(n, frecs, nivel, lfo=0.07):
    t = np.arange(n, dtype=np.float32) / TASA
    s = sum(np.sin(2 * np.pi * f * t) for f in frecs) / len(frecs)
    return s * nivel * (0.7 + 0.3 * np.sin(2 * np.pi * lfo * t))


def _crepitar(n, rng, nivel=0.04):
    out = np.zeros(n, np.float32)
    idx = rng.integers(0, n, size=max(1, n // 6000))
    out[idx] = rng.uniform(-1, 1, size=len(idx)) * nivel
    return np.convolve(out, np.exp(-np.arange(200) / 30), mode="same").astype(np.float32)


def ambiente(tipo: str, segundos: float, semilla: int = 0) -> np.ndarray:
    n = int(segundos * TASA)
    rng = np.random.default_rng(semilla)
    if n <= 0:
        return np.zeros(0, np.float32)
    if tipo in ("caverna", "goteo"):
        s = _marron(n, rng) * 0.05 + _goteo(n, rng) + _dron(n, (41, 61.5), 0.02)
    elif tipo in ("ciudad", "balcon"):
        s = _marron(n, rng) * 0.04 + _dron(n, (55, 82.4, 110), 0.035) + _goteo(n, rng, 5) * 0.5
    elif tipo in ("interior", "velas"):
        s = _marron(n, rng) * 0.025 + _crepitar(n, rng) + _dron(n, (49, 73.4), 0.015)
    elif tipo == "callejon":
        viento = _marron(n, rng) * (0.5 + 0.5 * np.sin(np.arange(n) / TASA * 0.6))
        s = viento * 0.06 + _dron(n, (65.4, 98), 0.015)
    elif tipo == "titulo":
        t = np.arange(n, dtype=np.float32) / TASA
        acorde = (110, 130.81, 164.81, 220, 261.63)
        s = sum(sum(np.sin(2 * np.pi * f * k * t) / k for k in (1, 2, 3)) for f in acorde) / 12
        env = np.minimum(1, t / 1.2) * np.minimum(1, (segundos - t) / 0.8).clip(0)
        s = s * env * 0.35
    else:
        s = np.zeros(n, np.float32)
    return s.astype(np.float32)


def mezclar(planos, escenarios: dict, total: float, destino: Path) -> Path:
    n = int(total * TASA) + TASA
    pista = np.zeros(n, np.float32)
    # ambientes por tramos de escena (con fundido de 0,3 s)
    tramos = []
    for p in planos:
        clave = "titulo" if p.tipo == "titulo" else (escenarios.get(p.escenario_id).ambiente
                                                     if escenarios.get(p.escenario_id) else "caverna")
        num = p.escena.numero if p.escena else -1
        if tramos and tramos[-1][0] == num:
            tramos[-1][3] = p.inicio + p.dur
        else:
            tramos.append([num, clave, p.inicio, p.inicio + p.dur])
    fundido = int(0.3 * TASA)
    for num, clave, a, b in tramos:
        s = ambiente(clave, b - a, semilla=num + 7)
        if len(s) > 2 * fundido:
            rampa = np.linspace(0, 1, fundido, dtype=np.float32)
            s[:fundido] *= rampa
            s[-fundido:] *= rampa[::-1]
        i = int(a * TASA)
        pista[i:i + len(s)] += s[: max(0, n - i)]
    # voces
    for p in planos:
        if p.audio is not None and Path(p.audio).exists():
            v = leer_wav(Path(p.audio))
            i = int((p.inicio + DESFASE_VOZ) * TASA)
            j = min(n, i + len(v))
            pista[i:j] += v[: j - i]
    escribir_wav(destino, pista[: int(total * TASA)])
    return destino
