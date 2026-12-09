<p align="center"><img src="assets/banner-en.svg" alt="asistente-voz-local" width="100%"></p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-Apache%202.0-d9b26b?style=flat-square&labelColor=1b2340" alt="License: Apache 2.0"></a>
  <img src="https://img.shields.io/badge/runs-offline-d9b26b?style=flat-square&labelColor=1b2340" alt="Runs offline">
  <img src="https://img.shields.io/badge/docker-compose-d9b26b?style=flat-square&labelColor=1b2340" alt="Docker Compose">
  <a href="https://github.com/CarolusDevTeam/asistente-voz-local/stargazers"><img src="https://img.shields.io/github/stars/CarolusDevTeam/asistente-voz-local?style=flat-square&labelColor=1b2340&color=d9b26b" alt="Stars"></a>
  <img src="https://img.shields.io/github/last-commit/CarolusDevTeam/asistente-voz-local?style=flat-square&labelColor=1b2340&color=d9b26b" alt="Last commit">
</p>

<p align="center"><b>English</b> · <a href="README.es.md">Español</a></p>

<p align="center"><a href="#quick-start">Quick start</a> · <a href="#what-it-does">What it does</a> · <a href="#how-it-works">How it works</a> · <a href="#personalities">Personalities</a> · <a href="#configuration">Configuration</a></p>

<table>
<tr>
<td width="50%" valign="top">

### 🔒 Nothing leaves your machine
Speech, model, voice and documents run locally. No API keys, no accounts.

</td>
<td width="50%" valign="top">

### 🗣️ Talks like a person
Knows when you've finished, and you can interrupt it mid-sentence. A cough doesn't count.

</td>
</tr>
<tr>
<td width="50%" valign="top">

### 📄 Answers from your files
Drop a PDF mid-call. Every answer that used it shows the source.

</td>
<td width="50%" valign="top">

### 🧠 Remembers, honestly
Each memory must quote your exact words, checked by code before saving.

</td>
</tr>
</table>

A voice assistant you talk to from your browser, where everything runs on your own machine: speech recognition, the language model, the voice, your documents. No API keys, no accounts, no audio leaving the computer.

![The receptionist personality answering from a document, with the source shown under the reply](assets/demo.png)

<sub>A real exchange from the end-to-end test: the receptionist answers from the sample bakery document and shows where the answer came from.</sub>

## Quick start

You need Docker with Compose and about 8 GB of free RAM. A GPU is optional.

```bash
git clone https://github.com/CarolusDevTeam/asistente-voz-local.git
cd asistente-voz-local
docker compose up -d
```

Open http://localhost:8088, press **Empezar**, allow the microphone and start talking.

The first run builds the image and downloads about 2 GB of models, which takes around five minutes. Follow it with `docker compose logs -f modelos`.

## What it does

**Holds a real conversation.** It notices when you have finished speaking, and you can cut it off mid-sentence: it stops, listens, and answers the new question. A cough or a door closing does not count as an interruption; it carries on where it was.

**Answers from your documents and says which one.** Drop a PDF, Markdown or text file onto the page, even halfway through a call, and the next answer can use it. Each reply that used a document carries a tag with the file name; hover over it to see the exact passage.

**Comes with three personalities, and a new one is a text file.** A general assistant, a receptionist for a small business (the example is a made-up bakery) and a job interviewer you can rehearse with by uploading the job offer and your CV. Each has its own voice, pacing, documents and memory.

**Remembers you, without making things up.** After each call it writes down what is worth keeping: your name, your preferences, what was left pending. Every memory has to quote your exact words, and the code checks that you actually said them before saving anything. You can see and wipe what it knows from the page.

## Why local

| | This project | Cloud voice assistants |
|---|---|---|
| Where your voice goes | Your machine | The provider's servers |
| Your documents | Never leave the disk | Uploaded |
| Cost per minute | Electricity | Metered per token or minute |
| Works without internet | Yes, once the models are downloaded | No |
| Time to first word | 1-2 s with a GPU, ~5 s on CPU | Usually faster |

It is slower than the big hosted models and a small model on CPU is not as sharp. In exchange, it can sit inside a clinic, an office or a classroom where audio simply cannot leave the building.

## How it works

![Browser, LiveKit, Whisper, bge-m3, Ollama and Piper, all inside your machine](assets/arquitectura-en.svg)

