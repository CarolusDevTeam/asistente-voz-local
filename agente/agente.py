"""Agente de voz 100 % local.

Cada conversación es una sala de LiveKit llamada "<personalidad>--<algo>". Este
proceso entra en ella con esa personalidad: escucha (Whisper), busca en sus
documentos, piensa (Ollama) y contesta hablando (Piper). Se le puede interrumpir.
Al colgar, resume lo que conviene recordar de esa persona para la próxima vez.
"""
from __future__ import annotations

import asyncio
import json
import logging
import os

import aiohttp
from faster_whisper import WhisperModel
from livekit.agents import Agent, AgentSession, JobContext, JobProcess, WorkerOptions, cli, llm
from livekit.plugins import openai, silero
from piper import PiperVoice

import memoria
import personalidades
from documentos import Documentos
from voz import PiperTTS, WhisperSTT

log = logging.getLogger("agente")

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://ollama:11434")
LLM_MODELO = os.getenv("LLM_MODELO", "qwen2.5:1.5b")
VOZ = os.getenv("VOZ", "es_ES-sharvard-medium")
PERSONALIDAD_POR_DEFECTO = os.getenv("PERSONALIDAD_POR_DEFECTO", "asistente")

# Reglas que hacen que un LLM suene bien hablado. Van siempre, además de la personalidad.
REGLAS_DE_VOZ = """
Estás hablando por voz, no escribiendo:
- Contesta corto: una o dos frases, como en una conversación. Si hace falta más, pregunta si quiere que sigas.
- Nada de listas, markdown, emojis ni enlaces: todo lo que escribas se va a leer en voz alta.
- Escribe los números y las siglas como se dicen.
- Si te paso información de los documentos, úsala. Si la respuesta no está ahí ni la sabes con seguridad, dilo; no te la inventes.
- Los datos de los documentos (horas, precios, fechas, nombres) dilos exactamente como aparecen, sin mezclarlos con otros parecidos.
- Si te interrumpen, atiende a lo nuevo directamente, sin disculparte ni decir que te has equivocado.
"""


def prewarm(proc: JobProcess) -> None:
    """Carga los modelos una vez por proceso, no en cada conversación."""
    proc.userdata["vad"] = silero.VAD.load()
    proc.userdata["whisper"] = WhisperModel(
        "/modelos/whisper", device=os.getenv("WHISPER_DISPOSITIVO", "cpu"),
        compute_type=os.getenv("WHISPER_PRECISION", "int8"))
    proc.userdata["piper"] = PiperVoice.load(f"/modelos/piper/{VOZ}.onnx")


class Asistente(Agent):
    def __init__(self, instrucciones: str, docs: Documentos | None, avisar_fuentes) -> None:
        super().__init__(instructions=instrucciones)
        self.docs = docs
        self.avisar_fuentes = avisar_fuentes

    async def on_user_turn_completed(self, turn_ctx: llm.ChatContext, new_message: llm.ChatMessage) -> None:
        """La persona ha terminado de hablar: antes de que conteste el LLM, se le
        añade lo que haya en los documentos sobre lo que ha preguntado."""
        pregunta = new_message.text_content or ""
        log.info("[persona] %s", pregunta)
        if not self.docs:
            return
        try:
            encontrados = await self.docs.buscar(pregunta)
        except Exception as e:   # sin RAG se sigue hablando, no se cuelga la conversación
            log.warning("No he podido buscar en los documentos: %s", e)
            return
        if encontrados:
            log.info("[documentos] %s", ", ".join(f"{a} ({p:.2f})" for a, _, p in encontrados))
            contexto = "\n\n".join(f"[{a}]\n{t}" for a, t, _ in encontrados)
            turn_ctx.add_message(role="system",
                                 content=f"Información de los documentos que puede servir para contestar:\n{contexto}")
            await self.avisar_fuentes(encontrados)


async def precalentar(instrucciones: str, con_documentos: bool) -> None:
    """Mientras suena el saludo, deja en Ollama todo listo para la primera pregunta:
    - el modelo de embeddings cargado (si no, +1,3 s en CPU),
    - el LLM cargado y con el prompt del sistema ya procesado. Ollama guarda en
      caché el principio común de los prompts, y procesar el del sistema en CPU
      son varios segundos que si no se pagarían en la primera respuesta."""
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=120)) as s:
        async def pedir(ruta: str, cuerpo: dict) -> None:
            try:
                async with s.post(f"{OLLAMA_URL}{ruta}", json=cuerpo) as r:
                    await r.read()
            except Exception as e:
                log.warning("Precalentar %s: %s", ruta, e)
        tareas = [pedir("/v1/chat/completions", {"model": LLM_MODELO, "max_tokens": 1, "messages": [
            {"role": "system", "content": instrucciones}, {"role": "user", "content": "Hola"}]})]
        if con_documentos:
            tareas.append(pedir("/api/embed", {"model": os.getenv("EMBED_MODELO", "bge-m3"), "input": ["hola"]}))
        await asyncio.gather(*tareas)


