"""Prueba de punta a punta, sin navegador, con voz de verdad.

Entra en salas como lo haría el navegador y le HABLA al agente (frases generadas
con Piper). Comprueba:
  1. Personalidad: cada una saluda con lo suyo.
  2. Recepcionista: entiende la pregunta, contesta con el documento, se oye, y
     manda a la página la fuente que ha usado.
  3. Subir un documento A MITAD de la conversación (por la API de la web) y que
     lo use en la siguiente pregunta, sin colgar.
  4. Interrupción: le pide algo largo, le corta, y atiende a la nueva pregunta.
  5. Memoria: le dice su nombre, cuelga, y en la siguiente llamada le saluda por él.

    docker compose --profile prueba run --rm prueba
"""
import asyncio
import json
import os
import secrets
import sys
import time
import unicodedata

import aiohttp
import numpy as np
from livekit import api, rtc
from piper import PiperVoice, SynthesisConfig

URL = os.environ["LIVEKIT_URL"]
WEB = os.getenv("WEB_URL", "http://web:8088")
HZ = 24000
TRAMA = HZ // 100   # 10 ms, como un micrófono
SILENCIO = np.zeros(TRAMA, dtype=np.int16)
_voz = PiperVoice.load("/modelos/piper/es_ES-sharvard-medium.onnx")
fallos: list[str] = []


def normal(t: str) -> str:
    t = "".join(c for c in unicodedata.normalize("NFD", t.lower()) if unicodedata.category(c) != "Mn")
    return " ".join(t.replace(",", " ").replace(".", " ").replace("¿", " ").replace("?", " ").split())


def comprobar(ok: bool, que: str, detalle: str = "") -> None:
    print(f"  {'✓' if ok else '✗'} {que}" + ("" if ok else f"  ← {detalle}"))
    if not ok:
        fallos.append(f"{que}: {detalle}")


def hablado(frase: str) -> np.ndarray:
    """La frase dicha con Piper (voz de hombre, para distinguirla de la del agente), a 24 kHz."""
    trozos = list(_voz.synthesize(frase, syn_config=SynthesisConfig(speaker_id=0)))
    r = rtc.AudioResampler(trozos[0].sample_rate, HZ, num_channels=1)
    pcm = b"".join(t.audio_int16_bytes for t in trozos)
    return np.frombuffer(b"".join(f.data.tobytes() for f in r.push(bytearray(pcm)) + r.flush()), dtype=np.int16)


async def esperar(cond, segundos: float, que: str) -> None:
    fin = time.monotonic() + segundos
    while not cond():
        if time.monotonic() > fin:
            raise TimeoutError(f"pasados {segundos:.0f} s sin {que}")
        await asyncio.sleep(0.05)


