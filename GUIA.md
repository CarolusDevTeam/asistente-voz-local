# Guía del proyecto: cómo funciona por dentro

Para instalarlo y usarlo basta con el [README](README.es.md). Esto es para entender cómo está hecho, cambiarlo o ampliarlo.

---

## 1. Las piezas

```
                   ┌───────────────────────── docker compose ─────────────────────────┐
                   │                                                                   │
 navegador ◀─HTTP─▶│ web (web.py)  ── da un pase (token) para una sala nueva           │
     │             │                                                                   │
     └──WebRTC────▶│ livekit  ◀── misma red ──▶  agente (agente.py)                    │
       (audio)     │  (servidor de audio)          │  oído:   Whisper (voz.py)          │
                   │                               │  memoria: documentos.py ──┐        │
                   │                               │  cabeza:  Ollama ◀────────┴──┐     │
                   │                               │  voz:     Piper (voz.py)     │     │
                   │                                                              │     │
                   │ ollama (LLM + embeddings) ◀────────────────────────────────┘     │
                   │ modelos (descarga los de Ollama la primera vez y se apaga)        │
                   └───────────────────────────────────────────────────────────────────┘
```

| Servicio | Qué hace | Imagen |
|---|---|---|
| `livekit` | Servidor WebRTC: mueve el audio entre el navegador y el agente, con muy poco retardo | `livekit/livekit-server` |
| `ollama` | Sirve el LLM y el modelo de embeddings | `ollama/ollama` |
| `modelos` | Hace `ollama pull` de los dos modelos la primera vez y termina. El agente espera a que acabe | `ollama/ollama` |
| `agente` | El agente de voz (LiveKit Agents 1.8). Whisper y Piper corren **dentro** del proceso | se construye desde `agente/` |
| `web` | Sirve la página, los pases, y la gestión de documentos y memoria. Misma imagen que el agente, otro comando | `agente-local` |
| `prueba` | Solo con `--profile prueba`: la prueba de punta a punta | `agente-local` |

## 2. Archivos

```
agente-local-publico/
├── docker-compose.yml        # las piezas y su configuración
├── docker-compose.gpu.yml    # añade la GPU NVIDIA a Ollama
├── .env.example              # todas las opciones, comentadas
├── personalidades/<id>/      # una carpeta por personalidad
│   ├── personalidad.md       #   cabecera (nombre, saludo, voz, pausa...) + instrucciones
│   └── documentos/           #   lo que sabe (PDF, .md, .txt)
├── agente/
│   ├── Dockerfile            # Python 3.12 + modelos de voz dentro de la imagen
│   ├── requirements.txt      # versiones fijadas
│   ├── descargar_modelos.py  # al construir: Whisper y la voz de Piper
│   ├── agente.py             # la sesión de voz: turnos, interrupciones, RAG, precalentado
│   ├── voz.py                # WhisperSTT y PiperTTS (los "plugins" locales)
│   ├── documentos.py         # RAG: troceado, embeddings con caché por documento, búsqueda
│   ├── personalidades.py     # lee las carpetas de personalidades (compartido agente/web)
│   ├── memoria.py            # memoria entre conversaciones, con citas comprobadas
│   ├── web.py                # página, /pase, documentos y memoria (API)
│   └── web/index.html        # la interfaz (HTML + JS sin dependencias, salvo livekit-client)
└── pruebas/conversacion.py   # prueba de punta a punta con voz
```

## 3. Lo que pasa en una conversación

1. **Abres la web, eliges personalidad y pulsas Empezar.** El navegador tiene un identificador propio (`u-…`, en `localStorage`) que es tu identidad en la sala y la clave de tu memoria. `web.py` crea una sala `<personalidad>--<azar>` y te da un token para entrar. La página se conecta a LiveKit y publica tu micrófono, con cancelación de eco y supresión de ruido del navegador.
2. **LiveKit avisa al agente** de que hay una sala nueva. El agente no tiene nombre (`agent_name`), así que entra automáticamente en todas.
3. **`entrypoint`** (en `agente.py`):
   - Saca la personalidad del nombre de la sala y te reconoce por tu identidad.
   - Lee lo que recuerda de ti con esa personalidad y lo añade a las instrucciones.
   - Carga los documentos de esa personalidad (de la caché, si no han cambiado).
   - Lanza el **precalentado** en paralelo (ver §5).
   - Arranca la `AgentSession` con la voz y la pausa de la personalidad. Si no te conoce, dice su `saludo` fijo (inmediato). Si te conoce, el saludo lo genera el LLM para llamarte por tu nombre.
