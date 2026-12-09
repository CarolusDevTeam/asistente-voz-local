<p align="center"><img src="assets/banner-en.svg" alt="asistente-voz-local" width="100%"></p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-Apache%202.0-d9b26b?style=flat-square&labelColor=1b2340" alt="License: Apache 2.0"></a>
  <img src="https://img.shields.io/badge/runs-offline-d9b26b?style=flat-square&labelColor=1b2340" alt="Runs offline">
  <img src="https://img.shields.io/badge/docker-compose-d9b26b?style=flat-square&labelColor=1b2340" alt="Docker Compose">
  <a href="https://github.com/CarolusDevTeam/asistente-voz-local/stargazers"><img src="https://img.shields.io/github/stars/CarolusDevTeam/asistente-voz-local?style=flat-square&labelColor=1b2340&color=d9b26b" alt="Stars"></a>
  <img src="https://img.shields.io/github/last-commit/CarolusDevTeam/asistente-voz-local?style=flat-square&labelColor=1b2340&color=d9b26b" alt="Last commit">
</p>

<p align="center"><b>English</b> · <a href="README.es.md">Español</a></p>

<p align="center"><a href="#in-plain-words">In plain words</a> · <a href="#try-it">Try it</a> · <a href="#what-it-can-do">What it can do</a> · <a href="#personalities">Personalities</a> · <a href="#for-the-technical-folks">For the technical folks</a></p>

<table>
<tr>
<td width="50%" valign="top">

### 🔒 Nothing leaves your computer
Your voice, your documents and the AI itself all stay on your machine. No accounts, no subscriptions.

</td>
<td width="50%" valign="top">

### 🗣️ Talks like a person
It notices when you have finished speaking, and you can interrupt it mid-sentence. A cough does not count.

</td>
</tr>
<tr>
<td width="50%" valign="top">

### 📄 Answers from your own files
Drop a PDF onto the page, even mid-conversation. Every answer that used it shows where it came from.

</td>
<td width="50%" valign="top">

### 🧠 Remembers you, honestly
It only remembers things you actually said, word for word. It cannot invent memories about you.

</td>
</tr>
</table>

## In plain words

It is a **voice assistant you talk to from your web browser**, like talking to Siri or Alexa, but with one big
difference: **everything happens on your own computer**. Understanding your voice, thinking of an answer, speaking it
back and reading your documents never leaves the machine. Nothing is sent to an internet company.

That makes it useful wherever conversations cannot leave the building: a clinic, a law office, a classroom, or simply
anyone who would rather keep their conversations private.

![The receptionist personality answering from a document, with the source shown under the reply](assets/demo.png)

<sub>A real conversation from our automatic tests: the "receptionist" answers using the sample bakery document and shows
which part of the document the answer came from.</sub>

## Try it

