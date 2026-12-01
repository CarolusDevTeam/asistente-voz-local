"""Personalidades: cada una es una carpeta en /personalidades/<id>/ con

    personalidad.md   cabecera con los ajustes + instrucciones en texto libre
    documentos/       lo que sabe (opcional)

Cabecera (entre líneas ---), todas las claves opcionales:

    ---
    nombre: Recepcionista
    descripcion: Atiende a los clientes con la información de tu negocio
    saludo: ¡Hola! ¿En qué te puedo ayudar?
    voz: F            (F o M)
    pausa: 0.5        (segundos de silencio para dar la frase por acabada)
    documentos: si    (si/no: si usa y se le pueden subir documentos)
    ---
    Eres la recepcionista de...
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path

RAIZ = Path(os.getenv("PERSONALIDADES", "/personalidades"))
ID_VALIDO = re.compile(r"^[a-z0-9][a-z0-9-]{0,40}$")


@dataclass
class Personalidad:
    id: str
    nombre: str
    descripcion: str
    saludo: str
    voz: str
    pausa: float
    con_documentos: bool
    instrucciones: str

    @property
    def carpeta_documentos(self) -> Path:
        return RAIZ / self.id / "documentos"

    def publica(self) -> dict:
        return {"id": self.id, "nombre": self.nombre, "descripcion": self.descripcion,
                "documentos": self.con_documentos}


def _leer(carpeta: Path) -> Personalidad:
    texto = (carpeta / "personalidad.md").read_text(encoding="utf-8")
    ajustes: dict[str, str] = {}
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n?", texto, re.S)
    if m:
        for linea in m.group(1).splitlines():
            if ":" in linea:
                k, v = (x.strip() for x in linea.split(":", 1))
                k = k.lower()
                # "# ..." al final es un comentario, salvo en los textos libres
                ajustes[k] = v if k in ("saludo", "descripcion", "nombre") else v.split("#")[0].strip()
        texto = texto[m.end():]
    return Personalidad(
        id=carpeta.name,
        nombre=ajustes.get("nombre", carpeta.name.replace("-", " ").capitalize()),
        descripcion=ajustes.get("descripcion", ""),
        saludo=ajustes.get("saludo", os.getenv("SALUDO", "¡Hola! ¿En qué te ayudo?")),
        voz=ajustes.get("voz", os.getenv("VOZ_HABLANTE", "F")).upper(),
        pausa=float(ajustes.get("pausa", os.getenv("PAUSA_FIN_TURNO", "0.5"))),
        con_documentos=ajustes.get("documentos", "si").lower() in ("si", "sí", "yes", "true", "1"),
        instrucciones=texto.strip(),
    )


def todas() -> list[Personalidad]:
    if not RAIZ.is_dir():
        return []
    return [_leer(c) for c in sorted(RAIZ.iterdir())
            if ID_VALIDO.match(c.name) and (c / "personalidad.md").is_file()]


def una(id_: str) -> Personalidad | None:
    if not ID_VALIDO.match(id_ or "") or not (RAIZ / id_ / "personalidad.md").is_file():
        return None
    return _leer(RAIZ / id_)


if __name__ == "__main__":   # comprobación de la cabecera
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        RAIZ = Path(d)
        (RAIZ / "prueba").mkdir()
        (RAIZ / "prueba" / "personalidad.md").write_text(
            "---\nnombre: Probador\nsaludo: Hola: ¿qué tal? #1\nvoz: m\npausa: 0.8  # lento\ndocumentos: no\n---\nEres un probador.\n")
        p = una("prueba")
        assert p and p.nombre == "Probador" and p.voz == "M" and p.pausa == 0.8, p
        assert p.saludo == "Hola: ¿qué tal? #1" and not p.con_documentos, p
        assert p.instrucciones == "Eres un probador."
        assert una("../etc") is None and una("NO") is None and una("") is None
        assert [x.id for x in todas()] == ["prueba"]
        print("personalidades ok")
