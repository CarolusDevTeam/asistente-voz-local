FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Modelos de voz dentro de la imagen: después no hace falta internet
ARG WHISPER_MODELO=small
ARG VOZ=es_ES-sharvard-medium
ENV WHISPER_MODELO=${WHISPER_MODELO} VOZ=${VOZ}
COPY descargar_modelos.py .
RUN python descargar_modelos.py

# La librería del navegador se sirve desde aquí, no desde un CDN
ARG LIVEKIT_CLIENT=2.24.0
ADD https://cdn.jsdelivr.net/npm/livekit-client@${LIVEKIT_CLIENT}/dist/livekit-client.umd.js /app/estatico/livekit-client.umd.js

COPY . .
CMD ["python", "agente.py", "start"]
