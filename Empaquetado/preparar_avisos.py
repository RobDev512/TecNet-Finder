"""Prepara los avisos de terceros para la distribucion."""

from pathlib import Path
from importlib.metadata import distribution
from urllib.request import urlopen
from hashlib import sha256
import json
import sys

VERSION_QT = "6.11.1"

FUENTES = {
    "LLD/zlib-1.3.2-LICENSE.txt":
        "https://raw.githubusercontent.com/madler/zlib/v1.3.2/LICENSE",
    "LLD/zstd-1.5.7-LICENSE.txt":
        "https://raw.githubusercontent.com/facebook/zstd/v1.5.7/LICENSE",
    "LLD/libxml2-2.9.12-Copyright.txt":
        "https://raw.githubusercontent.com/GNOME/libxml2/v2.9.12/Copyright",
    "Qt/LGPL-3.0-only.txt":
        "https://raw.githubusercontent.com/qt/qtbase/v6.11.1/LICENSES/LGPL-3.0-only.txt",
    "Qt/GPL-3.0-only.txt":
        "https://raw.githubusercontent.com/qt/qtbase/v6.11.1/LICENSES/GPL-3.0-only.txt",
}

PAQUETES_QT = (
    "PySide6",
    "PySide6-Essentials",
    "PySide6-Addons",
    "shiboken6",
)


def guardar(ruta, datos):
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_bytes(datos)


def obtener_avisos_qt():
    from tempfile import TemporaryDirectory
    from zipfile import ZipFile
    from shutil import copyfileobj
    from pathlib import PurePosixPath

    base = (
        "https://download.qt.io/official_releases/qt/"
        "6.11/6.11.1/submodules/"
    )

    resultado = {}
    fuentes = []

    with TemporaryDirectory(prefix="TNF-AvisosQt-") as temporal:
        for modulo in ("qtbase", "qtsvg", "qtimageformats"):
            nombre = f"{modulo}-everywhere-src-6.11.1.zip"
            url = base + nombre
            destino = Path(temporal) / nombre

            print(f"Obteniendo avisos: {modulo}")

            with urlopen(url, timeout=90) as respuesta:
                with destino.open("wb") as salida:
                    copyfileobj(respuesta, salida)

            cantidad = 0

            with ZipFile(destino) as archivo:
                for entrada in archivo.infolist():
                    if entrada.is_dir():
                        continue

                    ruta = PurePosixPath(entrada.filename)
                    partes = ruta.parts[1:]

                    if not partes or ".." in partes:
                        continue

                    nombre_archivo = ruta.name.lower()

                    es_aviso = (
                        partes[0] == "LICENSES"
                        or nombre_archivo in (
                            "qt_attribution.json", "reuse.toml"
                        )
                        or (
                            nombre_archivo.startswith((
                                "license", "licence", "copying",
                                "copyright", "notice", "patents"
                            ))
                            and ruta.suffix.lower() in (
                                "", ".txt", ".md", ".rst",
                                ".html", ".bsd", ".mit"
                            )
                        )
                    )

                    if es_aviso:
                        relativo = "/".join(partes)
                        clave = f"Qt/Fuentes/{modulo}/{relativo}"
                        resultado[clave] = archivo.read(entrada)
                        cantidad += 1

            if cantidad == 0:
                raise RuntimeError(f"Sin avisos: {modulo}")

            fuentes.append(f"{modulo}: {url}")
            print(f"{modulo}: {cantidad} avisos")

    resultado["Qt/Fuentes/ORIGEN.txt"] = (
        chr(10).join(fuentes) + chr(10)
    ).encode("utf-8")

    return resultado


