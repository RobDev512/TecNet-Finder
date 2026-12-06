"""Ejecución nativa aislada de DLL temporales generadas por nuestras pruebas.
Requiere Windows AMD64, NASM y LLD. No se usa en la aplicación.
"""
import json
import platform
import shutil
import subprocess
import sys
import pytest
from Compilador.generador_codigo_objeto import GeneradorCodigoObjeto
from Compilador.generador_triplos import GeneradorTriplos
from Compilador.optimizador_local import OptimizadorLocal
from Motor.compilacion.ensamblador_objeto import EnsambladorObjeto
from Motor.compilacion.interprete_triplos import AsignacionVLSM, InterpreteTriplos
from Motor.compilacion.modelos import BloqueRed
from Motor.compilacion.triplos import ReferenciaTriplo, ResultadoIntermedio

pytestmark = pytest.mark.skipif(
    sys.platform != "win32" or platform.machine().upper() not in {"AMD64", "X86_64"}
    or not shutil.which("nasm") or not shutil.which("lld-link"),
    reason="Requiere Windows AMD64, NASM y lld-link en PATH",
)

# Solo se carga la DLL temporal producida a partir de los datos fijos de esta suite.
# El subproceso termina y libera la DLL antes de limpiar su carpeta.
EJECUTOR = r'''
import ctypes, json, sys
biblioteca = ctypes.WinDLL(sys.argv[1])
funcion = biblioteca.tnf_calcular_vlsm
funcion.argtypes = (ctypes.POINTER(ctypes.c_uint32), ctypes.c_uint64)
funcion.restype = ctypes.c_int64
capacidad = int(sys.argv[2])
buffer = (ctypes.c_uint32 * (4 * max(1, capacidad)))()
resultado = funcion(None if sys.argv[3] == "1" else buffer, capacidad)
print(json.dumps([resultado, list(buffer)]))
'''


def ejecutar(codigo, carpeta, capacidad, nulo=False):
    resultado = EnsambladorObjeto().ensamblar(GeneradorCodigoObjeto().generar(codigo))
    objeto = carpeta / "programa.obj"
    dll = carpeta / "programa.dll"
    objeto.write_bytes(resultado.objeto)
    proceso = subprocess.run([shutil.which("lld-link"), "/dll", "/noentry", "/nodefaultlib", "/machine:x64",
                             "/export:tnf_calcular_vlsm", f"/out:{dll}", str(objeto)],
                            capture_output=True, text=True, timeout=30, cwd=carpeta)
    assert proceso.returncode == 0, proceso.stderr + proceso.stdout
    proceso = subprocess.run([sys.executable, "-X", "faulthandler", "-c", EJECUTOR,
                             str(dll), str(capacidad), str(int(nulo))],
                            capture_output=True, text=True, timeout=30)
    assert proceso.returncode == 0, proceso.stderr
    return json.loads(proceso.stdout)


@pytest.mark.parametrize("bloques", [
    [BloqueRed("192.168.1.0", "/24", [10, 50, 30], "Oficina", 1)],
    [BloqueRed("10.0.0.0", "/8", [16777214], None, 1)],
    [BloqueRed("255.255.255.252", "/30", [2], None, 1)],
    [BloqueRed("192.168.1.0", "/24", [20, 20, 1], None, 1), BloqueRed("172.16.0.0", "/16", [1000, 500], None, 2)],
    [],
])
def prueba_equivalencia_nativa(bloques, tmp_path):
    original = GeneradorTriplos().generar(bloques)
    optimizado = OptimizadorLocal().optimizar(original).codigo
    esperados = [v for v in InterpreteTriplos().ejecutar(original).valores.values() if isinstance(v, AsignacionVLSM)]
    retorno, datos = ejecutar(optimizado, tmp_path, len(esperados))
    assert retorno == len(esperados)
    assert datos[:4 * retorno] == [campo for v in esperados for campo in (
        int(v.subred.network_address), int(v.subred.broadcast_address), v.subred.prefixlen, v.hosts)]


@pytest.mark.parametrize("capacidad,nulo", [(0, False), (1, False), (2, True)])
def prueba_buffer_invalido(capacidad, nulo, tmp_path):
    codigo = OptimizadorLocal().optimizar(GeneradorTriplos().generar([
        BloqueRed("192.168.1.0", "/24", [50, 30], None, 1)])).codigo
    retorno, datos = ejecutar(codigo, tmp_path, capacidad, nulo)
    assert retorno == -1
    assert not any(datos)


@pytest.mark.parametrize("mascara,hosts", [("/30", [50]), ("/24", [1, 50])])
def prueba_error_red(mascara, hosts, tmp_path):
    # Construcción deliberadamente inválida: prueba de las guardas nativas,
    # no una entrada que haya superado el analizador semántico.
    codigo = ResultadoIntermedio()
    cursor = codigo.agregar("INICIAR_RED", "192.168.1.0", mascara).indice
    for h in hosts:
        solicitud = codigo.agregar("SOLICITUD", h, 1 << (h + 1).bit_length())
        asignacion = codigo.agregar("ASIGNAR_VLSM", ReferenciaTriplo(cursor), ReferenciaTriplo(solicitud.indice))
        cursor = codigo.agregar("SIGUIENTE_CURSOR", ReferenciaTriplo(asignacion.indice)).indice
    with pytest.raises(ValueError):
        InterpreteTriplos().ejecutar(codigo)
    retorno, _ = ejecutar(codigo, tmp_path, len(hosts))
    assert retorno == -2
