<p align="center"><img src="assets/banner-es.svg" alt="asistente-voz-local" width="100%"></p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/licencia-Apache%202.0-d9b26b?style=flat-square&labelColor=1b2340" alt="Licencia: Apache 2.0"></a>
  <img src="https://img.shields.io/badge/funciona-sin%20internet-d9b26b?style=flat-square&labelColor=1b2340" alt="Funciona sin internet">
  <img src="https://img.shields.io/badge/docker-compose-d9b26b?style=flat-square&labelColor=1b2340" alt="Docker Compose">
  <a href="https://github.com/CarolusDevTeam/asistente-voz-local/stargazers"><img src="https://img.shields.io/github/stars/CarolusDevTeam/asistente-voz-local?style=flat-square&labelColor=1b2340&color=d9b26b" alt="Estrellas"></a>
  <img src="https://img.shields.io/github/last-commit/CarolusDevTeam/asistente-voz-local?style=flat-square&labelColor=1b2340&color=d9b26b" alt="Último cambio">
</p>

<p align="center"><a href="README.md">English</a> · <b>Español</b></p>

<p align="center"><a href="#en-pocas-palabras">En pocas palabras</a> · <a href="#pruébalo">Pruébalo</a> · <a href="#qué-sabe-hacer">Qué sabe hacer</a> · <a href="#personalidades">Personalidades</a> · <a href="#para-quien-quiera-los-detalles-técnicos">Detalles técnicos</a></p>

<table>
<tr>
<td width="50%" valign="top">

### 🔒 Nada sale de tu ordenador
Tu voz, tus documentos y la propia inteligencia artificial se quedan en tu máquina. Sin cuentas ni suscripciones.

</td>
<td width="50%" valign="top">

### 🗣️ Habla como una persona
Se da cuenta de cuándo has terminado de hablar y puedes cortarle a media frase. Una tos no cuenta.

</td>
</tr>
<tr>
<td width="50%" valign="top">

### 📄 Responde con tus propios archivos
Arrastra un PDF a la página, incluso a mitad de conversación. Cada respuesta que lo use te enseña de dónde ha salido.

</td>
<td width="50%" valign="top">

### 🧠 Te recuerda sin inventar
Solo recuerda lo que de verdad dijiste, palabra por palabra. No puede inventarse recuerdos sobre ti.

</td>
</tr>
</table>

## En pocas palabras

Es un **asistente de voz con el que hablas desde el navegador**, como quien habla con Siri o con Alexa, pero con una
gran diferencia: **todo ocurre en tu propio ordenador**. Entender tu voz, pensar la respuesta, decirla en voz alta y
leer tus documentos: nada sale de la máquina. No se envía nada a ninguna empresa de internet.

Por eso es útil donde las conversaciones no pueden salir del edificio: una clínica, un despacho, un aula, o
simplemente para quien prefiere que sus conversaciones sean privadas.

![La recepcionista contestando a partir de un documento, con la fuente debajo de la respuesta](assets/demo.png)

<sub>Una conversación real de nuestras pruebas automáticas: la «recepcionista» contesta con el documento de ejemplo de la
panadería y enseña de qué parte del documento ha sacado la respuesta.</sub>

## Pruébalo