def obtener_avisos(raiz):
    carpeta = raiz / "Empaquetado" / "AvisosTerceros"

    archivos = {}

    for nombre, url in FUENTES.items():
        with urlopen(url, timeout=60) as respuesta:
            datos = respuesta.read(1_000_001)

        if not 20 <= len(datos) <= 1_000_000:
            raise RuntimeError(f"Aviso invalido: {url}")

        if b"<html" in datos[:200].lower():
            raise RuntimeError(f"Respuesta HTML inesperada: {url}")

        archivos[nombre] = datos

    for paquete in PAQUETES_QT:
        d = distribution(paquete)

        if d.version != VERSION_QT:
            raise RuntimeError(
                f"Version de {paquete} inesperada: {d.version}"
            )

        print(f"{paquete}: {d.version}")
        print("Licencia:", d.metadata.get("License-Expression"))

        for archivo in d.files or []:
            nombre = archivo.name.lower()
            partes = [p.lower() for p in archivo.parts]

            es_aviso = (
                "licenses" in partes
                or nombre.startswith(
                    ("license", "copying", "notice",
                     "copyright", "lgpl", "gpl")
                )
            )

            if not es_aviso:
                continue

            origen = Path(d.locate_file(archivo))

            if origen.is_file():
                relativo = f"Qt/{paquete}/{archivo.as_posix()}"
                archivos[relativo] = origen.read_bytes()

    texto = """TECNET FINDER - AVISOS DE TERCEROS

Esta distribucion utiliza Qt, PySide6 y Shiboken6 6.11.1.

Los componentes aplicables de Qt se distribuyen conforme
a sus licencias de codigo abierto. Se incluyen los textos
GPLv3 y LGPLv3.

Se respetan los derechos de modificacion y sustitucion
de las bibliotecas cubiertas y de ingenieria inversa para
depurar dichas modificaciones, conforme a sus licencias.

Fuentes oficiales correspondientes:

Qt 6.11.1:
https://download.qt.io/official_releases/qt/6.11/6.11.1/single/

PySide6 y Shiboken6 6.11.1:
https://download.qt.io/official_releases/QtForPython/pyside6/PySide6-6.11.1-src/

LLVM y LLD 23.1.7:
https://github.com/llvm/llvm-project/releases/tag/llvmorg-23.1.7

Avisos de terceros de Qt:
https://doc.qt.io/qt-6.11/licenses-used-in-qt.html

Los avisos originales conservan su idioma y contenido.
"""

    archivos.update(obtener_avisos_qt())

    archivos["LEEME.txt"] = texto.encode("utf-8")

    manifiesto = {
        nombre: sha256(datos).hexdigest()
        for nombre, datos in archivos.items()
    }

    for nombre, datos in archivos.items():
        guardar(carpeta / nombre, datos)

    guardar(
        carpeta / "SHA256.json",
        json.dumps(
            manifiesto, indent=2, sort_keys=True
        ).encode("utf-8")
    )

    return preparar_avisos(raiz)


def preparar_avisos(raiz):
    carpeta = raiz / "Empaquetado" / "AvisosTerceros"

    manifiesto = json.loads(
        (carpeta / "SHA256.json").read_text(encoding="utf-8")
    )

    for nombre in (*FUENTES, "LEEME.txt", "Qt/Fuentes/ORIGEN.txt"):
        if nombre not in manifiesto:
            raise RuntimeError(f"Falta el aviso: {nombre}")

    for nombre, esperado in manifiesto.items():
        archivo = carpeta / nombre

        if sha256(archivo.read_bytes()).hexdigest() != esperado:
            raise RuntimeError(f"Aviso modificado: {archivo}")

    for paquete in PAQUETES_QT:
        if distribution(paquete).version != VERSION_QT:
            raise RuntimeError(f"Actualizar avisos de {paquete}")

    return carpeta


if __name__ == "__main__":
    raiz = Path(__file__).resolve().parents[1]

    carpeta = (
        obtener_avisos(raiz)
        if sys.argv[1:] == ["--obtener"]
        else preparar_avisos(raiz)
    )

    print(f"Avisos verificados: {carpeta}")
