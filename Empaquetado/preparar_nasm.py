"""Prepara NASM 3.02 Win64 desde el ZIP oficial fijado para la distribución.

No instala NASM en el sistema, no modifica PATH y no ejecuta el contenido
del archivo. El spec invoca esta función antes de empaquetar.
"""
from hashlib import sha256
from pathlib import Path, PurePosixPath
from zipfile import ZipFile
import sys

VERSION = "3.02"
ARCHIVO = "nasm-3.02-win64.zip"
URL = "https://www.nasm.us/pub/nasm/releasebuilds/3.02/win64/nasm-3.02-win64.zip"
SHA256 = "161d0bfaff53c2f9e9f3e69fd0672323ebabafd1268976a5cec11be92a19aee7"
NOMBRES_LICENCIA = {"license", "license.txt", "license.md", "copying", "copying.txt"}


def preparar_nasm(raiz: Path) -> tuple[Path, Path]:
    carpeta = raiz / "Dependencias" / "NASM"
    archivo = carpeta / ARCHIVO
    if not archivo.is_file():
        raise RuntimeError(f"Falta {archivo}. Descarga el ZIP de {URL}")
    if sha256(archivo.read_bytes()).hexdigest() != SHA256:
        raise RuntimeError("El SHA-256 del ZIP de NASM no coincide con la versión fijada.")

    # Solo se leen entradas concretas; nunca se extraen rutas del ZIP
    # directamente al sistema de archivos.
    with ZipFile(archivo) as paquete:
        entradas = [e for e in paquete.infolist() if not e.is_dir()]
        ejecutables = [e for e in entradas if PurePosixPath(e.filename).name.lower() == "nasm.exe"]
        if len(ejecutables) != 1:
            raise RuntimeError("El ZIP debe contener un único nasm.exe.")
        licencias = [e for e in entradas
                     if PurePosixPath(e.filename).name.lower() in NOMBRES_LICENCIA]
        if len(licencias) != 1:
            raise RuntimeError("No se encontró una licencia única en el ZIP oficial de NASM.")
        binario = paquete.read(ejecutables[0])
        licencia = paquete.read(licencias[0])
        if not binario.startswith(b"MZ") or not licencia.strip():
            raise RuntimeError("El ejecutable o la licencia de NASM no son válidos.")

    # Se regeneran a partir del archivo verificado antes de cada build.
    ejecutable = carpeta / "nasm.exe"
    aviso = carpeta / "LICENSE.txt"
    ejecutable.write_bytes(binario)
    aviso.write_bytes(licencia)
    return ejecutable, aviso


if __name__ == "__main__":
    try:
        ejecutable, aviso = preparar_nasm(Path(__file__).resolve().parent.parent)
        print(f"NASM: {ejecutable}")
        print(f"Licencia: {aviso}")
        print(f"SHA-256 del ejecutable: {sha256(ejecutable.read_bytes()).hexdigest()}")
    except (OSError, ValueError, RuntimeError) as error:
        print(str(error), file=sys.stderr)
        sys.exit(1)