4. **Hablas.** El VAD (Silero) detecta voz y silencio. Tras `pausa` segundos de silencio (de la cabecera de la personalidad) da tu frase por acabada.
5. **Whisper** transcribe el turno entero (`voz.py → WhisperSTT`) y descarta las frases que se inventa sobre ruido (ver §6).
6. **`on_user_turn_completed`** busca tu frase en los documentos. Antes compara la "firma" de la carpeta (nombre, fecha y tamaño de cada archivo; solo `stat`, es barato) y, si ha cambiado, recarga: así se usa un documento **subido en mitad de la conversación**. Si encuentra algo parecido (similitud ≥ `RAG_PARECIDO_MIN`), hace dos cosas:
   - lo añade al contexto como mensaje de sistema, justo antes de que conteste el LLM;
   - manda a la página las fuentes por un flujo de texto con el tema `fuentes` (JSON: archivo, trozo y similitud). La página las pega debajo de la siguiente respuesta.
7. **Ollama** genera la respuesta en streaming. LiveKit la parte por frases y **Piper** sintetiza cada frase según llega: empieza a hablar antes de que el LLM termine.
8. **Si le interrumpes**, el VAD lo detecta y el agente **pausa** el audio. Si en 1,5 s no llega una frase de verdad (era un ruido), sigue donde iba (`resume_false_interruption`). Si llega, atiende lo nuevo.
9. La transcripción de los dos lados llega a la página por flujos de texto (`lk.transcription`), y el estado del agente por el atributo `lk.agent.state` (`listening` / `thinking` / `speaking`). Con eso cambia el color del círculo.
10. **Al colgar**, un `shutdown_callback` pasa lo que dijiste a `memoria.actualizar()` (ver §6b). Hay hasta 90 s (`shutdown_process_timeout`) porque en CPU el LLM tarda.

## 4. Decisiones importantes (y por qué)

**`network_mode: service:livekit` en el agente.** LiveKit anuncia a cada cliente "mándame el audio a `NODE_IP:puerto`", con `NODE_IP=127.0.0.1` por defecto. El navegador está en tu máquina y llega a `127.0.0.1` por los puertos publicados. Pero el agente, en su propio contenedor, tendría otro `127.0.0.1` y no habría sonido. Compartiendo la red de LiveKit, su `127.0.0.1` es el mismo. Es el clásico "conecta pero no se oye nada" de WebRTC en Docker.

**Mismos puertos dentro y fuera.** Por la misma razón: LiveKit anuncia su puerto interno. Si publicas `17880:7880`, el navegador intentaría el 7880. Por eso `LK_PUERTO` se usa a la vez en la configuración de LiveKit y en `ports:`.

**Audio de salida a 24 kHz.** El agente publica a 24 kHz y nadie remuestrea por el camino. Piper genera a 22,05 kHz, y sin remuestrear sonaría un 8,8 % acelerado y agudo, sin dar ningún error. `voz.py` remuestrea siempre y hace `flush()`, porque si no se pierde la última sílaba de cada frase.

**Detección de turnos solo por VAD.** Por defecto LiveKit Agents pide la detección de turnos e interrupciones a LiveKit Cloud. Sin cuenta, responde 401 y se queda reintentando cada 2 s. Con `turn_detection: "vad"` e `interruption.mode: "vad"` todo es local.

**Whisper y Piper dentro del proceso**, no como servicios aparte. Hay menos contenedores y menos latencia de red. Se cargan una vez por proceso en `prewarm`, y `num_idle_processes=1` evita cargar varias copias (cada una ocupa ~1 GB).

