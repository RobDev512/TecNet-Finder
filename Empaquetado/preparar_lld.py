"""Prepara LLD privado para la candidata Windows x64, sin cambiar PATH.

El SHA-256 fija el binario local validado por el proyecto, no es una
certificación independiente de su origen. La publicación requiere revisar
la procedencia y los avisos de la distribución oficial de LLVM.
"""
from hashlib import sha256
from pathlib import Path
import os
import shutil
import sys
import urllib.request

VERSION = "23.1.7"
REVISION = "6532c21545b74e8dbc62183785d397da73e2442e"
SHA256 = "cbd86b9e3f9bfe6793e1433b221ecd9c4363d5811148d1c3276041963ade6b24"
RELEASE = "https://github.com/llvm/llvm-project/releases/tag/llvmorg-23.1.7"
FUENTES = {
    "LLVM-LICENSE.txt": "llvm/LICENSE.TXT",
    "BLAKE3-LICENSE.txt": "llvm/lib/Support/BLAKE3/LICENSE",
}

def verificar_binario(ruta: Path) -> None:
    datos = ruta.read_bytes()
    if sha256(datos).hexdigest() != SHA256 or not datos.startswith(b"MZ"):
        raise RuntimeError("LLD no coincide con el binario Windows x64 fijado.")

def validar_avisos(carpeta: Path) -> None:
    for nombre in (*FUENTES, "PROCEDENCIA.txt"):
        ruta = carpeta / nombre
        if not ruta.is_file() or not ruta.read_bytes().strip():
            raise RuntimeError(f"Falta el aviso {ruta}. Ejecuta preparar_lld.py --obtener.")
    if b"Apache License" not in (carpeta / "LLVM-LICENSE.txt").read_bytes():
        raise RuntimeError("Licencia LLVM no reconocida.")

def preparar_lld(raiz: Path) -> tuple[Path, Path]:
    """Verificación sin red, utilizada por el spec antes de cada build."""
    carpeta = raiz / "Dependencias" / "LLD"
    ejecutable = carpeta / "lld-link.exe"
    avisos = carpeta / "Avisos"
    verificar_binario(ejecutable)
    validar_avisos(avisos)
    return ejecutable, avisos

def obtener_lld(raiz: Path) -> tuple[Path, Path]:
    """Copia el binario instalado y obtiene avisos desde la revisión fijada."""
    if sys.platform != "win32":
        raise RuntimeError("La preparación requiere Windows.")
    origen = Path(os.environ["ProgramFiles"]) / "LLVM" / "bin" / "lld-link.exe"
    verificar_binario(origen)
    carpeta = raiz / "Dependencias" / "LLD"
    avisos = carpeta / "Avisos"
    avisos.mkdir(parents=True, exist_ok=True)
    destino = carpeta / "lld-link.exe"
    if destino.exists():
        verificar_binario(destino)
    else:
        shutil.copy2(origen, destino)
    verificar_binario(destino)
    # Se conservan avisos locales de la distribución oficial, si los hay.
    # No se copian otros binarios de LLVM.
    raiz_llvm = origen.parent.parent
    for ruta in raiz_llvm.rglob("*"):
        if not ruta.is_file():
            continue
        if not ruta.name.lower().startswith(("license", "licence", "notice", "copying", "thirdpartynotice", "third-party")):
            continue
        if ruta.suffix.lower() not in ("", ".txt", ".md", ".rst", ".html"):
            continue
        if ruta.stat().st_size > 5_000_000:
            continue
        relativa = ruta.relative_to(raiz_llvm)
        copia = avisos / "Distribucion" / relativa
        copia.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ruta, copia)
    for nombre, ruta in FUENTES.items():
        url = f"https://raw.githubusercontent.com/llvm/llvm-project/{REVISION}/{ruta}"
        with urllib.request.urlopen(url, timeout=30) as respuesta:
            datos = respuesta.read(1_000_001)
        if not 20 <= len(datos) <= 1_000_000 or b"<html" in datos[:200].lower():
            raise RuntimeError(f"Aviso de licencia inválido: {url}")
        (avisos / nombre).write_bytes(datos)
    (avisos / "PROCEDENCIA.txt").write_text(
        f"LLVM/LLD {VERSION}, binario privado sin modificaciones.\n"
        f"Release oficial: {RELEASE}\nRevision: {REVISION}\n"
        f"SHA-256 del binario local: {SHA256}\n"
        "LLVM/LLD: Apache-2.0 con excepciones LLVM.\n"
        "Los avisos oficiales de la distribucion se conservan si estan disponibles.\n"
        "Comprobar procedencia y avisos adicionales antes de publicar.\n",
        encoding="utf-8")
    return preparar_lld(raiz)

if __name__ == "__main__":
    try:
        raiz = Path(__file__).resolve().parents[1]
        ejecutable, avisos = obtener_lld(raiz) if sys.argv[1:] == ["--obtener"] else preparar_lld(raiz)
        print(f"LLD: {ejecutable}\nSHA-256: {SHA256}\nAvisos: {avisos}")
    except (OSError, ValueError, RuntimeError) as error:
        print(str(error), file=sys.stderr)
        sys.exit(1)
