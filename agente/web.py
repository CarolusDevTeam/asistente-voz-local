"""La web: la página, los pases para entrar en una sala, y la gestión de
documentos y memoria de cada personalidad.

ponytail: no hay usuarios ni contraseñas. Está pensada para escuchar solo en
localhost (ESCUCHAR_EN=127.0.0.1): quien llega a la web puede subir y borrar
documentos. Si la abres a una red, ponle delante un proxy con autenticación.
"""
import os
import re
import secrets
from pathlib import Path

from aiohttp import web
from livekit import api

import memoria
import personalidades
from documentos import EXTENSIONES, archivos, indexar

CLAVE = os.environ["LIVEKIT_API_KEY"]
SECRETO = os.environ["LIVEKIT_API_SECRET"]
PUERTO_LIVEKIT = os.getenv("LK_PUERTO", "7880")
# Si la web se publica detrás de HTTPS, la URL de LiveKit también tiene que ser wss://
URL_PUBLICA = os.getenv("LIVEKIT_URL_PUBLICA", "")
MAX_MB = int(os.getenv("MAX_MB_DOCUMENTO", "25"))
AQUI = Path(__file__).parent


def _perfil(req: web.Request) -> personalidades.Personalidad:
    p = personalidades.una(req.match_info.get("p") or req.query.get("personalidad", ""))
    if not p:
        raise web.HTTPNotFound(text="Esa personalidad no existe")
    return p


def _usuario(req: web.Request) -> str:
    u = req.query.get("usuario", "")
    if not memoria.USUARIO_VALIDO.match(u):
        raise web.HTTPBadRequest(text="usuario no válido")
    return u


def _nombre_seguro(nombre: str) -> str:
    """Solo el nombre (sin rutas) y sin caracteres raros, con una extensión permitida."""
    nombre = re.sub(r"[^\w .()-]", "_", Path(nombre or "").name).strip(" .")
    if not nombre or Path(nombre).suffix.lower() not in EXTENSIONES:
        raise web.HTTPBadRequest(text=f"Solo se admiten {', '.join(EXTENSIONES)}")
    return nombre[:120]


async def pase(req: web.Request) -> web.Response:
    perfil, usuario = _perfil(req), _usuario(req)
    sala = f"{perfil.id}--{secrets.token_hex(4)}"
    token = (api.AccessToken(CLAVE, SECRETO).with_identity(usuario).with_name("Tú")
             .with_grants(api.VideoGrants(room_join=True, room=sala)).to_jwt())
    esquema = "wss" if req.headers.get("X-Forwarded-Proto", req.scheme) == "https" else "ws"
    url = URL_PUBLICA or f"{esquema}://{req.url.host}:{PUERTO_LIVEKIT}"
    return web.json_response({"url": url, "token": token})


async def lista_personalidades(_req: web.Request) -> web.Response:
    return web.json_response([p.publica() for p in personalidades.todas()])


async def lista_documentos(req: web.Request) -> web.Response:
    perfil = _perfil(req)
    return web.json_response([{"nombre": r.name, "kb": round(r.stat().st_size / 1024)}
                              for r in archivos(perfil.carpeta_documentos)])


async def subir_documento(req: web.Request) -> web.Response:
    perfil = _perfil(req)
    if not perfil.con_documentos:
        raise web.HTTPBadRequest(text="Esta personalidad no usa documentos")
    lector = await req.multipart()
    campo = await lector.next()
    if campo is None or campo.name != "archivo":
        raise web.HTTPBadRequest(text="Falta el archivo")
    nombre = _nombre_seguro(campo.filename)
    perfil.carpeta_documentos.mkdir(parents=True, exist_ok=True)
    destino = perfil.carpeta_documentos / nombre
    tmp = destino.with_name(f".subiendo-{secrets.token_hex(4)}")
    tam = 0
    with tmp.open("wb") as f:
        while trozo := await campo.read_chunk():
            tam += len(trozo)
            if tam > MAX_MB * 1024 * 1024:
                f.close(); tmp.unlink()
                raise web.HTTPRequestEntityTooLarge(max_size=MAX_MB * 1024 * 1024, actual_size=tam)
            f.write(trozo)
    tmp.replace(destino)
    # Se indexa ya, para que esté listo en cuanto se pregunte (el agente usaría la misma caché)
    try:
        indice = await indexar(destino)
    except Exception as e:
        destino.unlink(missing_ok=True)
        raise web.HTTPUnprocessableEntity(text=f"No he podido leer el documento: {e}")
    if not indice["trozos"]:
        destino.unlink(missing_ok=True)
        raise web.HTTPUnprocessableEntity(text="El documento no tiene texto (¿es un PDF escaneado?)")
    return web.json_response({"nombre": nombre, "trozos": len(indice["trozos"])})


async def borrar_documento(req: web.Request) -> web.Response:
    perfil = _perfil(req)
    ruta = perfil.carpeta_documentos / _nombre_seguro(req.match_info["nombre"])
    if not ruta.is_file():
        raise web.HTTPNotFound()
    ruta.unlink()
    return web.json_response({"borrado": ruta.name})


async def ver_memoria(req: web.Request) -> web.Response:
    return web.json_response({"resumen": memoria.leer(_usuario(req), _perfil(req).id)})


async def borrar_memoria(req: web.Request) -> web.Response:
    return web.json_response({"borrada": memoria.borrar(_usuario(req), _perfil(req).id)})


app = web.Application(client_max_size=(MAX_MB + 1) * 1024 * 1024)
app.router.add_get("/", lambda _: web.FileResponse(AQUI / "web" / "index.html"))
app.router.add_static("/estatico", "/app/estatico")
app.router.add_get("/pase", pase)
app.router.add_get("/personalidades", lista_personalidades)
app.router.add_get("/personalidades/{p}/documentos", lista_documentos)
app.router.add_post("/personalidades/{p}/documentos", subir_documento)
app.router.add_delete("/personalidades/{p}/documentos/{nombre}", borrar_documento)
app.router.add_get("/personalidades/{p}/memoria", ver_memoria)
app.router.add_delete("/personalidades/{p}/memoria", borrar_memoria)

if __name__ == "__main__":
    web.run_app(app, port=int(os.getenv("WEB_PUERTO", "8088")))