class Charla:
    """Una conversación: entra en la sala, habla y apunta lo que pasa."""

    def __init__(self, personalidad: str, usuario: str) -> None:
        self.personalidad, self.usuario = personalidad, usuario
        self.sala = rtc.Room()
        self.estados: list[str] = []
        self.oido: list[str] = []          # lo que el agente entendió de nosotros
        self.dicho: list[str] = []         # lo que dijo el agente
        self.fuentes: list[list[dict]] = []
        self.primer_sonido: float | None = None
        self._midiendo = False
        self.fuente_audio = rtc.AudioSource(HZ, 1)

        @self.sala.on("participant_attributes_changed")
        def _attrs(cambios, _p):
            if "lk.agent.state" in cambios:
                self.estados.append(cambios["lk.agent.state"])

        def _texto(lector, identidad):
            async def leer():
                t = await lector.read_all()
                if t.strip():
                    (self.oido if identidad == self.usuario else self.dicho).append(t)
                    print(f"    {'🧑' if identidad == self.usuario else '🤖'} {t}")
            asyncio.create_task(leer())
        self.sala.register_text_stream_handler("lk.transcription", _texto)

        def _fuentes(lector, _identidad):
            async def leer():
                self.fuentes.append(json.loads(await lector.read_all()))
            asyncio.create_task(leer())
        self.sala.register_text_stream_handler("fuentes", _fuentes)

        @self.sala.on("track_subscribed")
        def _pista(pista, _pub, _p):
            if pista.kind != rtc.TrackKind.KIND_AUDIO:
                return
            async def oir():
                async for ev in rtc.AudioStream(pista, sample_rate=HZ, num_channels=1):
                    if self._midiendo and self.primer_sonido is None:
                        x = np.frombuffer(ev.frame.data, dtype=np.int16).astype(np.float32) / 32768
                        if 20 * np.log10(np.sqrt(np.mean(x * x)) + 1e-9) > -40:
                            self.primer_sonido = time.monotonic()
            asyncio.create_task(oir())

    def paso(self, desde: int, *seq: str) -> bool:
        """¿Han pasado estos estados del agente, en este orden, desde la posición `desde`?"""
        i = 0
        for e in self.estados[desde:]:
            if i < len(seq) and e == seq[i]:
                i += 1
        return i == len(seq)

    async def entrar(self) -> str:
        sala = f"{self.personalidad}--prueba-{secrets.token_hex(3)}"
        token = (api.AccessToken(os.environ["LIVEKIT_API_KEY"], os.environ["LIVEKIT_API_SECRET"])
                 .with_identity(self.usuario).with_grants(api.VideoGrants(room_join=True, room=sala)).to_jwt())
        await self.sala.connect(URL, token)
        await self.sala.local_participant.publish_track(
            rtc.LocalAudioTrack.create_audio_track("micro", self.fuente_audio),
            rtc.TrackPublishOptions(source=rtc.TrackSource.SOURCE_MICROPHONE))
        # La primera vez el agente carga modelos: margen amplio
        await esperar(lambda: self.paso(0, "speaking", "listening"), 180, "terminar el saludo")
        return self.dicho[0] if self.dicho else ""

    async def decir(self, frase: str) -> float:
        """Habla y deja 2 s de silencio. Devuelve cuándo acabó la frase."""
        audio = hablado(frase)
        for i in range(0, len(audio), TRAMA):
            b = audio[i:i + TRAMA]
            if len(b) < TRAMA:
                b = np.concatenate([b, SILENCIO[:TRAMA - len(b)]])
            await self.fuente_audio.capture_frame(rtc.AudioFrame(b.tobytes(), HZ, 1, TRAMA))
        fin = time.monotonic()
        self.primer_sonido = None   # se mide desde aquí: lo que sonara mientras hablábamos no cuenta
        for _ in range(200):
            await self.fuente_audio.capture_frame(rtc.AudioFrame(SILENCIO.tobytes(), HZ, 1, TRAMA))
        return fin

    async def preguntar(self, frase: str) -> tuple[str, float | None]:
        """Pregunta y espera la respuesta entera. Devuelve (respuesta, segundos hasta que empieza a sonar)."""
        n_dicho, desde = len(self.dicho), len(self.estados)
        self.primer_sonido, self._midiendo = None, True
        fin = await self.decir(frase)
        await esperar(lambda: self.paso(desde, "speaking", "listening"), 120, "contestar")
        await asyncio.sleep(1)
        self._midiendo = False
        espera = self.primer_sonido - fin if self.primer_sonido else None
        return normal(" ".join(self.dicho[n_dicho:])), espera

    async def salir(self) -> None:
        await self.sala.disconnect()


async def web(metodo: str, ruta: str, **kw):
    async with aiohttp.ClientSession() as s:
        async with s.request(metodo, f"{WEB}{ruta}", **kw) as r:
            return r.status, await r.json(content_type=None)


def dice(texto: str, *opciones: str) -> bool:
    return any(o in texto.split() for o in opciones)


async def main() -> int:
    usuario = f"u-prueba{secrets.token_hex(3)}"
    # ESCENARIOS=2 para pasar solo uno (el 3 y el 4 van dentro de la conversación del 2)
    hacer = set(os.getenv("ESCENARIOS", "1,2,3,4,5").split(","))

    if "1" in hacer:
        await escenario_personalidad(usuario)
    if "2" in hacer:
        await escenarios_recepcionista(usuario, "3" in hacer, "4" in hacer)
    if "5" in hacer:
        await escenario_memoria(usuario)
    print("\n" + ("TODO BIEN" if not fallos else f"FALLAN {len(fallos)}:\n  - " + "\n  - ".join(fallos)))
    return 1 if fallos else 0


async def escenario_personalidad(usuario: str) -> None:
    print("\n1. Personalidad: el entrevistador saluda con lo suyo")
    c = Charla("entrevistador", usuario)
    saludo = normal(await c.entrar())
    await c.salir()
    comprobar("gracias por venir" in saludo, "saludo del entrevistador", saludo)