Necesitas **Docker**, un programa gratuito que ejecuta aplicaciones ya empaquetadas
([se descarga aquí](https://docs.docker.com/get-docker/)), y unos 8 GB de memoria libre. Una tarjeta gráfica (GPU) lo hace
más rápido, pero no es obligatoria.

```bash
git clone https://github.com/CarolusDevTeam/asistente-voz-local.git
cd asistente-voz-local
docker compose up -d
```

Después abre http://localhost:8088, pulsa **Empezar**, permite el micrófono y ponte a hablar.

La primera vez descarga unos 2 GB de modelos de inteligencia artificial, y tarda unos cinco minutos. Puedes ver cómo va
con `docker compose logs -f modelos`.

## Qué sabe hacer

**Mantener una conversación de verdad.** Se da cuenta de cuándo dejas de hablar y, si le interrumpes, se calla, escucha
y responde a lo nuevo. Una tos o un portazo no cuentan como interrupción.

**Responder con tus documentos y decir de cuál.** Arrastra un PDF, un Markdown o un texto a la página, incluso a mitad
de conversación, y la siguiente respuesta ya puede usarlo. Cada respuesta que use un documento muestra el nombre del
archivo; pasa el ratón por encima para ver el fragmento exacto.

**Cambiar de papel.** Trae tres personalidades: un asistente general, una recepcionista para un pequeño negocio (el
ejemplo es una panadería inventada) y un entrevistador de trabajo con el que ensayar subiendo la oferta y tu
currículum. Crear una nueva es escribir un archivo de texto.

**Recordarte sin inventar.** Al acabar cada conversación apunta lo que merece la pena guardar: tu nombre, tus
preferencias, lo que quedó pendiente. Cada recuerdo tiene que citar tus palabras exactas, y el programa comprueba que
de verdad las dijiste antes de guardar nada. Desde la página puedes ver y borrar lo que sabe de ti.

## Por qué en tu propio ordenador

| | Este proyecto | Asistentes de voz en la nube |
|---|---|---|
| Adónde va tu voz | Se queda en tu ordenador | A los servidores del proveedor |
| Tus documentos | No salen de tu disco | Se suben |
| Coste | Solo la luz | Pago por minuto o por uso |
| Funciona sin internet | Sí, una vez descargados los modelos | No |
| Cuánto tarda en empezar a responder | 1–2 s con tarjeta gráfica, ~5 s sin ella | Normalmente menos |

Para ser claros con lo que se pierde: es más lento que los grandes asistentes de internet, y un modelo pequeño sin
tarjeta gráfica no es tan espabilado. A cambio, tus conversaciones son tuyas.

## Personalidades

Se eligen arriba en la página:

| Personalidad | Para qué | Prueba a decir |
|---|---|---|
| Asistente | Charlar y preguntar por tus documentos | *«Resúmeme el documento que te acabo de subir»* |
| Recepcionista | Atender a los clientes de un pequeño negocio | *«¿A qué hora abrís los domingos?»* |
| Entrevistador de trabajo | Ensayar una entrevista | *«Ya he terminado, ¿qué tal lo he hecho?»* |

---

## Para quien quiera los detalles técnicos

A partir de aquí, detalles para quien lo instala, lo configura o lo amplía.

### Cómo funciona por dentro

![Navegador, LiveKit, Whisper, bge-m3, Ollama y Piper, todo dentro de tu máquina](assets/arquitectura-es.svg)

| Pieza | Qué hace | Con qué |
|---|---|---|
| Transporte | Lleva el audio entre el navegador y el asistente sin retrasos (WebRTC) | Servidor [LiveKit](https://github.com/livekit/livekit) y [Agents](https://github.com/livekit/agents) 1.8 |
| Turnos de palabra | Sabe cuándo empiezas y cuándo acabas de hablar | Silero VAD |
| Oído | Pasa la voz a texto | [faster-whisper](https://github.com/SYSTRAN/faster-whisper) `small`, int8 en CPU |
| Búsqueda en documentos | Trocea los documentos, los convierte en números y busca en ellos | `bge-m3` en Ollama |
| Cerebro | Escribe la respuesta | Cualquier modelo de [Ollama](https://ollama.com); por defecto `qwen2.5:1.5b` |
| Voz | Pasa el texto a voz | [Piper](https://github.com/rhasspy/piper), voz española `sharvard` (femenina y masculina) |

Cinco contenedores y un solo `docker compose up`. La [guía del proyecto](GUIA.md) recorre cada archivo, el camino de una
petición y en qué se va cada milisegundo.

### Crear una personalidad

Cada una es una carpeta dentro de `personalidades/`:

```
personalidades/recepcionista/
├── personalidad.md      cómo se comporta
└── documentos/          lo que sabe
```

Copia una carpeta, cámbiale el nombre (minúsculas, sin espacios) y edita `personalidad.md`:

```markdown
---
nombre: Profe de historia
descripcion: Explica historia como una charla en el bar
saludo: ¡Buenas! ¿De qué época quieres que hablemos?
voz: M          # F (femenina) o M (masculina)
pausa: 0.6      # segundos de silencio antes de dar tu turno por terminado
documentos: si  # si puede usar documentos
---
Eres un profesor de historia apasionado y divertido...
```

Recarga la página y ya está. No hay que reiniciar nada.

### Configuración

Copia `.env.example` a `.env`, cambia lo que necesites y vuelve a ejecutar `docker compose up -d`.

| Variable | Qué hace | Por defecto |
|---|---|---|
| `LLM_MODELO` | Modelo de Ollama que escribe las respuestas | `qwen2.5:1.5b` |
| `EMBED_MODELO` | Modelo con el que se busca en tus documentos | `bge-m3` |
| `PERSONALIDAD_POR_DEFECTO` | Personalidad si no se elige ninguna | `asistente` |
| `WEB_PUERTO` | Puerto de la web | `8088` |

Qué modelo elegir:

| Tu máquina | `LLM_MODELO` | Espera hasta que empieza a responder |
|---|---|---|
| Sin GPU (portátil o servidor normal) | `qwen2.5:1.5b` | ~5 s |
| Sin GPU, respuestas más listas | `qwen2.5:3b` | ~6–7 s |
| GPU NVIDIA | `qwen2.5:7b`, `gemma3:12b`… | 1–2 s (estimado) |

Los tiempos sin GPU se midieron en un servidor de 20 núcleos. Con GPU NVIDIA (hace falta `nvidia-container-toolkit`):

```bash
docker compose -f docker-compose.yml -f docker-compose.gpu.yml up -d
```

### Usarlo desde otro equipo

Por defecto solo escucha en `localhost`, que es lo seguro. Si está en un servidor, lo más sencillo es un túnel SSH desde
tu portátil:

```bash
ssh -L 8088:localhost:8088 -L 7880:localhost:7880 -L 7881:localhost:7881 usuario@servidor
```

Y abres http://localhost:8088 en el portátil. El audio viaja por TCP 7881 dentro del túnel.

Abrirlo a una red pide más cuidado. La página no tiene usuario y contraseña, y cualquiera que llegue puede subir y
borrar documentos, así que pon delante un proxy que pida identificarse. Los navegadores solo permiten el micrófono en
`localhost` o con HTTPS, así que ese proxy necesita además un certificado (Caddy hace las dos cosas). Después pon
`ESCUCHAR_EN=0.0.0.0`, `NODE_IP=<IP del servidor>`, un `LIVEKIT_API_SECRET` aleatorio (`openssl rand -hex 32`) y
`LIVEKIT_URL_PUBLICA=wss://tu-dominio`.

### Comprobar que funciona

```bash
docker compose --profile prueba run --rm prueba
```

La prueba entra en las conversaciones como lo haría un navegador y le habla de verdad al asistente con audio
sintetizado. Comprueba cinco cosas:

1. Cada personalidad saluda con su frase.
2. La recepcionista entiende la pregunta, responde con el dato del documento, se le oye y envía la fuente a la página.
3. Un documento subido a mitad de conversación se usa en la respuesta siguiente.
4. Si le interrumpes, se calla y responde a la pregunta nueva.
5. Si dices tu nombre y cuelgas, la siguiente conversación te saluda por tu nombre, y nunca se inventa recuerdos de
   alguien que no dijo nada.

Para lanzar solo algunas: `-e ESCENARIOS=2,5`.

### Problemas típicos

**Conecta pero no se oye nada.** Casi siempre es cosa de la red. Comprueba que los puertos 7880, 7881 y 7882/udp estén
libres (`docker compose logs livekit`). Si cambiaste puertos, tienen que coincidir dentro y fuera del contenedor.

**«Sin permiso para usar el micrófono».** El navegador bloqueó el micrófono. Permítelo desde el candado de la barra de
direcciones. Con una IP sin HTTPS no hay forma: usa `localhost` o el túnel.

**Responde despacio.** `docker compose logs agente | grep tiempos` muestra una línea por respuesta con en qué se fue el
tiempo. Si es el modelo (`llm_node_ttft`), usa uno más pequeño o una tarjeta gráfica.

**Confunde datos.** A los modelos pequeños les pasa, sobre todo cuando un mismo fragmento tiene varios datos parecidos
(horarios de días distintos, por ejemplo). La fuente que aparece bajo cada respuesta te dice exactamente qué recibió el
modelo. Ayuda usar un modelo más grande y escribir los documentos con un dato por frase.

### Idioma

La página, las personalidades incluidas y la voz están en español. Whisper y Piper cubren muchos otros idiomas; cambiar
de idioma es tocar el argumento `VOZ` en `agente/Dockerfile` e `IDIOMA` en `agente/voz.py`. Otros idiomas no se han
probado todavía, y las contribuciones son bienvenidas.

### Pequeño glosario

| Palabra | Qué significa aquí |
|---|---|
| **Modelo de IA (LLM)** | El programa que entiende y escribe texto. Aquí funciona en tu ordenador con Ollama |
| **Voz a texto / texto a voz** | Convertir tu voz en texto, y la respuesta otra vez en voz |
| **Docker** | Una herramienta gratuita que ejecuta aplicaciones empaquetadas igual en cualquier ordenador |
| **GPU** | Una tarjeta gráfica. La IA va mucho más rápida con una, pero es opcional |
| **localhost** | Tu propio ordenador, visto desde tu propio navegador |

## Más de Carolus

🩺 **[medico-servidores](https://github.com/CarolusDevTeam/medico-servidores)**: una revisión médica para servidores
Linux, explicada en lenguaje llano por Claude Code.

## Licencia

[Apache 2.0](LICENSE) © 2026 Pau Marti. Los modelos de IA tienen sus propias licencias: Whisper (MIT), Piper y la voz
`sharvard` (MIT / CC BY), Qwen2.5 (Apache 2.0 en 1.5B y 7B, licencia de investigación en 3B) y bge-m3 (MIT).

---

<p align="center">
  <a href="https://github.com/CarolusDevTeam"><picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/carolus-logo-blanco.svg">
    <img src="assets/carolus-logo.svg" alt="Carolus AI" width="200">
  </picture></a>
</p>

<p align="center"><sub>Hecho por <b>Pau Marti</b> · <a href="https://github.com/CarolusDevTeam">Carolus AI</a>. Si te resulta útil, una estrella ayuda a que otros lo encuentren.</sub></p>