**El tope de tokens va en `extra_body`.** Ollama ignora el `max_completion_tokens` que manda el plugin de OpenAI; `max_tokens` en `extra_body` sí lo respeta.

**RAG con numpy, sin base vectorial.** Para cientos de documentos, buscar en memoria tarda milisegundos y ahorra un servicio. Está marcado con `ponytail:` en el código: con decenas de miles de documentos habría que pasar a Qdrant o pgvector.

**Caché de embeddings: un archivo por documento** (`/datos/embeddings/<hash>.json`, con hash = modelo + contenido del documento). La web indexa al subir (para decir "listo, N trozos") y el agente indexa lo que falte, y así nunca escriben el mismo archivo. Además, cada escritura es atómica (`.tmp` + `rename`). Un documento que no cambia no se recalcula nunca; cambiar de modelo los recalcula todos.

**Modelos de voz dentro de la imagen.** Whisper (`small`, int8), la voz de Piper y `livekit-client.js` se descargan al construir. Después funciona sin internet. Los de Ollama van en su volumen y los baja el servicio `modelos`.

## 5. Latencia: dónde se va el tiempo

Cada respuesta deja en el log una línea `[tiempos]`:

```bash
docker compose logs agente | grep tiempos
# [tiempos] llm_node_ttft=1.30s · llm_node_ttfs=1.89s · tts_node_ttfb=0.16s · e2e_latency=3.60s
```

| Campo | Qué es |
|---|---|
| `llm_node_ttft` | Hasta el primer token del LLM |
| `llm_node_ttfs` | Hasta la primera frase completa (lo que necesita Piper para empezar) |
| `tts_node_ttfb` | Lo que tarda Piper en dar el primer audio |
| `e2e_latency` | Desde que acaba tu frase hasta que empieza a sonar la respuesta |

Medido en CPU (20 núcleos), con `qwen2.5:1.5b`: unos **4,5-5 s** desde el final del audio. Se reparten así:
- ~1 s: silencio del VAD más la `pausa` de la personalidad.
- ~1 s: Whisper.
- 0,05 s: buscar en los documentos.
- ~1,9 s: la primera frase del LLM. De eso, **la mayor parte es procesar el trozo de documento que se añade** (~240 tokens a ~80 tokens/s en CPU).
- 0,2 s: Piper.

**El precalentado** (`precalentar()` en `agente.py`) se hace mientras suena el saludo:
- Carga el modelo de embeddings. Si no, la primera búsqueda tarda 1,3 s más.
- Manda a Ollama una petición con **el mismo prompt del sistema** de la conversación, y Ollama guarda en caché ese principio común. Sin esto, la primera respuesta procesaría el prompt entero (varios segundos en CPU).

`OLLAMA_KEEP_ALIVE=-1` mantiene el modelo en memoria siempre. Por defecto Ollama lo descarga a los 5 minutos sin uso, y la siguiente conversación empezaría con una espera de carga.

Para bajar más la latencia, de más a menos efecto:
1. **GPU** (`docker-compose.gpu.yml`): el LLM pasa a décimas de segundo.
2. **Modelo más pequeño**.
3. **`RAG_RESULTADOS=1` o `RAG_TROZO=400`**: menos texto que procesar por turno.
4. **`pausa: 0.3`** en la personalidad: contesta antes, pero te cortará más si haces pausas.

## 6. Whisper y las frases inventadas

Sobre silencio o ruido, Whisper a veces "oye" frases de los subtítulos con los que se entrenó: *"Subtítulos realizados por la comunidad de Amara.org"*, *"Gracias por ver el vídeo"*, *"Suscríbete"*. `voz.py → inventada()` las descarta en dos grupos:
- **Siempre fuera**: las de YouTube, que nadie dice hablando con un asistente.
- **Fuera solo si además el audio parece silencio** (`no_speech_prob ≥ 0.5` o volumen < -32 dBFS): *"gracias"*, *"música"*, *"hasta la próxima"*, que a veces sí se dicen.

Un texto vacío hace que el framework no lo cuente como turno ni como interrupción.

## 6b. Memoria sin inventos

