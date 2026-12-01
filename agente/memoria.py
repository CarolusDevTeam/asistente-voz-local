"""Memoria entre conversaciones, en local.

Al colgar, el LLM saca de lo que ha dicho la persona los datos que merece la pena
recordar (cómo se llama, qué prefiere, qué le pasa, qué quedó pendiente). Se
guardan en /datos/memoria/<usuario>--<personalidad>.json y en la siguiente
conversación se le pasan al agente.

Los modelos pequeños se inventan recuerdos ("soy Juan y prefiero..." de alguien
que no dijo nada de eso). Por eso:
  - el modelo solo ve lo que dijo la PERSONA, no lo que contestó el asistente;
  - cada dato tiene que venir con la frase exacta de la persona que lo demuestra,
    y el código comprueba que esa frase se dijo de verdad. Si no, se descarta.

Cada navegador tiene su propio identificador de usuario (se genera la primera
vez y se guarda en el propio navegador). Desde la web se puede ver y borrar.
"""
from __future__ import annotations

import json
import logging
import os
import re
import time
import unicodedata
from pathlib import Path

import aiohttp

log = logging.getLogger("agente.memoria")

CARPETA = Path(os.getenv("MEMORIA", "/datos/memoria"))
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://ollama:11434")
LLM_MODELO = os.getenv("LLM_MODELO", "qwen2.5:1.5b")
USUARIO_VALIDO = re.compile(r"^u-[a-z0-9]{6,32}$")
MAX_DATOS = int(os.getenv("MEMORIA_MAX_DATOS", "15"))

PEDIR_DATOS = """Esto es lo que ha dicho una persona hablando con un asistente de voz:

{dicho}

Saca SOLO datos sobre la propia persona que sirvan en futuras conversaciones: cómo se llama, qué le gusta \
o prefiere, a qué se dedica, qué le pasa, qué quedó pendiente. No apuntes preguntas sueltas ni información \
general. Para cada dato, copia en "cita" las palabras EXACTAS de la persona que lo demuestran. \
Escribe "dato" en tercera persona, corto. Si no hay ningún dato personal, devuelve una lista vacía."""

ESQUEMA = {"type": "object", "required": ["datos"], "properties": {"datos": {"type": "array", "items": {
    "type": "object", "required": ["dato", "cita"],
    "properties": {"dato": {"type": "string"}, "cita": {"type": "string"}}}}}}


def normal(t: str) -> str:
    t = "".join(c for c in unicodedata.normalize("NFD", t.lower()) if unicodedata.category(c) != "Mn")
    return " ".join(re.sub(r"[^\w\s]", " ", t).split())


def citado(cita: str, dicho: str) -> bool:
    """¿La cita está de verdad en lo que dijo la persona? (sin tildes ni signos, y con al menos 2 palabras)"""
    c = normal(cita)
    return len(c.split()) >= 2 and c in normal(dicho)


def _ruta(usuario: str, personalidad: str) -> Path | None:
    if not USUARIO_VALIDO.match(usuario or ""):
        return None
    return CARPETA / f"{usuario}--{personalidad}.json"


def _datos(usuario: str, personalidad: str) -> list[dict]:
    ruta = _ruta(usuario, personalidad)
    if ruta and ruta.exists():
        return json.loads(ruta.read_text()).get("datos", [])
    return []


def leer(usuario: str, personalidad: str) -> str:
    """Lo que recuerda, como texto (una línea por dato)."""
    return "\n".join(f"- {d['dato']}" for d in _datos(usuario, personalidad))


def borrar(usuario: str, personalidad: str) -> bool:
    ruta = _ruta(usuario, personalidad)
    if ruta and ruta.exists():
        ruta.unlink()
        return True
    return False


def juntar(antes: list[dict], nuevos: list[dict]) -> list[dict]:
    """Añade los nuevos sin repetir; si hay demasiados, se olvidan los más antiguos.
    ponytail: no detecta contradicciones ("ya no vivo en Madrid"): se quedan los dos datos."""
    vistos, todos = set(), []
    for d in reversed(antes + nuevos):   # de más nuevo a más viejo
        k = normal(d["dato"])
        if k not in vistos:
            vistos.add(k)
            todos.append(d)
    return list(reversed(todos[:MAX_DATOS]))


async def extraer(dicho: str) -> list[dict]:
    """Pide los datos al LLM y se queda solo con los que tienen una cita real."""
    async with aiohttp.ClientSession() as s:
        async with s.post(f"{OLLAMA_URL}/api/chat", timeout=aiohttp.ClientTimeout(total=80), json={
            "model": LLM_MODELO, "stream": False, "format": ESQUEMA,
            "options": {"temperature": 0, "num_predict": 300},
            "messages": [{"role": "user", "content": PEDIR_DATOS.format(dicho=dicho)}],
        }) as r:
            r.raise_for_status()
            respuesta = json.loads((await r.json())["message"]["content"])
    validos = []
    for d in respuesta.get("datos", []):
        dato, cita = str(d.get("dato", "")).strip(), str(d.get("cita", "")).strip()
        if dato and citado(cita, dicho):
            validos.append({"dato": dato, "cita": cita, "fecha": time.strftime("%Y-%m-%d")})
        else:
            log.info("Descarto un recuerdo sin cita real: %r (cita %r)", dato, cita)
    return validos


async def actualizar(usuario: str, personalidad: str, charla: list[tuple[str, str]]) -> str:
    """Saca lo nuevo de la conversación, lo junta con lo que ya sabía y lo guarda."""
    ruta = _ruta(usuario, personalidad)
    dicho = "\n".join(t for quien, t in charla if quien == "persona" and t.strip())
    if not ruta or not dicho:
        return leer(usuario, personalidad)
    nuevos = await extraer(dicho)
    if not nuevos:
        log.info("Nada nuevo que recordar de %s/%s", usuario, personalidad)
        return leer(usuario, personalidad)
    datos = juntar(_datos(usuario, personalidad), nuevos)
    CARPETA.mkdir(parents=True, exist_ok=True)
    tmp = ruta.with_suffix(".tmp")
    tmp.write_text(json.dumps({"datos": datos, "actualizado": time.strftime("%Y-%m-%d %H:%M")}, ensure_ascii=False))
    tmp.replace(ruta)
    log.info("Memoria de %s/%s: %s", usuario, personalidad, "; ".join(d["dato"] for d in nuevos))
    return leer(usuario, personalidad)


if __name__ == "__main__":   # comprobación del filtro de citas y de juntar
    dicho = "Hola, me llamo Ramiro y mi tarta favorita es la de queso."
    assert citado("me llamo Ramiro", dicho)
    assert citado("Mi tarta favorita es la de queso", dicho)
    assert not citado("soy Juan", dicho)                # inventado
    assert not citado("Ramiro", dicho)                  # una sola palabra no prueba nada
    a = [{"dato": "Se llama Ramiro"}, {"dato": "Le gusta la tarta de queso"}]
    j = juntar(a, [{"dato": "se llama Ramiro"}, {"dato": "Tiene un perro"}])
    assert [d["dato"] for d in j] == ["Le gusta la tarta de queso", "se llama Ramiro", "Tiene un perro"], j
    assert len(juntar([{"dato": f"d{i}"} for i in range(30)], [])) == MAX_DATOS
    print("memoria ok")
