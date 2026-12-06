"""Ensamblado mediante NASM; no enlaza ni ejecuta el programa generado."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from Motor.compilacion.codigo_objeto import ResultadoCodigoObjeto, extraer_codigo_maquina


class ErrorEnsamblado(RuntimeError):
    """Error de disponibilidad o generación del objeto."""


class EnsambladorObjeto:
    def __init__(self, ejecutable: str | Path | None = None):
        self.ejecutable = ejecutable

    def resolver_ejecutable(self) -> str:
        # PyInstaller coloca los binarios internos en sys._MEIPASS.
        # En la distribución nunca se busca otro NASM en el PATH.
        if getattr(sys, "frozen", False):
            base = getattr(sys, "_MEIPASS", None)
            if base:
                candidato = Path(base) / "Dependencias" / "NASM" / "nasm.exe"
                if candidato.is_absolute() and candidato.is_file():
                    return str(candidato.resolve())
            raise ErrorEnsamblado("NASM no está disponible en la instalación. Reinstala TecNet Finder.")

        nombre = str(self.ejecutable or ("nasm.exe" if os.name == "nt" else "nasm"))
        ruta = Path(nombre)
        if self.ejecutable is not None and (ruta.is_absolute() or ruta.parent != Path(".")):
            # Una ruta explícita de desarrollo es una elección del llamador.
            ejecutable = shutil.which(str(ruta.resolve()))
            if ejecutable:
                return str(Path(ejecutable).resolve())
        else:
            # Se evitan las búsquedas implícitas en el directorio de trabajo,
            # incluso en Python 3.11 para Windows.
            for entrada in os.environ.get("PATH", "").split(os.pathsep):
                carpeta = Path(entrada.strip('"'))
                if not carpeta.is_absolute():
                    continue
                ejecutable = shutil.which(str(carpeta / nombre))
                if ejecutable:
                    return str(Path(ejecutable).resolve())
        raise ErrorEnsamblado("NASM no está disponible.")

    def ensamblar(self, ensamblador: str) -> ResultadoCodigoObjeto:
        ejecutable = self.resolver_ejecutable()
        try:
            with TemporaryDirectory(prefix="TNF-obj-") as temporal:
                carpeta = Path(temporal)
                fuente = carpeta / "programa.asm"
                objeto = carpeta / "programa.obj"
                listado = carpeta / "programa.lst"
                fuente.write_text(ensamblador, encoding="ascii")
                proceso = subprocess.run(
                    [ejecutable, "-f", "win64", str(fuente), "-o", str(objeto), "-l", str(listado)],
                    cwd=carpeta, capture_output=True, text=True,
                    encoding="utf-8", errors="replace", timeout=30,
                    creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
                )
                if proceso.returncode != 0:
                    detalle = (proceso.stderr or proceso.stdout or "Sin detalle")[:2000]
                    raise ErrorEnsamblado(f"NASM terminó con código {proceso.returncode}: {detalle}")
                binario = objeto.read_bytes()
                texto = listado.read_text(encoding="utf-8", errors="replace")
                maquina = extraer_codigo_maquina(binario)
                return ResultadoCodigoObjeto(ensamblador, binario, texto, maquina)
        except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
            raise ErrorEnsamblado(f"No se pudo ensamblar: {exc}") from exc