La primera versión pedía al LLM "resume lo que sabes de esta persona". Con el modelo de 1,5B se inventaba recuerdos: de alguien que solo había preguntado el horario guardó *"Hola, soy Juan. Prefiero las panaderías que ofrezcan productos saludables"*, y en otra conversación guardó como datos de la persona los de la panadería que había dicho el asistente. Ahora (`memoria.py`):

1. El LLM solo ve **lo que dijo la persona**, no las respuestas del asistente.
2. Contesta en JSON con esquema obligatorio (`format` de Ollama): una lista de `{"dato", "cita"}`, donde `cita` son las palabras exactas de la persona.
3. **El código comprueba que cada cita aparece de verdad** en lo que dijo, sin tildes ni signos y con al menos 2 palabras. Lo que no tiene cita real se descarta y queda en el log (`Descarto un recuerdo sin cita real`).
4. Los datos nuevos se juntan con los que ya había, sin repetir, hasta un máximo de `MEMORIA_MAX_DATOS` (15). Se olvidan los más antiguos. `ponytail:` no detecta contradicciones ("ya no vivo en Madrid"): quedarían los dos datos.

Se guarda en `/datos/memoria/<usuario>--<personalidad>.json`: cada personalidad tiene su propia memoria de cada persona.

Con el modelo pequeño, el "dato" a veces es la frase tal cual ("Hola, me llamo Ramiro y...") en lugar de un resumen. Es fiel, aunque menos elegante; un modelo mayor lo redacta mejor.

## 6c. La API de la web

| Método y ruta | Qué hace |
|---|---|
| `GET /personalidades` | Lista: `id`, `nombre`, `descripcion`, `documentos` (si los usa) |
| `GET /pase?personalidad=&usuario=` | Token para una sala nueva de esa personalidad: `{url, token}` |
| `GET /personalidades/{p}/documentos` | Documentos: `nombre`, `kb` |
| `POST /personalidades/{p}/documentos` | Sube uno (multipart, campo `archivo`) y lo indexa: `{nombre, trozos}` |
| `DELETE /personalidades/{p}/documentos/{nombre}` | Lo borra |
| `GET /personalidades/{p}/memoria?usuario=` | Lo que recuerda: `{resumen}` |
| `DELETE /personalidades/{p}/memoria?usuario=` | Lo olvida |

Defensas:
- Los nombres de archivo se limpian: solo el nombre, sin rutas ni caracteres raros. `../../etc/x.md` acaba como `x.md` dentro de su carpeta.
- Solo se admiten `.pdf`, `.md` y `.txt`, de hasta `MAX_MB_DOCUMENTO` MB (25).
- Los identificadores de personalidad y de usuario se validan con una expresión regular.
- Un documento sin texto, como un PDF escaneado, se rechaza con un mensaje claro.

**No hay autenticación**: está pensada para `localhost`. Si la abres a una red, ponle delante un proxy con usuario y contraseña.

## 7. Variables avanzadas

Además de las del README (`.env.example`):

| Variable | Dónde | Por defecto | Para qué |
|---|---|---|---|
| `LLM_TEMPERATURA` | agente | `0.2` | Más alto = respuestas más variadas (y más datos mezclados) |
| `LLM_MAX_TOKENS` | agente | `200` | Tope de longitud de cada respuesta |
| `RAG_RESULTADOS` | agente | `3` | Trozos de documento por turno |
| `RAG_TROZO` | agente | `700` | Caracteres por trozo |
| `RAG_PARECIDO_MIN` | agente | `0.45` | Similitud mínima (coseno) para usar un trozo |
| `WHISPER_DISPOSITIVO` / `WHISPER_PRECISION` | agente | `cpu` / `int8` | Whisper en GPU necesitaría una imagen con CUDA (no incluida) |
| `WHISPER_NO_VOZ_MIN` / `WHISPER_VOLUMEN_MIN_DB` | agente | `0.5` / `-32` | Umbrales del filtro de frases inventadas |
| `PROCESOS_EN_RESERVA` | agente | `1` | Procesos con los modelos ya cargados esperando conversación |
| `MEMORIA_MAX_DATOS` | agente | `15` | Datos que recuerda de cada persona, como mucho |
| `MAX_MB_DOCUMENTO` | web | `25` | Tamaño máximo de un documento subido |
| `OLLAMA_KEEP_ALIVE` | ollama | `-1` | Cuánto tiempo mantener el modelo en memoria |
| `LIVEKIT_URL_PUBLICA` | web | — | URL `wss://` si pones LiveKit detrás de un proxy HTTPS |

