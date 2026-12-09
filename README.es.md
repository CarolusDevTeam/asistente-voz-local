<p align="center"><img src="assets/banner-es.svg" alt="asistente-voz-local" width="100%"></p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/licencia-Apache%202.0-d9b26b?style=flat-square&labelColor=1b2340" alt="Licencia: Apache 2.0"></a>
  <img src="https://img.shields.io/badge/funciona-sin%20internet-d9b26b?style=flat-square&labelColor=1b2340" alt="Funciona sin internet">
  <img src="https://img.shields.io/badge/docker-compose-d9b26b?style=flat-square&labelColor=1b2340" alt="Docker Compose">
  <a href="https://github.com/CarolusDevTeam/asistente-voz-local/stargazers"><img src="https://img.shields.io/github/stars/CarolusDevTeam/asistente-voz-local?style=flat-square&labelColor=1b2340&color=d9b26b" alt="Estrellas"></a>
  <img src="https://img.shields.io/github/last-commit/CarolusDevTeam/asistente-voz-local?style=flat-square&labelColor=1b2340&color=d9b26b" alt="Último cambio">
</p>

<p align="center"><a href="README.md">English</a> · <b>Español</b></p>

<p align="center"><a href="#ponerlo-en-marcha">Ponerlo en marcha</a> · <a href="#qué-hace">Qué hace</a> · <a href="#cómo-funciona">Cómo funciona</a> · <a href="#personalidades">Personalidades</a> · <a href="#configuración">Configuración</a></p>

<table>
<tr>
<td width="50%" valign="top">

### 🔒 Nada sale de tu máquina
Voz, modelo y documentos en local. Sin claves de API ni cuentas.

</td>
<td width="50%" valign="top">

### 🗣️ Habla como una persona
Sabe cuándo has terminado y puedes cortarle a media frase. Una tos no cuenta.

</td>
</tr>
<tr>
<td width="50%" valign="top">

### 📄 Responde con tus archivos
Suelta un PDF en plena llamada. Cada respuesta que lo usa enseña la fuente.

</td>
<td width="50%" valign="top">

### 🧠 Recuerda sin inventar
Cada recuerdo tiene que citar tus palabras exactas, y el código lo comprueba.

</td>
</tr>
</table>

Un asistente de voz con el que hablas desde el navegador y que funciona entero en tu máquina: el reconocimiento de voz, el modelo de lenguaje, la voz y tus documentos. Sin claves de API, sin cuentas y sin que el audio salga del ordenador.

![La recepcionista contestando a partir de un documento, con la fuente debajo de la respuesta](assets/demo.png)

<sub>Una conversación real de la prueba de punta a punta: la recepcionista contesta con el documento de ejemplo de la panadería y enseña de dónde ha sacado el dato.</sub>

## Ponerlo en marcha

Necesitas Docker con Compose y unos 8 GB de RAM libres. La GPU es opcional.

```bash
git clone https://github.com/CarolusDevTeam/asistente-voz-local.git
cd asistente-voz-local
docker compose up -d
```

Abre http://localhost:8088, pulsa **Empezar**, da permiso al micrófono y habla.

La primera vez construye la imagen y descarga unos 2 GB de modelos, cosa de cinco minutos. Puedes seguirlo con `docker compose logs -f modelos`.

## Qué hace

**Conversa de verdad.** Se da cuenta de cuándo has terminado de hablar y puedes cortarle a mitad de frase: se calla, te escucha y contesta a lo nuevo. Una tos o un portazo no cuentan como interrupción; sigue donde iba.

**Contesta con tus documentos y dice de cuál.** Arrastra un PDF, un `.md` o un `.txt` a la página, incluso en mitad de la llamada, y la siguiente respuesta ya puede usarlo. Cada respuesta que tira de un documento lleva una etiqueta con el nombre del archivo; si pasas el ratón por encima, ves el trozo exacto.

**Trae tres personalidades, y crear otra es escribir un archivo.** Un asistente general, una recepcionista para un negocio pequeño (el ejemplo es una panadería inventada) y un entrevistador de trabajo con el que ensayar subiéndole la oferta y tu CV. Cada una tiene su voz, su ritmo, sus documentos y su memoria.

**Se acuerda de ti sin inventarse nada.** Al acabar cada llamada apunta lo que merece la pena: tu nombre, lo que te gusta, lo que quedó pendiente. Cada recuerdo tiene que citar tus palabras exactas, y el programa comprueba que las dijiste antes de guardarlo. Desde la página puedes ver lo que sabe de ti y borrarlo.

