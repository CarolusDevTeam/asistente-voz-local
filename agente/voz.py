"""Oído y voz del agente, en local: Whisper (voz -> texto) y Piper (texto -> voz).

Ninguno de los dos hace streaming y no hace falta: LiveKit Agents envuelve el STT
en un StreamAdapter que corta por turnos con el VAD, y el TTS en otro que parte
el texto por frases.
"""
from __future__ import annotations

import asyncio
import os
import re

import numpy as np
from livekit import rtc
from livekit.agents import DEFAULT_API_CONNECT_OPTIONS, APIConnectOptions, stt, tts, utils
from livekit.agents.types import NOT_GIVEN, NotGivenOr
from livekit.agents.utils import AudioBuffer

IDIOMA = os.getenv("IDIOMA", "es")

# Lo que se publica en la sala tiene que ir a 24 kHz. Nadie remuestrea por el
# camino: un audio a otra frecuencia no da error, suena acelerado y agudo
# (Piper a 22050 sonaba un 8,8 % más rápido). Por eso todo sale ya a 24 kHz.
SALIDA_HZ = 24000

# ---------------------------------------------------------------- Whisper

# Frases que Whisper se inventa sobre silencio o ruido (vienen de subtítulos de YouTube).
_INVENTADA_SIEMPRE = re.compile(
    r"suscr[ií]bete( al canal)?|gracias por ver( el v[ií]deo)?|subt[ií]tulos.*|.*amara\.org.*")
# Estas pueden ser de verdad: solo se descartan si además el audio parece silencio
_INVENTADA_SI_SILENCIO = re.compile(r"(muchas )?gracias|m[uú]sica|hasta la pr[oó]xima")
NO_VOZ_MIN = float(os.getenv("WHISPER_NO_VOZ_MIN", "0.5"))
VOLUMEN_MIN_DB = float(os.getenv("WHISPER_VOLUMEN_MIN_DB", "-32"))


def inventada(texto: str, no_voz: float | None, volumen_db: float | None) -> bool:
    limpio = re.sub(r"[¡!¿?.,;:\[\]()\s]+", " ", texto.lower()).strip()
    if _INVENTADA_SIEMPRE.fullmatch(limpio):
        return True
    if not _INVENTADA_SI_SILENCIO.fullmatch(limpio):
        return False
    return (no_voz is not None and no_voz >= NO_VOZ_MIN) or \
           (volumen_db is not None and volumen_db < VOLUMEN_MIN_DB)


class WhisperSTT(stt.STT):
    """Voz -> texto con faster-whisper, dentro del propio proceso."""

    def __init__(self, modelo) -> None:
        super().__init__(capabilities=stt.STTCapabilities(streaming=False, interim_results=False))
        self._modelo = modelo

    @property
    def model(self) -> str:
        return os.getenv("WHISPER_MODELO", "small")

    @property
    def provider(self) -> str:
        return "faster-whisper"

    def _transcribir(self, audio: np.ndarray) -> tuple[str, float | None]:
        # transcribe() devuelve un generador perezoso: el trabajo de verdad
        # ocurre al recorrerlo, por eso el list() va aquí, dentro del hilo.
        segmentos, _ = self._modelo.transcribe(audio, language=IDIOMA, beam_size=5)
        segmentos = list(segmentos)
        texto = " ".join(s.text.strip() for s in segmentos).strip()
        no_voz = max((s.no_speech_prob for s in segmentos), default=None)
        return texto, no_voz

    async def _recognize_impl(self, buffer: AudioBuffer, *, language: NotGivenOr[str] = NOT_GIVEN,
                              conn_options: APIConnectOptions = DEFAULT_API_CONNECT_OPTIONS) -> stt.SpeechEvent:
        trama = rtc.combine_audio_frames(buffer)
        if trama.sample_rate != 16000:   # Whisper trabaja a 16 kHz
            r = rtc.AudioResampler(trama.sample_rate, 16000, num_channels=trama.num_channels)
            trama = rtc.combine_audio_frames(r.push(trama) + r.flush())
        muestras = np.frombuffer(trama.data, dtype=np.int16)
        if trama.num_channels > 1:
            muestras = muestras.reshape(-1, trama.num_channels).mean(axis=1)
        audio = muestras.astype(np.float32) / 32768.0
        volumen_db = float(20 * np.log10(np.sqrt(np.mean(audio ** 2)) + 1e-9)) if audio.size else None

        # En un hilo: transcribir es ~1 s de CPU y bloquearía el bucle de eventos (y el audio)
        texto, no_voz = await asyncio.to_thread(self._transcribir, audio)
        if inventada(texto, no_voz, volumen_db):
            texto = ""   # vacío = el framework no lo cuenta como turno ni como interrupción
        return stt.SpeechEvent(
            type=stt.SpeechEventType.FINAL_TRANSCRIPT,
            request_id=utils.shortuuid(),
            alternatives=[stt.SpeechData(language=IDIOMA, text=texto)],
        )

