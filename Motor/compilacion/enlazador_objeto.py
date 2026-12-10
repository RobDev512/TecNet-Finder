
"""Enlazado de código objeto COFF AMD64 mediante LLVM/LLD."""

import os
import sys
import shutil
import subprocess

from pathlib import Path

from Motor.compilacion.codigo_objeto import extraer_codigo_maquina


class ErrorEnlazado(RuntimeError):
    """Error de disponibilidad o enlazado del código objeto."""


class EnlazadorObjeto:
    """Convierte un objeto COFF AMD64 en una DLL enlazada."""

    def __init__(self, ejecutable: str | Path | None = None, *, ejecutar_proceso=None):
        # Permite indicar un enlazador específico en desarrollo y pruebas.
        self._ejecutar_proceso = ejecutar_proceso
        self.ejecutable = ejecutable

    def resolver_ejecutable(self) -> str:
        """Localiza el ejecutable de LLD."""

        # Utilizar exclusivamente el enlazador privado cuando
        # TecNet Finder se ejecuta desde su distribución instalada.
        if getattr(sys, "frozen", False):
            base = getattr(sys, "_MEIPASS", None)

            if base:
                candidato = (
                    Path(base)
                    / "Dependencias"
                    / "LLD"
                    / "lld-link.exe"
                )

                if candidato.is_absolute() and candidato.is_file():
                    return str(candidato.resolve())

            raise ErrorEnlazado(
                "LLD no está disponible en la instalación. "
                "Reinstala TecNet Finder."
            )

        # Seleccionar el ejecutable correspondiente a la plataforma.
        nombre = str(
            self.ejecutable
            or ("lld-link.exe" if os.name == "nt" else "lld-link")
        )

        ruta = Path(nombre)

        # Respetar una ruta explícita durante el desarrollo.
        if self.ejecutable is not None and (
            ruta.is_absolute() or ruta.parent != Path(".")
        ):
            ejecutable = shutil.which(str(ruta.resolve()))

            if ejecutable:
                return str(Path(ejecutable).resolve())

            raise ErrorEnlazado(
                "No se encontró el enlazador LLD indicado."
            )

        # Buscar únicamente en directorios absolutos del PATH.
        for entrada in os.environ.get("PATH", "").split(os.pathsep):
            carpeta = Path(entrada.strip('"'))

            if not carpeta.is_absolute():
                continue

            ejecutable = shutil.which(str(carpeta / nombre))

            if ejecutable:
                return str(Path(ejecutable).resolve())

        # Consultar la ubicación habitual de LLVM en Windows.
        if self.ejecutable is None and os.name == "nt":
            program_files = os.environ.get("ProgramFiles")

            if program_files:
                candidato = (
                    Path(program_files)
                    / "LLVM"
                    / "bin"
                    / "lld-link.exe"
                )

                if candidato.is_absolute() and candidato.is_file():
                    return str(candidato.resolve())

        raise ErrorEnlazado("LLD no está disponible.")

    def enlazar(self, objeto: bytes, carpeta: Path) -> Path:
        """Enlaza el objeto dentro de una carpeta temporal existente."""

        try:
            # Reutilizar la validación COFF del compilador.
            extraer_codigo_maquina(objeto)

            ejecutable = self.resolver_ejecutable()

            carpeta = Path(carpeta).resolve()

            if not carpeta.is_dir():
                raise ErrorEnlazado(
                    "La carpeta de enlazado no existe."
                )

            ruta_objeto = carpeta / "programa.obj"
            ruta_dll = carpeta / "programa.dll"

            # Evitar sobrescribir resultados de otra ejecución.
            if ruta_objeto.exists() or ruta_dll.exists():
                raise ErrorEnlazado(
                    "La carpeta contiene archivos de otra ejecución."
                )

            # Guardar el objeto COFF completo, no solamente .text.
            ruta_objeto.write_bytes(objeto)

            # Construir una DLL con la función nativa exportada.
            proceso = (self._ejecutar_proceso or subprocess.run)(
                [
                    ejecutable,
                    "/dll",
                    "/noentry",
                    "/nodefaultlib",
                    "/machine:x64",
                    "/export:tnf_calcular_vlsm",
                    f"/out:{ruta_dll}",
                    str(ruta_objeto),
                ],
                cwd=carpeta,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=30,
                creationflags=(
                    subprocess.CREATE_NO_WINDOW
                    if os.name == "nt"
                    else 0
                ),
            )

            # Convertir los errores del enlazador en diagnósticos.
            if proceso.returncode != 0:
                detalle = (
                    proceso.stderr
                    or proceso.stdout
                    or "Sin detalle"
                )[:2000]

                raise ErrorEnlazado(
                    f"LLD terminó con código "
                    f"{proceso.returncode}: {detalle}"
                )

            # Comprobar que el enlazador produjo la DLL esperada.
            if not ruta_dll.is_file() or ruta_dll.stat().st_size == 0:
                raise ErrorEnlazado(
                    "LLD no generó una DLL válida."
                )

            return ruta_dll

        except (
            OSError,
            ValueError,
            subprocess.TimeoutExpired,
        ) as exc:
            raise ErrorEnlazado(
                f"No se pudo enlazar: {exc}"
            ) from exc