## Por qué en local

| | Este proyecto | Asistentes de voz en la nube |
|---|---|---|
| A dónde va tu voz | A tu máquina | A los servidores del proveedor |
| Tus documentos | No salen del disco | Se suben |
| Coste por minuto | La luz | Se paga por token o por minuto |
| Sin internet | Sí, una vez descargados los modelos | No |
| Hasta la primera palabra | 1-2 s con GPU, ~5 s en CPU | Normalmente menos |

Es más lento que los grandes modelos en la nube, y un modelo pequeño en CPU no es tan listo. A cambio, puede funcionar dentro de una clínica, una oficina o un aula donde el audio no puede salir del edificio.

## Cómo funciona

![Navegador, LiveKit, Whisper, bge-m3, Ollama y Piper, todo dentro de tu máquina](assets/arquitectura-es.svg)

| Pieza | Para qué | Con qué |
|---|---|---|
| Transporte | Audio con muy poco retardo entre el navegador y el agente (WebRTC) | Servidor [LiveKit](https://github.com/livekit/livekit) y [Agents](https://github.com/livekit/agents) 1.8 |
| Turnos | Saber cuándo empiezas y acabas de hablar | Silero VAD |
| Oído | De voz a texto | [faster-whisper](https://github.com/SYSTRAN/faster-whisper) `small`, int8 en CPU |
| Documentos | Trocear, vectorizar y buscar | `bge-m3` en Ollama |
| Cabeza | Escribe la respuesta | Cualquier modelo de [Ollama](https://ollama.com), `qwen2.5:1.5b` por defecto |
| Voz | De texto a voz | [Piper](https://github.com/rhasspy/piper), voz española `sharvard` (de mujer y de hombre) |

Cinco contenedores y un `docker compose up`. La [guía del proyecto](GUIA.md) recorre cada archivo, el camino de una petición y en qué se va cada milisegundo.

## Personalidades

Se eligen arriba en la página:

| Personalidad | Para qué | Prueba a decirle |
|---|---|---|
| Asistente | Charlar y preguntarle por tus documentos | *"Resúmeme el documento que te acabo de subir"* |
| Recepcionista | Atender a los clientes de un negocio | *"¿A qué hora abrís los domingos?"* |
| Entrevistador de trabajo | Practicar una entrevista | *"Ya he terminado, ¿qué tal lo he hecho?"* |

Cada una es una carpeta dentro de `personalidades/`:

```
personalidades/recepcionista/
├── personalidad.md      cómo es
└── documentos/          lo que sabe
```

Para crear una, copia una carpeta, cámbiale el nombre (en minúsculas y sin espacios) y edita su `personalidad.md`:

```markdown
---
nombre: Profe de historia
descripcion: Te explica historia como si fuera una charla de bar
saludo: ¡Buenas! ¿De qué época quieres que hablemos?
voz: M          # F (mujer) o M (hombre)
pausa: 0.6      # segundos de silencio para dar tu frase por acabada
documentos: si  # si puede usar documentos
---
Eres un profesor de historia apasionado y divertido...
```

Recarga la página y ya está. No hay que reiniciar nada.

## Configuración

Copia `.env.example` como `.env`, cambia lo que necesites y vuelve a lanzar `docker compose up -d`.

| Variable | Qué hace | Por defecto |
|---|---|---|
| `LLM_MODELO` | Modelo de Ollama que escribe las respuestas | `qwen2.5:1.5b` |
| `EMBED_MODELO` | Modelo para buscar en tus documentos | `bge-m3` |
| `PERSONALIDAD_POR_DEFECTO` | La que se usa si no se elige ninguna | `asistente` |
| `WEB_PUERTO` | Puerto de la web | `8088` |

Qué modelo usar:

| Tu máquina | `LLM_MODELO` | Espera hasta que empieza a contestar |
|---|---|---|
| Sin GPU (portátil o servidor normal) | `qwen2.5:1.5b` | ~5 s |
| Sin GPU, respuestas más listas | `qwen2.5:3b` | ~6-7 s |
| GPU NVIDIA | `qwen2.5:7b`, `gemma3:12b`... | 1-2 s (estimado) |

Los tiempos sin GPU se midieron en un servidor de 20 núcleos. Con GPU NVIDIA (hace falta `nvidia-container-toolkit`):

```bash
docker compose -f docker-compose.yml -f docker-compose.gpu.yml up -d
```

## Usarlo desde otro equipo

Por defecto solo escucha en `localhost`, que es lo más seguro. Si lo tienes en un servidor, lo más sencillo es un túnel SSH desde tu portátil:

```bash
ssh -L 8088:localhost:8088 -L 7880:localhost:7880 -L 7881:localhost:7881 usuario@servidor
```

Después abre http://localhost:8088 en el portátil. El audio va por el puerto TCP 7881 dentro del túnel.

Abrirlo a una red pide más cuidado. La página no tiene usuarios ni contraseña, y quien llegue a ella puede subir y borrar documentos, así que ponle delante un proxy con autenticación. Los navegadores solo dejan usar el micrófono en `localhost` o con HTTPS, así que ese proxy necesita también certificado (Caddy hace las dos cosas). Después pon `ESCUCHAR_EN=0.0.0.0`, `NODE_IP=<IP del servidor>`, un `LIVEKIT_API_SECRET` aleatorio (`openssl rand -hex 32`) y `LIVEKIT_URL_PUBLICA=wss://tu-dominio`.

## Comprobar que funciona

```bash
docker compose --profile prueba run --rm prueba
```

La prueba entra en las salas como lo haría el navegador y le habla de verdad al asistente, con frases sintetizadas. Comprueba cinco cosas:

1. Cada personalidad saluda con lo suyo.
2. La recepcionista entiende la pregunta, contesta con el dato del documento, se le oye y manda la fuente a la página.
3. Un documento subido a mitad de la llamada se usa en la siguiente respuesta.
4. Si le interrumpes, se calla y contesta a lo nuevo.
5. Si le dices tu nombre y cuelgas, en la siguiente llamada te saluda por él, y no se inventa recuerdos de quien no ha contado nada.

Para pasar solo algunas: `-e ESCENARIOS=2,5`.

## Problemas típicos

**Se conecta pero no se oye nada.** Casi siempre es la red de WebRTC. Mira que los puertos 7880, 7881 y 7882/udp estén libres (`docker compose logs livekit`). Si has cambiado los puertos, tienen que coincidir dentro y fuera del contenedor.

**"Sin permiso para usar el micrófono".** El navegador lo ha bloqueado. Dale permiso desde el candado de la barra de direcciones. Si entras por IP sin HTTPS no hay manera: usa `localhost` o el túnel.

**Tarda en contestar.** `docker compose logs agente | grep tiempos` saca una línea por respuesta con dónde se ha ido el tiempo. Si es el modelo (`llm_node_ttft`), usa uno más pequeño o la GPU.

**Mezcla datos.** Los modelos pequeños lo hacen, sobre todo cuando un mismo trozo tiene varios datos parecidos (horarios de distintos días, por ejemplo). La etiqueta de la fuente enseña exactamente qué le llegó. Ayuda usar un modelo más grande y escribir los documentos con un dato por frase.

## Idioma

La página, las personalidades de serie y la voz están en español. Whisper y Piper entienden y hablan muchos otros idiomas; para cambiarlo hay que tocar el argumento `VOZ` de `agente/Dockerfile` e `IDIOMA` en `agente/voz.py`. Otros idiomas no se han probado todavía, y se agradecen las contribuciones.

## Más de Carolus

🩺 **[medico-servidores](https://github.com/CarolusDevTeam/medico-servidores)**: Un plugin de Claude Code que revisa tu servidor Linux y explica en lenguaje llano qué falla.

## Licencia

[Apache 2.0](LICENSE) © 2026 Pau Marti. Los modelos tienen sus propias licencias: Whisper (MIT), Piper y la voz `sharvard` (MIT / CC BY), Qwen2.5 (Apache 2.0 en 1.5B y 7B, licencia de investigación en 3B) y bge-m3 (MIT).

---

<p align="center">
  <a href="https://github.com/CarolusDevTeam"><picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/carolus-logo-blanco.svg">
    <img src="assets/carolus-logo.svg" alt="Carolus AI" width="200">
  </picture></a>
</p>

<p align="center"><sub>Hecho por <b>Pau Marti</b> · <a href="https://github.com/CarolusDevTeam">Carolus AI</a>. Si te resulta útil, una estrella ayuda a que otros lo encuentren.</sub></p>
