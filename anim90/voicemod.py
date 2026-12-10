"""Integración con Voicemod (Control API por WebSocket local) y atril de grabación.

Voicemod debe estar abierto en el PC (Windows) y hace falta una clave de desarrollador
(clientKey) de su Control API. Los nombres de acciones y los puertos son configurables en
proyecto.yaml (sección `voicemod`) por si cambian entre versiones de Voicemod.

El atril y el procesado necesitan `sounddevice` y `soundfile` (pip install sounddevice soundfile)
y solo se usan en el PC del usuario.
"""
from __future__ import annotations

import asyncio
import json
import os
import uuid
from pathlib import Path

PUERTOS = (59129, 20000, 39273, 42152, 43782, 46667, 35679, 37170, 38501, 33952, 30546)
ACCIONES = {"registrar": "registerClient", "voces": "getVoices", "cargar": "loadVoice"}


class VoicemodCliente:
    def __init__(self, clave: str, puertos=PUERTOS, host: str = "127.0.0.1", acciones: dict | None = None,
                 espera: float = 5.0):
        self.clave, self.puertos, self.host = clave, tuple(puertos), host
        self.acciones = {**ACCIONES, **(acciones or {})}
        self.espera = espera
        self.ws = None

    async def conectar(self):
        import websockets
        ultimo_error = None
        for puerto in self.puertos:
            try:
                self.ws = await asyncio.wait_for(
                    websockets.connect(f"ws://{self.host}:{puerto}/v1"), timeout=1.5)
                break
            except (OSError, asyncio.TimeoutError, Exception) as e:  # noqa: BLE001
                ultimo_error = e
        if self.ws is None:
            raise ConnectionError(f"No encuentro Voicemod en {self.host} (¿está abierto?): {ultimo_error}")
        r = await self._pedir(self.acciones["registrar"], {"clientKey": self.clave}, espera=max(self.espera, 60))
        estado = (r.get("payload") or {}).get("status") or {}
        if "code" in estado and int(estado["code"]) != 200:
            await self.cerrar()
            raise ConnectionError(f"Voicemod rechazó la clave de la Control API ({estado.get('description', estado['code'])})")
        return self

    async def _pedir(self, accion: str, payload: dict | None = None, espera: float | None = None) -> dict:
        mid = str(uuid.uuid4())
        await self.ws.send(json.dumps({"action": accion, "id": mid, "payload": payload or {}}))
        reloj = asyncio.get_running_loop()
        fin = reloj.time() + (espera or self.espera)
        while True:
            restante = fin - reloj.time()
            if restante <= 0:
                return {}
            try:
                msg = json.loads(await asyncio.wait_for(self.ws.recv(), timeout=restante))
            except asyncio.TimeoutError:
                return {}
            if str(msg.get("msg", "")).lower() == "pending authentication":
                print("Voicemod pide aprobar esta conexión: acéptala en la ventana de Voicemod…")
                continue
            if (msg.get("id") == mid or msg.get("actionID") == mid or msg.get("actionType") == accion
                    or msg.get("action") == accion):
                return msg

    async def voces(self) -> list[dict]:
        r = await self._pedir(self.acciones["voces"])
        obj = r.get("actionObject") or r.get("payload") or {}
        return obj.get("voices", [])

    async def cargar_voz(self, voz_id: str):
        return await self._pedir(self.acciones["cargar"], {"voiceID": voz_id})

    async def cerrar(self):
        if self.ws is not None:
            await self.ws.close()


def cliente_desde_config(config: dict) -> VoicemodCliente:
    vm = config.get("voicemod", {})
    clave = vm.get("clave") or os.environ.get("VOICEMOD_CLAVE", "")
    if not clave:
        raise SystemExit("Falta la clave de Voicemod: añade voicemod.clave en proyecto.yaml "
                         "(o la variable de entorno VOICEMOD_CLAVE)")
    return VoicemodCliente(clave, vm.get("puertos", PUERTOS), vm.get("host", "127.0.0.1"), vm.get("acciones"))


def _grabar_hasta_enter(dispositivo, tasa=48000):  # pragma: no cover - requiere hardware
    import numpy as np
    import sounddevice as sd
    bloques = []
    with sd.InputStream(samplerate=tasa, channels=1, device=dispositivo, dtype="float32",
                        callback=lambda d, *_: bloques.append(d.copy())):
        input()
    return np.concatenate(bloques) if bloques else np.zeros((1, 1), "float32")


def atril(proyecto, episodio, personaje: str | None = None, dispositivo=None):  # pragma: no cover
    """Lee cada línea en pantalla, carga la voz de Voicemod del personaje y graba su salida."""
    import soundfile as sf
    from .guion import Linea
    from .voces import perfil_de
    cliente = cliente_desde_config(proyecto.config)

    async def bucle():
        await cliente.conectar()
        for esc in episodio.escenas:
            for el in esc.elementos:
                if not isinstance(el, Linea) or el.senas:
                    continue
                if personaje and personaje.upper() != el.personaje.upper():
                    continue
                perfil = perfil_de(proyecto, el.personaje)
                if perfil.voicemod_voz:
                    await cliente.cargar_voz(perfil.voicemod_voz)
                destino = Path(proyecto.raiz) / "voces_procesadas" / el.id.split("_")[0] / f"{el.id}.wav"
                print(f"\n=== {el.personaje} ({', '.join(el.acotaciones) or 'normal'}) — escena {esc.numero}")
                print(f"    «{el.texto}»")
                if input("    [Enter] grabar · [s] saltar: ").strip().lower() == "s":
                    continue
                print("    Grabando… pulsa Enter para parar")
                audio = await asyncio.to_thread(_grabar_hasta_enter, dispositivo)
                destino.parent.mkdir(parents=True, exist_ok=True)
                sf.write(destino, audio, 48000)
                print(f"    Guardado: {destino}")
        await cliente.cerrar()

    asyncio.run(bucle())


def procesar_grabaciones(proyecto, episodio, salida_dispositivo, entrada_dispositivo):  # pragma: no cover
    """Reproduce cada grabación cruda por un cable virtual hacia Voicemod y graba lo que devuelve."""
    import sounddevice as sd
    import soundfile as sf
    from .guion import Linea
    from .voces import perfil_de
    cliente = cliente_desde_config(proyecto.config)

    async def bucle():
        await cliente.conectar()
        for esc in episodio.escenas:
            for el in esc.elementos:
                if not isinstance(el, Linea) or el.senas:
                    continue
                ep = el.id.split("_")[0]
                cruda = Path(proyecto.raiz) / "grabaciones" / ep / f"{el.id}.wav"
                if not cruda.exists():
                    continue
                perfil = perfil_de(proyecto, el.personaje)
                if perfil.voicemod_voz:
                    await cliente.cargar_voz(perfil.voicemod_voz)
                    await asyncio.sleep(0.4)
                datos, tasa = sf.read(cruda, dtype="float32")
                grabado = sd.playrec(datos, tasa, channels=1, device=(entrada_dispositivo, salida_dispositivo))
                sd.wait()
                destino = Path(proyecto.raiz) / "voces_procesadas" / ep / f"{el.id}.wav"
                destino.parent.mkdir(parents=True, exist_ok=True)
                sf.write(destino, grabado, tasa)
                print(f"Procesada {el.id}")
        await cliente.cerrar()

    asyncio.run(bucle())
