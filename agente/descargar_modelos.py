"""Se ejecuta al construir la imagen: deja Whisper y la voz de Piper dentro.
Así el agente funciona sin internet una vez construido."""
import os
import urllib.request

from faster_whisper import download_model

MODELOS = "/modelos"
WHISPER = os.environ.get("WHISPER_MODELO", "small")
VOZ = os.environ.get("VOZ", "es_ES-sharvard-medium")

print(f"Descargando Whisper '{WHISPER}'...")
download_model(WHISPER, output_dir=f"{MODELOS}/whisper")

# es_ES-sharvard-medium -> es/es_ES/sharvard/medium/
idioma, nombre, calidad = VOZ.split("-")
base = (f"https://huggingface.co/rhasspy/piper-voices/resolve/main/"
        f"{idioma.split('_')[0]}/{idioma}/{nombre}/{calidad}/{VOZ}")
os.makedirs(f"{MODELOS}/piper", exist_ok=True)
for ext in (".onnx", ".onnx.json"):
    print(f"Descargando voz {VOZ}{ext}...")
    urllib.request.urlretrieve(base + ext, f"{MODELOS}/piper/{VOZ}{ext}")
print("Modelos listos.")