| Piece | Role | What it uses |
|---|---|---|
| Transport | Low-latency audio between browser and agent (WebRTC) | [LiveKit](https://github.com/livekit/livekit) server and [Agents](https://github.com/livekit/agents) 1.8 |
| Turn detection | Knows when you start and stop talking | Silero VAD |
| Ears | Speech to text | [faster-whisper](https://github.com/SYSTRAN/faster-whisper) `small`, int8 on CPU |
| Memory for documents | Chunking, embeddings, search | `bge-m3` on Ollama |
| Brain | Writes the reply | Any [Ollama](https://ollama.com) model, `qwen2.5:1.5b` by default |
| Voice | Text to speech | [Piper](https://github.com/rhasspy/piper), Spanish voice `sharvard` (female and male) |

Five containers, one `docker compose up`. The [project guide](GUIA.md) (in Spanish) walks through every file, the request flow and where each millisecond goes.

## Personalities

Pick one at the top of the page:

| Personality | For | Try saying |
|---|---|---|
| Asistente | Chatting and asking about your documents | *"Resúmeme el documento que te acabo de subir"* |
| Recepcionista | Answering a small business's customers | *"¿A qué hora abrís los domingos?"* |
| Entrevistador de trabajo | Practising a job interview | *"Ya he terminado, ¿qué tal lo he hecho?"* |

Each one is a folder under `personalidades/`:

```
personalidades/recepcionista/
├── personalidad.md      how it behaves
└── documentos/          what it knows
```

To add one, copy a folder, rename it (lowercase, no spaces) and edit `personalidad.md`:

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

## Configuration

Copy `.env.example` to `.env`, change what you need and run `docker compose up -d` again.

| Variable | What it does | Default |
|---|---|---|
| `LLM_MODELO` | Ollama model that writes the replies | `qwen2.5:1.5b` |
| `EMBED_MODELO` | Model used to search your documents | `bge-m3` |
| `PERSONALIDAD_POR_DEFECTO` | Personality used when none is chosen | `asistente` |
| `WEB_PUERTO` | Web port | `8088` |

Picking a model:

| Your machine | `LLM_MODELO` | Wait before it starts answering |
|---|---|---|
| No GPU (laptop or plain server) | `qwen2.5:1.5b` | ~5 s |
| No GPU, smarter answers | `qwen2.5:3b` | ~6-7 s |
| NVIDIA GPU | `qwen2.5:7b`, `gemma3:12b`... | 1-2 s (estimated) |

CPU timings were measured on a 20-core server. With an NVIDIA GPU (requires `nvidia-container-toolkit`):

```bash
docker compose -f docker-compose.yml -f docker-compose.gpu.yml up -d
```

## Using it from another machine

By default it only listens on `localhost`, which is the safe choice. If it runs on a server, the simplest route is an SSH tunnel from your laptop:

```bash
ssh -L 8088:localhost:8088 -L 7880:localhost:7880 -L 7881:localhost:7881 user@server
```

Then open http://localhost:8088 on the laptop. Audio travels over TCP 7881 inside the tunnel.

Exposing it to a network takes more care. The page has no login, and anyone who reaches it can upload and delete documents, so put an authenticating proxy in front. Browsers only allow the microphone on `localhost` or over HTTPS, so that proxy also needs a certificate (Caddy does both). Then set `ESCUCHAR_EN=0.0.0.0`, `NODE_IP=<server IP>`, a random `LIVEKIT_API_SECRET` (`openssl rand -hex 32`) and `LIVEKIT_URL_PUBLICA=wss://your-domain`.

## Testing

```bash
docker compose --profile prueba run --rm prueba
```

The test joins rooms the way a browser does and actually speaks to the assistant with synthesised audio. It checks five things:

1. Each personality greets with its own line.
2. The receptionist understands the question, answers with the fact from the document, is audible, and sends the source to the page.
3. A document uploaded mid-call is used in the next answer.
4. When interrupted, it stops and answers the new question.
5. After you say your name and hang up, the next call greets you by name, and it never invents memories for someone who said nothing.

Run a subset with `-e ESCENARIOS=2,5`.

## Troubleshooting

**Connects but there is no sound.** Almost always WebRTC networking. Check that ports 7880, 7881 and 7882/udp are free (`docker compose logs livekit`). If you changed ports, they must match inside and outside the container.

**"Sin permiso para usar el micrófono".** The browser blocked the microphone. Allow it from the padlock in the address bar. Over a plain IP without HTTPS there is no way around it: use `localhost` or the tunnel.

**Slow replies.** `docker compose logs agente | grep tiempos` prints one line per reply showing where the time went. If it is the language model (`llm_node_ttft`), use a smaller model or the GPU.

**Mixes up facts.** Small models do this, especially when one passage holds several similar facts (opening hours for different days, say). The source tag shows exactly what the model was given. A bigger model helps, and so does writing documents with one fact per sentence.

## Language

The interface, the bundled personalities and the voice are Spanish. Whisper and Piper cover many other languages; switching means changing the `VOZ` build argument in `agente/Dockerfile` and `IDIOMA` in `agente/voz.py`. Other languages have not been tested yet, and pull requests are welcome.

## More from Carolus

🩺 **[medico-servidores](https://github.com/CarolusDevTeam/medico-servidores)**: A Claude Code plugin that gives your Linux server a check-up and explains what's wrong in plain language.

## License

[Apache 2.0](LICENSE) © 2026 Pau Marti. The models carry their own licences: Whisper (MIT), Piper and the `sharvard` voice (MIT / CC BY), Qwen2.5 (Apache 2.0 for 1.5B and 7B, research licence for 3B) and bge-m3 (MIT).

---

<p align="center">
  <a href="https://github.com/CarolusDevTeam"><picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/carolus-logo-blanco.svg">
    <img src="assets/carolus-logo.svg" alt="Carolus AI" width="200">
  </picture></a>
</p>

<p align="center"><sub>Made by <b>Pau Marti</b> · <a href="https://github.com/CarolusDevTeam">Carolus AI</a>. If it is useful to you, a star helps others find it.</sub></p>
