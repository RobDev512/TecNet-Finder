"""Genera un bloque PowerShell autónomo para código generado por TNF."""

from base64 import b64encode
from hashlib import sha256

from Motor.compilacion.integracion_ejecucion_nativa import obtener_referencias

# La DLL se carga en un proceso hijo, no en el controlador.
_PROGRAMA = r"""
import base64
import ctypes
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
from ipaddress import IPv4Network
from pathlib import Path
from tempfile import TemporaryDirectory

# Cambiar a una ruta absoluta para guardar tambien un TXT.
RUTA_TXT = None
# Opcional: usar un .obj de confianza guardado previamente por TNF.
RUTA_OBJETO = None

WORKER = "\n".join([
    "import ctypes, json, sys",
    "from pathlib import Path",
    "capacidad = int(sys.argv[2])",
    "if not 0 <= capacidad <= 1000000: raise ValueError('Capacidad fuera de rango')",
    "dll = ctypes.WinDLL(sys.argv[1])",
    "funcion = dll.tnf_calcular_vlsm",
    "funcion.argtypes = (ctypes.POINTER(ctypes.c_uint32), ctypes.c_uint64)",
    "funcion.restype = ctypes.c_int64",
    "buffer = (ctypes.c_uint32 * (4 * max(1, capacidad)))()",
    "retorno = funcion(buffer, capacidad)",
    "if not 0 <= retorno <= capacidad: raise RuntimeError('Retorno nativo invalido: ' + str(retorno))",
    "Path(sys.argv[3]).write_text(json.dumps([retorno, list(buffer[:4*retorno])]), encoding='utf-8')",
])

def herramienta(nombre):
    for entrada in os.environ.get("PATH", "").split(os.pathsep):
        carpeta = Path(entrada.strip('"'))
        if carpeta.is_absolute():
            ruta = carpeta / (nombre + ".exe")
            if ruta.is_file():
                return str(ruta.resolve())
    if nombre == "lld-link" and os.environ.get("ProgramFiles"):
        ruta = Path(os.environ["ProgramFiles"]) / "LLVM" / "bin" / "lld-link.exe"
        if ruta.is_file():
            return str(ruta.resolve())
    raise RuntimeError("No se encontro " + nombre + " en PATH.")

def llamar(argumentos, carpeta):
    proceso = subprocess.run(argumentos, cwd=carpeta, timeout=30,
                             capture_output=True, text=True,
                             encoding="utf-8", errors="replace")
    if proceso.returncode:
        raise RuntimeError("Proceso fallo: " + str(proceso.returncode)
                           + " " + (proceso.stderr or proceso.stdout)[:2000])

def main():
    if (sys.platform != "win32" or ctypes.sizeof(ctypes.c_void_p) != 8
            or platform.machine().upper() not in {"AMD64", "X86_64"}):
        raise RuntimeError("Se requiere Python x64 en Windows.")
    capacidad = len(REFERENCIAS)
    if not 1 <= capacidad <= 1000000:
        raise ValueError("Capacidad fuera de rango")
    with TemporaryDirectory(prefix="TNF-externo-") as temporal:
        carpeta = Path(temporal)
        obj = carpeta / "programa.obj"
        dll = carpeta / "programa.dll"
        salida = carpeta / "resultado.json"
        if RUTA_OBJETO is not None:
            datos_objeto = Path(RUTA_OBJETO).resolve().read_bytes()
            if hashlib.sha256(datos_objeto).hexdigest() != HUELLA_OBJETO:
                raise ValueError("El objeto externo no coincide con el generado por TNF.")
            obj.write_bytes(datos_objeto)
        elif MODO == "objeto":
            obj.write_bytes(base64.b64decode(OBJETO, validate=True))
        else:
            asm = carpeta / "programa.asm"
            asm.write_text(ENSAMBLADOR, encoding="ascii")
            llamar([herramienta("nasm"), "-f", "win64", str(asm),
                    "-o", str(obj)], carpeta)
        llamar([herramienta("lld-link"), "/dll", "/noentry", "/nodefaultlib",
                "/machine:x64", "/export:tnf_calcular_vlsm",
                "/out:" + str(dll), str(obj)], carpeta)
        llamar([sys.executable, "-X", "faulthandler", "-c", WORKER,
                str(dll), str(capacidad), str(salida)], carpeta)
        retorno, datos = json.loads(salida.read_text(encoding="utf-8"))
        if retorno != capacidad or len(datos) != 4 * retorno:
            raise RuntimeError("Cantidad de resultados distinta.")
        filas = []
        for indice, (nombre, esperado) in enumerate(REFERENCIAS):
            red, broadcast, prefijo, hosts = datos[4*indice:4*indice+4]
            # La referencia sirve solo para comparar, no para presentar.
            if (red, broadcast, prefijo, hosts) != tuple(esperado):
                raise RuntimeError("Diferencia con triplos en registro " + str(indice+1))
            subred = IPv4Network((red, prefijo), strict=True)
            filas.append((nombre, str(hosts), str(broadcast-red-1),
                          str(subred.network_address), "/" + str(prefijo),
                          str(subred.netmask), str(subred.network_address+1),
                          str(subred.broadcast_address-1), str(subred.broadcast_address)))
    lineas = [
        "TECNET FINDER - EJECUCION NATIVA VLSM",
        "Subredes generadas: " + str(retorno),
        "Retorno: " + str(retorno),
        "Bytes de resultados: " + str(retorno*16),
        "Equivalencia con triplos: correcta",
        "Alcance: bloques validos (entrada parcial)" if PARCIAL
        else "Alcance: compilacion completa",
        "",
        "Red | Hosts solicitados | Hosts disponibles | Direccion de red | CIDR | Mascara | Primera IP | Ultima IP | Broadcast",
    ]
    lineas.extend(" | ".join(fila) for fila in filas)
    texto = "\n".join(lineas) + "\n"
    print(texto, end="")
    if RUTA_TXT is not None:
        with Path(RUTA_TXT).open("x", encoding="utf-8") as archivo:
            archivo.write(texto)

if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as exc:
        print("ERROR: " + str(exc), file=sys.stderr)
        raise SystemExit(1)
"""


def generar_script_powershell(compilacion, *, usar_objeto: bool = False) -> str:
    """Copia ensamblador o COFF con un lanzador ejecutable en PowerShell.

    Solo para código generado por TNF y de confianza.
    Requiere Python x64, LLD y, para ensamblador, NASM.
    """
    referencias = obtener_referencias(compilacion)
    objeto = compilacion.codigo_objeto
    cabecera = [
        "# Codigo generado por TecNet Finder. Ejecutar solo si se confia en su origen.",
        "@'",
        "MODO = " + ascii("objeto" if usar_objeto else "ensamblador"),
        "ENSAMBLADOR = " + ascii("" if usar_objeto else objeto.ensamblador),
        "OBJETO = " + ascii(b64encode(objeto.objeto).decode("ascii") if usar_objeto else ""),
        "HUELLA_OBJETO = " + ascii(sha256(objeto.objeto).hexdigest()),
        "REFERENCIAS = " + ascii([(r.nombre_red, r.valores) for r in referencias]),
        "PARCIAL = " + repr(compilacion.tiene_errores),
    ]
    # ASCII también en Windows PowerShell 5, cuya tubería puede usar ASCII.
    return "\n".join(cabecera) + "\n" + _PROGRAMA.strip() + "\n'@ | python -\n"
