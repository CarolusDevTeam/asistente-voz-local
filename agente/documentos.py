"""Búsqueda en documentos (RAG), en local.

Cada personalidad tiene su carpeta de documentos (.md, .txt, .pdf). Cada documento
se parte en trozos y se calcula el embedding de cada trozo con Ollama.

La caché es UN ARCHIVO POR DOCUMENTO (por el hash de su contenido), en
/datos/embeddings/. Así la web (que indexa al subir) y el agente (que indexa lo
que falte) nunca escriben el mismo archivo, y un documento que no cambia no se
vuelve a calcular nunca.

ponytail: los vectores se buscan con numpy en memoria. Para unos cientos de
documentos va sobrado (milisegundos). Con decenas de miles habría que pasar a
una base vectorial (Qdrant, pgvector).
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
from pathlib import Path

import aiohttp
import numpy as np

log = logging.getLogger("agente.documentos")

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://ollama:11434")
MODELO = os.getenv("EMBED_MODELO", "bge-m3")
CACHE = Path(os.getenv("CACHE_EMBEDDINGS", "/datos/embeddings"))
TROZO = int(os.getenv("RAG_TROZO", "700"))           # caracteres por trozo
PARECIDO_MIN = float(os.getenv("RAG_PARECIDO_MIN", "0.45"))
RESULTADOS = int(os.getenv("RAG_RESULTADOS", "3"))
EXTENSIONES = (".md", ".txt", ".pdf")


def leer(ruta: Path) -> str:
    if ruta.suffix.lower() == ".pdf":
        from pypdf import PdfReader
        return "\n\n".join(p.extract_text() or "" for p in PdfReader(ruta).pages)
    return ruta.read_text(encoding="utf-8", errors="replace")


def trocear(texto: str, maximo: int = TROZO) -> list[str]:
    """Junta párrafos hasta ~maximo caracteres; un párrafo más largo se parte por frases."""
    trozos, actual = [], ""
    for parrafo in (p.strip() for p in texto.split("\n\n")):
        if not parrafo:
            continue
        piezas = [parrafo] if len(parrafo) <= maximo else parrafo.replace(". ", ".\n").split("\n")
        for pieza in piezas:
            if actual and len(actual) + len(pieza) > maximo:
                trozos.append(actual)
                actual = ""
            actual = f"{actual}\n{pieza}".strip()
    if actual:
        trozos.append(actual)
    return trozos


async def embeddings(textos: list[str]) -> list[list[float]]:
    async with aiohttp.ClientSession() as s:
        async with s.post(f"{OLLAMA_URL}/api/embed", json={"model": MODELO, "input": textos},
                          timeout=aiohttp.ClientTimeout(total=600)) as r:
            r.raise_for_status()
            return (await r.json())["embeddings"]


async def indexar(ruta: Path) -> dict:
    """Trozos y vectores de un documento, desde la caché o calculándolos."""
    datos = ruta.read_bytes()
    clave = hashlib.sha256(MODELO.encode() + b"\n" + datos).hexdigest()
    cache = CACHE / f"{clave}.json"
    if cache.exists():
        return json.loads(cache.read_text())
    trozos = trocear(leer(ruta))
    vectores = []
    for i in range(0, len(trozos), 32):
        vectores += await embeddings(trozos[i:i + 32])
    indice = {"trozos": trozos, "vectores": vectores}
    CACHE.mkdir(parents=True, exist_ok=True)
    tmp = cache.with_suffix(".tmp")
    tmp.write_text(json.dumps(indice))
    tmp.replace(cache)   # atómico: nadie lee un archivo a medio escribir
    log.info("Indexado %s: %d trozos", ruta.name, len(trozos))
    return indice


def archivos(carpeta: Path) -> list[Path]:
    if not carpeta.is_dir():
        return []
    return sorted(r for r in carpeta.rglob("*") if r.is_file() and r.suffix.lower() in EXTENSIONES)


class Documentos:
    def __init__(self, carpeta: Path) -> None:
        self.carpeta = carpeta
        self.trozos: list[tuple[str, str]] = []   # (archivo, texto)
        self.matriz = np.zeros((0, 1), dtype=np.float32)
        self._firma: tuple = ()

    def firma(self) -> tuple:
        """Cambia si se añade, borra o modifica algún documento. Es barato: solo hace stat."""
        return tuple((r.name, r.stat().st_mtime_ns, r.stat().st_size) for r in archivos(self.carpeta))

    async def cargar(self) -> None:
        firma = self.firma()
        trozos, vectores = [], []
        for ruta in archivos(self.carpeta):
            try:
                indice = await indexar(ruta)
            except Exception as e:   # un PDF roto no debe tumbar al agente
                log.warning("No he podido leer %s: %s", ruta.name, e)
                continue
            trozos += [(ruta.name, t) for t in indice["trozos"]]
            vectores += indice["vectores"]
        self.trozos = trozos
        if vectores:
            m = np.array(vectores, dtype=np.float32)
            self.matriz = m / np.linalg.norm(m, axis=1, keepdims=True)
        self._firma = firma
        log.info("Documentos de %s: %d trozos de %d archivos", self.carpeta.name or self.carpeta,
                 len(trozos), len({a for a, _ in trozos}))

    async def buscar(self, pregunta: str) -> list[tuple[str, str, float]]:
        # Si han subido o borrado algo durante la conversación, se nota en el siguiente turno
        if self.firma() != self._firma:
            await self.cargar()
        if not self.trozos or not pregunta.strip():
            return []
        q = np.array((await embeddings([pregunta]))[0], dtype=np.float32)
        parecidos = self.matriz @ (q / np.linalg.norm(q))
        mejores = np.argsort(-parecidos)[:RESULTADOS]
        return [(*self.trozos[i], float(parecidos[i])) for i in mejores if parecidos[i] >= PARECIDO_MIN]


if __name__ == "__main__":   # comprobación rápida del troceado
    t = trocear("A" * 300 + "\n\n" + "B" * 300 + "\n\n" + "C" * 300, maximo=700)
    assert len(t) == 2 and t[0].startswith("A") and t[1].startswith("C"), t
    largo = trocear(". ".join(["frase de prueba"] * 100), maximo=200)
    assert all(len(x) <= 200 for x in largo), [len(x) for x in largo]
    print("troceado ok")