# ---------------------------------------------------------------- Piper

_EMOJI = re.compile("[\U0001F000-\U0001FAFF☀-➿️]")


def para_voz(texto: str) -> str:
    """Quita lo que no se lee en voz alta: markdown y emojis."""
    texto = _EMOJI.sub("", texto)
    texto = re.sub(r"[*_#`>|]+", "", texto)
    return " ".join(texto.split())


class PiperTTS(tts.TTS):
    """Texto -> voz con Piper, dentro del propio proceso."""

    def __init__(self, voz, hablante: int | None = None) -> None:
        super().__init__(capabilities=tts.TTSCapabilities(streaming=False),
                         sample_rate=SALIDA_HZ, num_channels=1)
        self._voz = voz
        self._hablante = hablante

    @property
    def model(self) -> str:
        return os.getenv("VOZ", "piper")

    @property
    def provider(self) -> str:
        return "piper"

    def synthesize(self, text: str, *, conn_options: APIConnectOptions = DEFAULT_API_CONNECT_OPTIONS) -> tts.ChunkedStream:
        return _PiperStream(tts=self, input_text=text, conn_options=conn_options)

    def sintetizar(self, texto: str) -> tuple[bytes, int]:
        """PCM de 16 bits mono y su frecuencia (la de la voz, normalmente 22050)."""
        from piper import SynthesisConfig
        cfg = SynthesisConfig(speaker_id=self._hablante)
        trozos = list(self._voz.synthesize(texto, syn_config=cfg))
        if not trozos:
            return b"", self._voz.config.sample_rate
        return b"".join(t.audio_int16_bytes for t in trozos), trozos[0].sample_rate


class _PiperStream(tts.ChunkedStream):
    async def _run(self, output_emitter: tts.AudioEmitter) -> None:
        motor: PiperTTS = self._tts  # type: ignore[assignment]
        output_emitter.initialize(request_id=utils.shortuuid(), sample_rate=SALIDA_HZ,
                                  num_channels=1, mime_type="audio/pcm")
        texto = para_voz(self._input_text)
        if texto:
            pcm, hz = await asyncio.to_thread(motor.sintetizar, texto)
            r = rtc.AudioResampler(hz, SALIDA_HZ, num_channels=1)
            for f in r.push(bytearray(pcm)):
                output_emitter.push(f.data.tobytes())
            # El resampler se guarda muestras para el siguiente push: sin flush
            # se pierde la última sílaba de cada frase.
            for f in r.flush():
                output_emitter.push(f.data.tobytes())
        output_emitter.flush()


if __name__ == "__main__":   # comprobación del filtro de frases inventadas
    assert inventada("Subtítulos realizados por la comunidad de Amara.org", 0.1, -10)
    assert inventada("¡Gracias!", 0.8, -10)          # gracias sobre silencio: inventada
    assert not inventada("Gracias.", 0.1, -15)       # gracias dicho de verdad: se queda
    assert not inventada("¿A qué hora abrís?", 0.9, -50)
    assert para_voz("**Hola** 👋 ¿qué tal?") == "Hola ¿qué tal?"
    print("voz ok")
