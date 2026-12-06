"""Ensamblado mediante NASM; no enlaza ni ejecuta el programa generado."""
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

from Motor.compilacion.codigo_objeto import ResultadoCodigoObjeto, extraer_codigo_maquina


class ErrorEnsamblado(RuntimeError):
    """Error de disponibilidad o generación del objeto."""


class EnsambladorObjeto:
    def __init__(self, ejecutable: str | Path | None = None):
        self.ejecutable = ejecutable

    def ensamblar(self, ensamblador: str) -> ResultadoCodigoObjeto:
        # En desarrollo se usa NASM del PATH o una ruta proporcionada.
        # La selección del binario distribuido se incorporará al empaquetado.
        ejecutable = shutil.which(str(self.ejecutable) if self.ejecutable else "nasm")
        if not ejecutable:
            raise ErrorEnsamblado("NASM no está disponible.")
        ejecutable = str(Path(ejecutable).resolve())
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