async def escenarios_recepcionista(usuario: str, subir: bool, interrumpir: bool) -> None:

    print("\n2. Recepcionista: pregunta sobre el documento")
    c = Charla("recepcionista", usuario)
    await c.entrar()
    respuesta, espera = await c.preguntar("¿A qué hora abrís los domingos?")
    comprobar("domingo" in normal(" ".join(c.oido)), "entiende la pregunta", " ".join(c.oido))
    comprobar(dice(respuesta, "ocho", "8") and dice(respuesta, "una", "1", "13"), "contesta con el documento", respuesta)
    comprobar(espera is not None, "se oye la respuesta", "no ha sonado nada")
    comprobar(any(f["archivo"] == "ejemplo-panaderia.md" for fs in c.fuentes for f in fs),
              "manda la fuente a la página", str(c.fuentes))
    if espera:
        print(f"    ⏱  {espera:.1f} s desde que acaba la pregunta hasta que empieza a sonar la respuesta")

    if subir:
        await escenario_subir(c)
    if interrumpir:
        await escenario_interrupcion(c)
    await c.salir()


async def escenario_subir(c: Charla) -> None:
    print("\n3. Subo un documento sin colgar y le pregunto por él")
    nombre = f"vacaciones-{secrets.token_hex(2)}.md"
    datos = aiohttp.FormData()
    datos.add_field("archivo", "# Vacaciones\n\nEn agosto cerramos por vacaciones del diez al veinticinco.\n".encode(),
                    filename=nombre, content_type="text/markdown")
    try:
        estado, r = await web("POST", "/personalidades/recepcionista/documentos", data=datos)
        comprobar(estado == 200 and r.get("trozos", 0) >= 1, "la web lo sube y lo indexa", f"{estado} {r}")
        respuesta, _ = await c.preguntar("¿Qué días cerráis en agosto por vacaciones?")
        comprobar(dice(respuesta, "diez", "10") and dice(respuesta, "veinticinco", "25"), "usa el documento recién subido", respuesta)
        comprobar(any(f["archivo"] == nombre for fs in c.fuentes for f in fs), "y lo cita como fuente", str(c.fuentes[-1:]))
    finally:
        await web("DELETE", f"/personalidades/recepcionista/documentos/{nombre}")



async def escenario_interrupcion(c: Charla) -> None:
    print("\n4. Interrupción: le pido algo largo y le corto mientras habla")
    n_dicho, desde = len(c.dicho), len(c.estados)
    await c.decir("Cuéntame con detalle todo lo que sabes de la panadería, el horario, los encargos y todo lo demás.")
    await esperar(lambda: c.paso(desde, "speaking"), 120, "empezar la respuesta larga")
    await asyncio.sleep(1.5)
    desde = len(c.estados)
    t0 = time.monotonic()
    corte = asyncio.create_task(c.decir("Espera, espera. ¿Qué días hacéis pan sin gluten?"))
    await esperar(lambda: any(e in ("listening", "thinking") for e in c.estados[desde:]), 15, "callarse")
    callado = time.monotonic() - t0
    await corte
    await esperar(lambda: c.paso(desde, "thinking", "speaking", "listening"), 120, "contestar a la interrupción")
    await asyncio.sleep(1)
    respuesta = normal(" ".join(c.dicho[n_dicho:]))
    comprobar(True, f"se calla a los {callado:.1f} s de cortarle")
    comprobar("martes" in respuesta, "atiende a la nueva pregunta", respuesta[-200:])


async def escenario_memoria(usuario: str) -> None:
    print("\n5. Memoria: le digo cómo me llamo, cuelgo y vuelvo a llamar")
    try:
        c = Charla("asistente", usuario)
        await c.entrar()
        await c.preguntar("Hola, me llamo Ramiro y mi tarta favorita es la de queso.")
        await c.salir()
        recuerdo = ""
        fin = time.monotonic() + 90
        while time.monotonic() < fin and "ramiro" not in recuerdo:
            await asyncio.sleep(2)
            _, r = await web("GET", f"/personalidades/asistente/memoria?usuario={usuario}")
            recuerdo = normal(r.get("resumen", ""))
        comprobar("ramiro" in recuerdo, "guarda lo que conviene recordar", recuerdo or "(nada)")
        if recuerdo:
            print(f"    🧠 {recuerdo}")
        c = Charla("asistente", usuario)
        saludo = normal(await c.entrar())
        await c.salir()
        comprobar("ramiro" in saludo, "en la siguiente llamada le saluda por su nombre", saludo)
        # Con la recepcionista solo ha hecho preguntas (escenario 2): no hay nada que recordar.
        # Si hay algo, o se lo ha inventado o se ha mezclado con la del asistente.
        _, r = await web("GET", f"/personalidades/recepcionista/memoria?usuario={usuario}")
        comprobar(not r.get("resumen"), "no se inventa recuerdos ni los mezcla entre personalidades", r.get("resumen", ""))
    finally:
        for p in ("asistente", "recepcionista", "entrevistador"):
            await web("DELETE", f"/personalidades/{p}/memoria?usuario={usuario}")


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
