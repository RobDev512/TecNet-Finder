"""Prepara NASM 3.02 Win64 desde el ZIP oficial fijado para la distribución.

No instala NASM en el sistema, no modifica PATH y no ejecuta el contenido
del archivo. El spec invoca esta función antes de empaquetar.
"""
from hashlib import sha256  # Importa SHA-256 para comprobar la identidad del paquete de distribución.
from pathlib import Path, PurePosixPath  # Importa rutas locales y rutas POSIX para interpretar nombres internos del ZIP.
from zipfile import ZipFile  # Importa el lector de archivos comprimidos ZIP.
import sys  # Importa las operaciones de salida de error y terminación del script.

VERSION = "3.02"  # Fija la versión de NASM utilizada por el proyecto.
ARCHIVO = "nasm-3.02-win64.zip"  # Define el nombre del ZIP portátil oficial para Windows x64.
URL = "https://www.nasm.us/pub/nasm/releasebuilds/3.02/win64/nasm-3.02-win64.zip"  # Conserva la URL oficial de la versión fijada, para indicar dónde obtenerla.
SHA256 = "161d0bfaff53c2f9e9f3e69fd0672323ebabafd1268976a5cec11be92a19aee7"  # Fija la huella esperada del paquete, no la de un archivo extraído.
NOMBRES_LICENCIA = {"license", "license.txt", "license.md", "copying", "copying.txt"}  # Enumera los nombres de archivo de licencia que se admiten al buscar dentro del ZIP.


def preparar_nasm(raiz: Path) -> tuple[Path, Path]:  # Prepara el binario y su licencia y devuelve sus rutas dentro del proyecto.
    carpeta = raiz / "Dependencias" / "NASM"  # Determina la carpeta privada que se incluirá en la distribución.
    archivo = carpeta / ARCHIVO  # Localiza el ZIP original de la versión de NASM fijada.
    if not archivo.is_file():  # Comprueba que el archivo de distribución fue descargado previamente.
        raise RuntimeError(f"Falta {archivo}. Descarga el ZIP de {URL}")  # Informa la ubicación faltante y la URL de descarga oficial.
    if sha256(archivo.read_bytes()).hexdigest() != SHA256:  # Calcula la huella del ZIP completo y la compara con la huella fijada.
        raise RuntimeError("El SHA-256 del ZIP de NASM no coincide con la versión fijada.")  # Rechaza archivos distintos del paquete cuya identidad se verificó.

    # Solo se leen entradas concretas; nunca se extraen rutas del ZIP
    # directamente al sistema de archivos.
    with ZipFile(archivo) as paquete:  # Abre el paquete verificado mediante un contexto que lo cierra al finalizar.
        entradas = [e for e in paquete.infolist() if not e.is_dir()]  # Enumera solo archivos, omitiendo directorios internos.
        ejecutables = [e for e in entradas if PurePosixPath(e.filename).name.lower() == "nasm.exe"]  # Busca por nombre base el ejecutable NASM sin depender de su carpeta interna.
        if len(ejecutables) != 1:  # Comprueba que el paquete contiene exactamente un ejecutable con ese nombre.
            raise RuntimeError("El ZIP debe contener un único nasm.exe.")  # Rechaza distribuciones ambiguas o incompletas antes de escribir archivos.
        licencias = [e for e in entradas  # Inicia la búsqueda de los archivos de licencia presentes en el paquete.
                     if PurePosixPath(e.filename).name.lower() in NOMBRES_LICENCIA]  # Compara sus nombres base sin distinguir mayúsculas de minúsculas.
        if len(licencias) != 1:  # Exige una sola licencia identificable para redistribuirla junto al ejecutable.
            raise RuntimeError("No se encontró una licencia única en el ZIP oficial de NASM.")  # Impide preparar NASM si no se encuentra un aviso de licencia inequívoco.
        binario = paquete.read(ejecutables[0])  # Lee los bytes del ejecutable directamente desde la entrada seleccionada.
        licencia = paquete.read(licencias[0])  # Lee el contenido íntegro de la licencia desde la entrada seleccionada.
        if not binario.startswith(b"MZ") or not licencia.strip():  # Comprueba la firma inicial MZ del ejecutable y que la licencia no esté vacía.
            raise RuntimeError("El ejecutable o la licencia de NASM no son válidos.")  # Rechaza archivos que no cumplen estas comprobaciones básicas de formato.

    # Se regeneran a partir del archivo verificado antes de cada build.
    ejecutable = carpeta / "nasm.exe"  # Define la ruta final del ejecutable privado que utilizará TecNet Finder.
    aviso = carpeta / "LICENSE.txt"  # Define la ruta normalizada del aviso de licencia redistribuido.
    ejecutable.write_bytes(binario)  # Escribe los bytes verificados del ejecutable sin extraer otras rutas del ZIP.
    aviso.write_bytes(licencia)  # Escribe el aviso de licencia con su contenido original.
    return ejecutable, aviso  # Devuelve las dos rutas que utilizará el archivo spec de PyInstaller.


if __name__ == "__main__":  # Ejecuta el bloque de línea de comandos solo al iniciar este script directamente.
    try:  # Protege la preparación y la impresión de la información resultante.
        ejecutable, aviso = preparar_nasm(Path(__file__).resolve().parent.parent)  # Localiza la raíz del repositorio a partir de la ubicación del propio script.
        print(f"NASM: {ejecutable}")  # Informa dónde quedó el ejecutable privado de NASM.
        print(f"Licencia: {aviso}")  # Informa dónde quedó el aviso de licencia.
        print(f"SHA-256 del ejecutable: {sha256(ejecutable.read_bytes()).hexdigest()}")  # Calcula y muestra la huella SHA-256 del ejecutable extraído para su registro.
    except (OSError, ValueError, RuntimeError) as error:  # Captura fallos de lectura, escritura, formato o validación del paquete.
        print(str(error), file=sys.stderr)  # Escribe el error en la salida de errores del proceso.
        sys.exit(1)  # Devuelve un código distinto de cero para que el proceso de empaquetado se detenga.
