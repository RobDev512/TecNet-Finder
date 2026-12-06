"""Ejecución nativa aislada de DLL temporales generadas por nuestras pruebas.
Requiere Windows AMD64, NASM y LLD. No se usa en la aplicación.
"""
import json  # Importa json para leer los datos serializados de las pruebas.
import platform  # Importa platform para identificar la arquitectura del sistema.
import shutil  # Importa shutil para localizar los ejecutables requeridos por las pruebas.
import subprocess  # Importa subprocess para ejecutar procesos aislados y observar su código de salida.
import sys  # Importa sys para consultar el intérprete y la plataforma de ejecución.
import pytest  # Importa pytest para definir pruebas, parametrizaciones y excepciones esperadas.
from Compilador.generador_codigo_objeto import GeneradorCodigoObjeto  # Importa GeneradorCodigoObjeto para traducir los triplos a ensamblador desde Compilador.generador_codigo_objeto.
from Compilador.generador_triplos import GeneradorTriplos  # Importa GeneradorTriplos para producir el código intermedio original desde Compilador.generador_triplos.
from Compilador.optimizador_local import OptimizadorLocal  # Importa OptimizadorLocal para obtener y verificar la representación optimizada desde Compilador.optimizador_local.
from Motor.compilacion.ensamblador_objeto import EnsambladorObjeto  # Importa EnsambladorObjeto para comprobar el servicio de generación COFF desde Motor.compilacion.ensamblador_objeto.
from Motor.compilacion.interprete_triplos import AsignacionVLSM, InterpreteTriplos  # Importa AsignacionVLSM, InterpreteTriplos para evaluar las operaciones y sus referencias desde Motor.compilacion.interprete_triplos.
from Motor.compilacion.modelos import BloqueRed  # Importa BloqueRed para representar una instrucción de red válida desde Motor.compilacion.modelos.
from Motor.compilacion.triplos import ReferenciaTriplo, ResultadoIntermedio  # Importa ReferenciaTriplo para construir dependencias entre operaciones, ResultadoIntermedio para construir secuencias de triplos de prueba desde Motor.compilacion.triplos.

pytestmark = pytest.mark.skipif(  # Prepara pytestmark con los datos de prueba declarados en esta expresión.
    sys.platform != "win32" or platform.machine().upper() not in {"AMD64", "X86_64"}  # Incluye sys.platform != "win32" or platform.machine().upper() not in {"AMD64", "X86_64"} en los datos o argumentos de la expresión iniciada en la línea 18.
    or not shutil.which("nasm") or not shutil.which("lld-link"),  # Añade una condición alternativa a la expresión lógica anterior: not shutil.which("nasm") or not shutil.which("lld-link").
    reason="Requiere Windows AMD64, NASM y lld-link en PATH",  # Configura los argumentos de esta llamada: reason="Requiere Windows AMD64, NASM y lld-link en PATH".
)  # Cierra la expresión iniciada en la línea 18.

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


