import asyncio
import json
import websockets
from anim90.voicemod import VoicemodCliente


def test_registra_cliente_y_carga_voz():
    recibidos = []

    async def manejador(ws):
        async for msg in ws:
            d = json.loads(msg)
            recibidos.append(d)
            resp = {"id": d["id"], "actionType": d["action"], "actionObject": {}}
            if d["action"] == "getVoices":
                resp["actionObject"] = {"voices": [{"id": "nv-demon", "friendlyName": "Demon"}]}
            await ws.send(json.dumps(resp))

    async def prueba():
        async with websockets.serve(manejador, "127.0.0.1", 0) as srv:
            puerto = srv.sockets[0].getsockname()[1]
            c = VoicemodCliente("CLAVE", puertos=(1, puerto))
            await c.conectar()
            voces = await c.voces()
            await c.cargar_voz("nv-demon")
            await c.cerrar()
            return voces

    voces = asyncio.run(prueba())
    assert recibidos[0]["action"] == "registerClient"
    assert recibidos[0]["payload"]["clientKey"] == "CLAVE"
    assert voces == [{"id": "nv-demon", "friendlyName": "Demon"}]
    assert recibidos[-1]["action"] == "loadVoice" and recibidos[-1]["payload"]["voiceID"] == "nv-demon"


def _servidor_registro(respuestas):
    async def manejador(ws):
        async for msg in ws:
            d = json.loads(msg)
            if d["action"] == "registerClient":
                for r in respuestas:
                    await ws.send(json.dumps(r))
    return manejador


def _conectar(manejador):
    async def prueba():
        async with websockets.serve(manejador, "127.0.0.1", 0) as srv:
            c = VoicemodCliente("CLAVE", puertos=(srv.sockets[0].getsockname()[1],))
            try:
                await c.conectar()
                return "ok"
            finally:
                await c.cerrar()
    return asyncio.run(prueba())


def test_registro_espera_aprobacion_pendiente():
    respuestas = [{"msg": "Pending authentication"},
                  {"action": "registerClient", "id": "x", "payload": {"status": {"code": 200}}}]
    assert _conectar(_servidor_registro(respuestas)) == "ok"


def test_registro_rechazado_da_error_claro():
    import pytest
    respuestas = [{"action": "registerClient", "id": "x", "payload": {"status": {"code": 401, "description": "bad key"}}}]
    with pytest.raises(ConnectionError, match="clave"):
        _conectar(_servidor_registro(respuestas))