Las del agente que no están en `docker-compose.yml` se añaden en su bloque `environment:`.

Para **cambiar el modelo de Whisper o la voz**, hay que reconstruir la imagen con argumentos, porque van dentro:

```bash
docker compose build --build-arg WHISPER_MODELO=medium --build-arg VOZ=es_ES-davefx-medium agente
```

Las voces están en https://huggingface.co/rhasspy/piper-voices. Con una voz de un solo hablante, el `voz: F/M` de la personalidad se ignora.

## 8. Pruebas

```bash
# Punta a punta, con voz: los 5 escenarios (~4 min en CPU)
docker compose --profile prueba run --rm prueba
# Solo algunos
docker compose --profile prueba run --rm -e ESCENARIOS=2,5 prueba
# Comprobaciones rápidas, sin servicios
docker compose run --rm --no-deps agente sh -c "python voz.py && python documentos.py && python memoria.py && python personalidades.py"
```

| Escenario | Qué comprueba |
|---|---|
| 1 | El entrevistador saluda con su saludo |
| 2 | La recepcionista entiende "¿a qué hora abrís los domingos?", contesta "de ocho a una", se oye, manda `ejemplo-panaderia.md` como fuente, y mide la latencia |
| 3 | Sube un documento nuevo por la API **sin colgar**, pregunta por él ("del diez al veinticinco") y comprueba que lo cita. Al final lo borra |
| 4 | Le interrumpe mientras habla: tiene que callarse y contestar "martes" |
| 5 | "Me llamo Ramiro...", cuelga, espera a que se guarde la memoria, vuelve a llamar y el saludo tiene que decir "Ramiro". Además, la memoria de la recepcionista (solo preguntas) tiene que estar **vacía**: ni inventos ni mezcla entre personalidades. Al final borra todo |

Gracias a estas pruebas se encontraron dos fallos reales:
- **La recepcionista mezclaba horarios**: "los domingos de ocho a dos de la tarde", juntando la apertura del domingo con el cierre de entre semana. Se arregló con la regla "di los datos exactamente como aparecen" y temperatura 0,2: después, 5 de 5 aciertos.
- **La memoria se inventaba personas.** Ver §6b.

Cómo funciona `pruebas/conversacion.py`:
- Entra en una sala nueva como un participante más, con la identidad `probador`.
- Genera la pregunta **hablada** con Piper, usando la voz de hombre para distinguirla de la del agente.
- La envía en tramas de 10 ms, como un micrófono, seguida de 2 s de silencio.
- Escucha la transcripción y el audio del agente.

Falla si el agente no entiende "domingo", si no dice "ocho" y "una", o si no suena nada con más de -40 dBFS. En la parte de la interrupción, le habla mientras está hablando y comprueba dos cosas: que deja de hablar y que la respuesta final menciona "martes".

`voz.py` y `documentos.py` tienen comprobaciones en su `__main__`: el filtro de frases inventadas, la limpieza de texto para voz y el troceado.

## 9. Ideas para ampliarlo

- **Herramientas** (consultar una agenda, mandar un email): `@function_tool` en la clase `Asistente`. Con modelos pequeños las llamadas a funciones fallan a menudo; mejor 7B o más con GPU.
- **Teléfono**: LiveKit tiene un servidor SIP (`livekit/sip`). Es lo que usa el proyecto del que sale este, pero añade mucha complejidad de red (NAT, RTP).
- **Whisper en GPU**: imagen base `nvidia/cuda` con cuDNN, y `WHISPER_DISPOSITIVO=cuda`, `WHISPER_PRECISION=float16`.
- **Historial**: guardar cada conversación (texto y tiempos) y poder descargarla desde la web.
- **Contraseña en la web**, para poder abrirla a una red sin proxy.