def ejecutar(codigo, carpeta, capacidad, nulo=False):  # Define la función auxiliar ejecutar para preparar o comprobar el caso de prueba.
    resultado = EnsambladorObjeto().ensamblar(GeneradorCodigoObjeto().generar(codigo))  # Guarda en resultado el resultado de EnsambladorObjeto().ensamblar(GeneradorCodigoObjeto().generar(codigo)).
    objeto = carpeta / "programa.obj"  # Establece objeto con carpeta / 'programa.obj' para preparar o registrar el estado de prueba.
    dll = carpeta / "programa.dll"  # Establece dll con carpeta / 'programa.dll' para preparar o registrar el estado de prueba.
    objeto.write_bytes(resultado.objeto)  # Escribe los bytes de prueba resultado.objeto en objeto.
    proceso = subprocess.run([shutil.which("lld-link"), "/dll", "/noentry", "/nodefaultlib", "/machine:x64",  # Prepara proceso con los datos de prueba declarados en esta expresión.
                             "/export:tnf_calcular_vlsm", f"/out:{dll}", str(objeto)],  # Incluye "/export:tnf_calcular_vlsm", f"/out:{dll}", str(objeto)] en los datos o argumentos de la expresión iniciada en la línea 44.
                            capture_output=True, text=True, timeout=30, cwd=carpeta)  # Configura los argumentos de esta llamada: capture_output=True, text=True, timeout=30, cwd=carpeta).
    assert proceso.returncode == 0, proceso.stderr + proceso.stdout  # Comprueba que código de salida de proceso sea igual a 0.
    proceso = subprocess.run([sys.executable, "-X", "faulthandler", "-c", EJECUTOR,  # Guarda en proceso el resultado de subprocess.run([sys.executable, '-X', 'faulthandler', '-c', EJECUTOR, str(dll), str(capacidad), str(int(nulo))], capture_output=True, text=True, timeout=30).
                             str(dll), str(capacidad), str(int(nulo))],  # Incluye str(dll), str(capacidad), str(int(nulo))] en los datos o argumentos de la expresión iniciada en la línea 48.
                            capture_output=True, text=True, timeout=30)  # Configura los argumentos de esta llamada: capture_output=True, text=True, timeout=30).
    assert proceso.returncode == 0, proceso.stderr  # Comprueba que código de salida de proceso sea igual a 0.
    return json.loads(proceso.stdout)  # Devuelve json.loads(proceso.stdout) al llamador de la prueba.


@pytest.mark.parametrize("bloques", [  # Parametriza la prueba para ejecutar cada caso de 'bloques' con los valores declarados.
    [BloqueRed("192.168.1.0", "/24", [10, 50, 30], "Oficina", 1)],  # Completa la parametrización o requisitos del decorador con [BloqueRed("192.168.1.0", "/24", [10, 50, 30], "Oficina", 1)].
    [BloqueRed("10.0.0.0", "/8", [16777214], None, 1)],  # Completa la parametrización o requisitos del decorador con [BloqueRed("10.0.0.0", "/8", [16777214], None, 1)].
    [BloqueRed("255.255.255.252", "/30", [2], None, 1)],  # Completa la parametrización o requisitos del decorador con [BloqueRed("255.255.255.252", "/30", [2], None, 1)].
    [BloqueRed("192.168.1.0", "/24", [20, 20, 1], None, 1), BloqueRed("172.16.0.0", "/16", [1000, 500], None, 2)],  # Completa la parametrización o requisitos del decorador con [BloqueRed("192.168.1.0", "/24", [20, 20, 1], None, 1), BloqueRed("172.16.0.0", "/16", [1000, 500], None, 2)].
    [],  # Completa la parametrización o requisitos del decorador con [].
])  # Completa la parametrización o requisitos del decorador con ]).
def prueba_equivalencia_nativa(bloques, tmp_path):  # Define el caso de prueba: equivalencia nativa.
    original = GeneradorTriplos().generar(bloques)  # Guarda en original el resultado de GeneradorTriplos().generar(bloques).
    optimizado = OptimizadorLocal().optimizar(original).codigo  # Establece optimizado con OptimizadorLocal().optimizar(original).codigo para preparar o registrar el estado de prueba.
    esperados = [v for v in InterpreteTriplos().ejecutar(original).valores.values() if isinstance(v, AsignacionVLSM)]  # Establece esperados con [v for v in InterpreteTriplos().ejecutar(original).valores.values() if isinstance(v, AsignacionVLSM)] para preparar o registrar el estado de prueba.
    retorno, datos = ejecutar(optimizado, tmp_path, len(esperados))  # Guarda en (retorno, datos) el resultado de ejecutar(optimizado, tmp_path, len(esperados)).
    assert retorno == len(esperados)  # Comprueba que retorno sea igual a el número de elementos de esperados.
    assert datos[:4 * retorno] == [campo for v in esperados for campo in (  # Comprueba que datos en el índice :4 * retorno sea igual a [campo for v in esperados for campo in (int(v.subred.network_address), int(v.subred.broadcast_address), v.subred.prefixlen, v.hosts)].
        int(v.subred.network_address), int(v.subred.broadcast_address), v.subred.prefixlen, v.hosts)]  # Completa la comparación de esta aserción con int(v.subred.network_address), int(v.subred.broadcast_address), v.subred.prefixlen, v.hosts)].