async def entrypoint(ctx: JobContext) -> None:
    await ctx.connect()
    # La sala se llama "<personalidad>--<algo>" (la crea la web)
    perfil = personalidades.una(ctx.room.name.split("--")[0]) or personalidades.una(PERSONALIDAD_POR_DEFECTO)
    if perfil is None:
        log.error("No hay ninguna personalidad en %s", personalidades.RAIZ)
        return
    persona = await ctx.wait_for_participant()
    usuario = persona.identity
    log.info("Conversación con %s como «%s»", usuario, perfil.nombre)

    recuerdo = memoria.leer(usuario, perfil.id)
    instrucciones = f"{perfil.instrucciones}\n{REGLAS_DE_VOZ}"
    if recuerdo:
        instrucciones += (f"\nLo que recuerdas de esta persona de otras conversaciones:\n{recuerdo}\n"
                          "Úsalo con naturalidad cuando venga a cuento; no lo recites.\n")

    docs = None
    if perfil.con_documentos:
        docs = Documentos(perfil.carpeta_documentos)
        try:
            await docs.cargar()   # rápido si no han cambiado: viene de la caché
        except Exception as e:
            log.warning("Sin documentos en esta conversación: %s", e)

    async def avisar_fuentes(encontrados) -> None:
        """Le dice a la página de qué documentos ha sacado la respuesta."""
        fuentes = [{"archivo": a, "texto": t[:300], "parecido": round(p, 2)} for a, t, p in encontrados]
        try:
            await ctx.room.local_participant.send_text(json.dumps(fuentes, ensure_ascii=False), topic="fuentes")
        except Exception as e:
            log.warning("No he podido enviar las fuentes: %s", e)

    voz = ctx.proc.userdata["piper"]
    mapa = voz.config.speaker_id_map or {}
    session = AgentSession(
        stt=WhisperSTT(ctx.proc.userdata["whisper"]),
        # Ollama por su API compatible con OpenAI. El tope de tokens va en
        # extra_body porque Ollama ignora el max_completion_tokens del plugin.
        llm=openai.LLM(model=LLM_MODELO, base_url=f"{OLLAMA_URL}/v1", api_key="ollama",
                       temperature=float(os.getenv("LLM_TEMPERATURA", "0.2")),
                       extra_body={"max_tokens": int(os.getenv("LLM_MAX_TOKENS", "200"))}),
        tts=PiperTTS(voz, hablante=mapa.get(perfil.voz) if mapa else None),
        vad=ctx.proc.userdata["vad"],
        turn_handling={
            # En local, todo con el VAD: sin esto el framework pide la detección de
            # turnos a LiveKit Cloud, recibe 401 y se queda reintentando.
            "turn_detection": "vad",
            "preemptive_generation": {"enabled": False},
            # Silencio que espera antes de dar por acabada la frase
            "endpointing": {"mode": "fixed", "min_delay": perfil.pausa},
            "interruption": {
                "mode": "vad",
                # Un ruido no corta al agente para siempre: si no llega una frase
                # de verdad en 1,5 s, sigue hablando donde iba.
                "resume_false_interruption": True,
                "false_interruption_timeout": 1.5,
            },
        },
    )

    @session.on("conversation_item_added")
    def _tiempos(ev) -> None:
        """Una línea por respuesta con dónde se ha ido el tiempo (para saber qué afinar)."""
        m = getattr(ev.item, "metrics", None)
        if getattr(ev.item, "role", "") == "assistant" and m:
            log.info("[tiempos] %s", " · ".join(f"{k}={v:.2f}s" for k, v in dict(m).items()
                                                  if isinstance(v, (int, float)) and not k.endswith("_at")))

    async def recordar() -> None:
        """Al colgar: resume la conversación para la próxima vez."""
        charla = [("persona" if m.role == "user" else "asistente", m.text_content)
                  for m in session.history.messages()
                  if m.role in ("user", "assistant") and m.text_content]
        try:
            await memoria.actualizar(usuario, perfil.id, charla)
        except Exception as e:
            log.warning("No he podido guardar la memoria: %s", e)
    ctx.add_shutdown_callback(recordar)

    asistente = Asistente(instrucciones, docs, avisar_fuentes)
    calentando = asyncio.create_task(precalentar(instrucciones, docs is not None))
    await session.start(agent=asistente, room=ctx.room)
    if recuerdo:
        # Si ya os conocéis, el saludo lo hace el LLM (para llamarte por tu nombre).
        # Espera al precalentado: Ollama atiende de una en una.
        await calentando
        session.generate_reply(instructions="Saluda en una sola frase corta, como alguien que ya conoce a esta "
                                            "persona: por su nombre si lo sabes y, si quedó algo pendiente, menciónalo.")
    else:
        await session.say(perfil.saludo)
        await calentando


if __name__ == "__main__":
    cli.run_app(WorkerOptions(
        entrypoint_fnc=entrypoint,
        prewarm_fnc=prewarm,
        # Cada proceso carga Whisper y Piper (~1 GB): uno en reserva basta para un uso personal
        num_idle_processes=int(os.getenv("PROCESOS_EN_RESERVA", "1")),
        initialize_process_timeout=120,
        # Al colgar, el resumen para la memoria lo hace el LLM: en CPU puede tardar
        shutdown_process_timeout=90,
    ))