You need **Docker**, a free program that runs ready-made software packages ([get it here](https://docs.docker.com/get-docker/)),
and about 8 GB of free memory. A graphics card (GPU) makes it faster but is not required.

```bash
git clone https://github.com/CarolusDevTeam/asistente-voz-local.git
cd asistente-voz-local
docker compose up -d
```

Then open http://localhost:8088, press **Empezar** (start), allow the microphone and start talking.

The first time, it downloads about 2 GB of AI models, which takes around five minutes. You can follow the progress
with `docker compose logs -f modelos`.

## What it can do

**Hold a real conversation.** It notices when you stop talking, and if you interrupt, it stops, listens and answers
your new question. A cough or a door closing does not count as an interruption.

**Answer from your documents and say which one.** Drop a PDF, Markdown or text file onto the page, even halfway through
a conversation, and its next answer can use it. Each answer that used a document shows the file name; hover over it to
see the exact passage.

**Wear different hats.** It comes with three personalities: a general assistant, a receptionist for a small business
(the example is a made-up bakery) and a job interviewer you can practise with by uploading a job offer and your CV.
Creating a new one only takes a text file.

**Remember you, without making things up.** After each conversation it notes down what is worth keeping: your name,
your preferences, what was left pending. Every memory must quote your exact words, and the program checks that you
really said them before saving anything. You can see and delete what it knows from the page.

## Why run it on your own computer

| | This project | Cloud voice assistants |
|---|---|---|
| Where your voice goes | Stays on your computer | To the provider's servers |
| Your documents | Never leave your disk | Uploaded |
| Cost | Just electricity | Pay per minute or per use |
| Works without internet | Yes, once the models are downloaded | No |
| How fast it starts answering | 1–2 s with a graphics card, ~5 s without | Usually faster |

To be honest about the trade-off: it is slower than the big online assistants, and a small AI model running without a
graphics card is not as sharp. In exchange, your conversations stay yours.

## Personalities

Pick one at the top of the page:

| Personality | Good for | Try saying |
|---|---|---|
| Asistente | Chatting and asking about your documents | *"Resúmeme el documento que te acabo de subir"* |
| Recepcionista | Answering a small business's customers | *"¿A qué hora abrís los domingos?"* |
| Entrevistador de trabajo | Practising for a job interview | *"Ya he terminado, ¿qué tal lo he hecho?"* |

The bundled personalities speak Spanish (see [Language](#language)).

---

## For the technical folks

From here on, details for whoever installs, configures or extends it.

### How it works

![Browser, LiveKit, Whisper, bge-m3, Ollama and Piper, all inside your machine](assets/arquitectura-en.svg)

| Piece | What it does | What it uses |
|---|---|---|
| Transport | Low-latency audio between the browser and the assistant (WebRTC) | [LiveKit](https://github.com/livekit/livekit) server and [Agents](https://github.com/livekit/agents) 1.8 |
| Turn detection | Knows when you start and stop talking | Silero VAD |
| Ears | Speech to text | [faster-whisper](https://github.com/SYSTRAN/faster-whisper) `small`, int8 on CPU |
| Document search | Splits documents into chunks, turns them into numbers and searches them | `bge-m3` on Ollama |
| Brain | Writes the reply | Any [Ollama](https://ollama.com) model, `qwen2.5:1.5b` by default |
| Voice | Text to speech | [Piper](https://github.com/rhasspy/piper), Spanish voice `sharvard` (female and male) |

Five containers, one `docker compose up`. The [project guide](GUIA.md) (in Spanish) walks through every file, the flow
of a request and where each millisecond goes.

### Creating a personality

Each one is a folder under `personalidades/`:

```
personalidades/recepcionista/
├── personalidad.md      how it behaves
└── documentos/          what it knows
```

Copy a folder, rename it (lowercase, no spaces) and edit `personalidad.md`:

```markdown
---
nombre: Profe de historia
descripcion: Explains history like a chat at the bar
saludo: ¡Buenas! ¿De qué época quieres que hablemos?
voz: M          # F (female) or M (male)
pausa: 0.6      # seconds of silence before your turn counts as finished
documentos: si  # whether it can use documents
---
Eres un profesor de historia apasionado y divertido...
```

Reload the page and it is there. Nothing to restart.

### Configuration

Copy `.env.example` to `.env`, change what you need and run `docker compose up -d` again.

| Variable | What it does | Default |
|---|---|---|
| `LLM_MODELO` | Ollama model that writes the replies | `qwen2.5:1.5b` |
| `EMBED_MODELO` | Model used to search your documents | `bge-m3` |
| `PERSONALIDAD_POR_DEFECTO` | Personality used when none is chosen | `asistente` |
| `WEB_PUERTO` | Web port | `8088` |

Choosing a model:

| Your machine | `LLM_MODELO` | Wait before it starts answering |
|---|---|---|
| No GPU (laptop or plain server) | `qwen2.5:1.5b` | ~5 s |
| No GPU, smarter answers | `qwen2.5:3b` | ~6–7 s |
| NVIDIA GPU | `qwen2.5:7b`, `gemma3:12b`… | 1–2 s (estimated) |

CPU timings were measured on a 20-core server. With an NVIDIA GPU (requires `nvidia-container-toolkit`):

```bash
docker compose -f docker-compose.yml -f docker-compose.gpu.yml up -d
```

### Using it from another machine

By default it only listens on `localhost`, which is the safe choice. If it runs on a server, the simplest route is an
SSH tunnel from your laptop:

```bash
ssh -L 8088:localhost:8088 -L 7880:localhost:7880 -L 7881:localhost:7881 user@server
```

Then open http://localhost:8088 on the laptop. Audio travels over TCP 7881 inside the tunnel.

Opening it up to a network takes more care. The page has no login, and anyone who reaches it can upload and delete
documents, so put a proxy with authentication in front. Browsers only allow the microphone on `localhost` or over
HTTPS, so that proxy also needs a certificate (Caddy does both). Then set `ESCUCHAR_EN=0.0.0.0`,
`NODE_IP=<server IP>`, a random `LIVEKIT_API_SECRET` (`openssl rand -hex 32`) and
`LIVEKIT_URL_PUBLICA=wss://your-domain`.

### Testing

```bash
docker compose --profile prueba run --rm prueba
```

The test joins conversations the way a browser does and actually speaks to the assistant with synthesised audio. It
checks five things:

1. Each personality greets with its own line.
2. The receptionist understands the question, answers with the fact from the document, can be heard, and sends the
   source to the page.
3. A document uploaded mid-conversation is used in the next answer.
4. When interrupted, it stops and answers the new question.
5. After you say your name and hang up, the next conversation greets you by name, and it never invents memories for
   someone who said nothing.

Run only some of them with `-e ESCENARIOS=2,5`.

### Troubleshooting

**It connects but there is no sound.** Almost always a networking issue. Check that ports 7880, 7881 and 7882/udp are
free (`docker compose logs livekit`). If you changed ports, they must match inside and outside the container.

**"Sin permiso para usar el micrófono".** The browser blocked the microphone. Allow it from the padlock in the address
bar. Over a plain IP address without HTTPS there is no way around it: use `localhost` or the tunnel.

**Slow replies.** `docker compose logs agente | grep tiempos` prints one line per reply showing where the time went. If
it is the AI model (`llm_node_ttft`), use a smaller model or a graphics card.

**It mixes up facts.** Small models do this, especially when one passage holds several similar facts (opening hours for
different days, for example). The source shown under each answer tells you exactly what the model was given. A bigger
model helps, and so does writing documents with one fact per sentence.

### Language

The page, the bundled personalities and the voice are in Spanish. Whisper and Piper cover many other languages;
switching means changing the `VOZ` build argument in `agente/Dockerfile` and `IDIOMA` in `agente/voz.py`. Other
languages have not been tested yet, and contributions are welcome.

### Glossary

| Term | Meaning here |
|---|---|
| **AI model (LLM)** | The program that understands and writes text. Here it runs on your computer through Ollama |
| **Speech to text / text to speech** | Turning your voice into text, and the reply back into voice |
| **Docker** | A free tool that runs ready-made software packages the same way on any computer |
| **GPU** | A graphics card. AI runs much faster on one, but it is optional |
| **localhost** | Your own computer, as seen from your own browser |

## More from Carolus

🩺 **[medico-servidores](https://github.com/CarolusDevTeam/medico-servidores)**: a check-up for Linux servers, explained
in plain language by Claude Code.

## License

[Apache 2.0](LICENSE) © 2026 Pau Marti. The AI models have their own licences: Whisper (MIT), Piper and the `sharvard`
voice (MIT / CC BY), Qwen2.5 (Apache 2.0 for 1.5B and 7B, research licence for 3B) and bge-m3 (MIT).

---

<p align="center">
  <a href="https://github.com/CarolusDevTeam"><picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/carolus-logo-blanco.svg">
    <img src="assets/carolus-logo.svg" alt="Carolus AI" width="200">
  </picture></a>
</p>

<p align="center"><sub>Made by <b>Pau Marti</b> · <a href="https://github.com/CarolusDevTeam">Carolus AI</a>. If it is useful to you, a star helps others find it.</sub></p>