@pytest.mark.parametrize("capacidad,nulo", [(0, False), (1, False), (2, True)])  # Parametriza la prueba para ejecutar cada caso de 'capacidad,nulo' con los valores declarados.
def prueba_buffer_invalido(capacidad, nulo, tmp_path):  # Define el caso de prueba: buffer invalido.
    codigo = OptimizadorLocal().optimizar(GeneradorTriplos().generar([  # Establece codigo con OptimizadorLocal().optimizar(GeneradorTriplos().generar([BloqueRed('192.168.1.0', '/24', [50, 30], None, 1)])).codigo para preparar o registrar el estado de prueba.
        BloqueRed("192.168.1.0", "/24", [50, 30], None, 1)])).codigo  # Incluye BloqueRed("192.168.1.0", "/24", [50, 30], None, 1)])).codigo en los datos o argumentos de la expresión iniciada en la línea 74.
    retorno, datos = ejecutar(codigo, tmp_path, capacidad, nulo)  # Guarda en (retorno, datos) el resultado de ejecutar(codigo, tmp_path, capacidad, nulo).
    assert retorno == -1  # Comprueba que retorno sea igual a -1.
    assert not any(datos)  # Comprueba que no se cumpla se cumpla al menos una condición del recorrido datos.


@pytest.mark.parametrize("mascara,hosts", [("/30", [50]), ("/24", [1, 50])])  # Parametriza la prueba para ejecutar cada caso de 'mascara,hosts' con los valores declarados.
def prueba_error_red(mascara, hosts, tmp_path):  # Define el caso de prueba: error red.
    # Construcción deliberadamente inválida: prueba de las guardas nativas,
    # no una entrada que haya superado el analizador semántico.
    codigo = ResultadoIntermedio()  # Guarda en codigo el resultado de ResultadoIntermedio().
    cursor = codigo.agregar("INICIAR_RED", "192.168.1.0", mascara).indice  # Establece cursor con codigo.agregar('INICIAR_RED', '192.168.1.0', mascara).indice para preparar o registrar el estado de prueba.
    for h in hosts:  # Recorre hosts y asigna cada elemento a h.
        solicitud = codigo.agregar("SOLICITUD", h, 1 << (h + 1).bit_length())  # Guarda en solicitud el resultado de codigo.agregar('SOLICITUD', h, 1 << (h + 1).bit_length()).
        asignacion = codigo.agregar("ASIGNAR_VLSM", ReferenciaTriplo(cursor), ReferenciaTriplo(solicitud.indice))  # Guarda en asignacion el resultado de codigo.agregar('ASIGNAR_VLSM', ReferenciaTriplo(cursor), ReferenciaTriplo(solicitud.indice)).
        cursor = codigo.agregar("SIGUIENTE_CURSOR", ReferenciaTriplo(asignacion.indice)).indice  # Establece cursor con codigo.agregar('SIGUIENTE_CURSOR', ReferenciaTriplo(asignacion.indice)).indice para preparar o registrar el estado de prueba.
    with pytest.raises(ValueError):  # Entra en el contexto pytest.raises(ValueError) para comprobar el comportamiento indicado.
        InterpreteTriplos().ejecutar(codigo)  # Interpreta codigo para comprobar sus resultados.
    retorno, _ = ejecutar(codigo, tmp_path, len(hosts))  # Guarda en (retorno, _) el resultado de ejecutar(codigo, tmp_path, len(hosts)).
    assert retorno == -2  # Comprueba que retorno sea igual a -2.
