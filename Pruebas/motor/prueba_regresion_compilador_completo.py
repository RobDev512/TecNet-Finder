"""Regresiones finales del compilador TNF desde el DSL hasta COFF.

La referencia calcula los tamaños por duplicación, sin reutilizar el
optimizador, el intérprete ni la calculadora VLSM de la aplicación.
"""
from ipaddress import IPv4Address, IPv4Network  # Importa IPv4Address para convertir enteros en direcciones IPv4, IPv4Network para obtener redes y límites de referencia desde ipaddress.
import json  # Importa json para leer los datos serializados de las pruebas.
import platform  # Importa platform para identificar la arquitectura del sistema.
import random  # Importa random para generar casos aleatorios reproducibles.
import shutil  # Importa shutil para localizar los ejecutables requeridos por las pruebas.
import subprocess  # Importa subprocess para ejecutar procesos aislados y observar su código de salida.
import sys  # Importa sys para consultar el intérprete y la plataforma de ejecución.
from unittest.mock import Mock  # Importa Mock para sustituir dependencias externas por servicios controlados desde unittest.mock.

import pytest  # Importa pytest para definir pruebas, parametrizaciones y excepciones esperadas.

from Motor.compilacion.codigo_objeto import ResultadoCodigoObjeto, extraer_codigo_maquina  # Importa ResultadoCodigoObjeto para construir o comprobar una salida de ensamblado, extraer_codigo_maquina para comprobar los bytes de la sección .text desde Motor.compilacion.codigo_objeto.
from Motor.compilacion.ensamblador_objeto import EnsambladorObjeto  # Importa EnsambladorObjeto para comprobar el servicio de generación COFF desde Motor.compilacion.ensamblador_objeto.
from Motor.compilacion.flujo_compilacion import FlujoCompilacion  # Importa FlujoCompilacion para probar las etapas a partir del DSL desde Motor.compilacion.flujo_compilacion.
from Motor.compilacion.interprete_triplos import AsignacionVLSM  # Importa AsignacionVLSM desde Motor.compilacion.interprete_triplos.
from Pruebas.motor.prueba_ejecucion_codigo_objeto import EJECUTOR  # Importa EJECUTOR desde Pruebas.motor.prueba_ejecucion_codigo_objeto.


def fuente_de(especificaciones):  # Convierte las especificaciones de prueba en instrucciones válidas del DSL.
    return "\n".join(  # Construye una fuente DSL con una instrucción por cada especificación de red.
        f"IP {ip} MASK /{prefijo} HOSTS {','.join(map(str, hosts))} NAME Red{i}"  # Genera la instrucción con IP, prefijo CIDR, solicitudes HOSTS y nombre identificador.
        for i, (ip, prefijo, hosts) in enumerate(especificaciones)  # Recorre las redes y asigna un nombre único según su posición.
    )  # Finaliza el ensamblado textual de las instrucciones separadas por saltos de línea.


def referencia(especificaciones):  # Calcula por duplicación los tamaños y direcciones esperados sin reutilizar el compilador.
    registros = []  # Inicializa los registros VLSM esperados que se compararán con los resultados reales.
    origenes = []  # Inicializa la lista de procedencias esperadas de cada solicitud.
    for bloque, (ip, prefijo, hosts) in enumerate(especificaciones):  # Recorre las redes conservando el índice de bloque y sus datos originales.
        red = IPv4Network(f"{ip}/{prefijo}")  # Construye la red de referencia utilizando la dirección y prefijo recibidos.
        cursor = int(red.network_address)  # Inicializa el cursor con la dirección de red expresada como entero.
        # sorted es estable: solicitudes iguales mantienen su orden original.
        for indice, cantidad in sorted(enumerate(hosts), key=lambda par: -par[1]):  # Ordena las solicitudes de mayor a menor sin perder el índice original de cada una.
            tamano, bits = 1, 0  # Inicia el cálculo del tamaño en uno y el conteo de bits en cero.
            while tamano < cantidad + 2:  # Duplica el tamaño hasta que pueda contener todos los hosts más las dos direcciones reservadas.
                tamano *= 2  # Aumenta el tamaño a la siguiente potencia de dos, sin utilizar el optimizador ni logaritmos.
                bits += 1  # Cuenta el exponente de la potencia de dos obtenido en este paso.
            fin = cursor + tamano - 1  # Calcula la última dirección incluida en la subred a partir del cursor y su tamaño.
            assert cursor % tamano == 0  # Comprueba que el cursor esté alineado al tamaño de bloque calculado.
            assert fin <= int(red.broadcast_address)  # Comprueba que la subred permanezca dentro del broadcast de la red base.
            registros.append((cursor, fin, 32 - bits, cantidad))  # Registra dirección inicial, broadcast, prefijo calculado y hosts de la subred de referencia.
            origenes.append((bloque, indice))  # Registra el bloque y la posición original de HOSTS que deben conservar los triplos.
            cursor = fin + 1  # Avanza el cursor a la primera dirección que no pertenece a la subred recién asignada.
    return registros, origenes  # Devuelve los registros y orígenes esperados calculados independientemente.


def servicio_simulado():  # Crea un servicio de NASM simulado para probar el contrato del flujo sin depender del ejecutable.
    servicio = Mock(spec=EnsambladorObjeto)  # Guarda en servicio el resultado de Mock(spec=EnsambladorObjeto).
    servicio.ensamblar.side_effect = lambda asm: ResultadoCodigoObjeto(  # Establece servicio.ensamblar.side_effect con lambda asm: ResultadoCodigoObjeto(asm, b'objeto simulado', 'listado simulado', b'\xc3') para preparar o registrar el estado de prueba.
        asm, b"objeto simulado", "listado simulado", b"\xc3"  # Incluye asm, b"objeto simulado", "listado simulado", b"\xc3" en los datos o argumentos de la expresión iniciada en la línea 54.
    )  # Cierra la expresión iniciada en la línea 54.
    return servicio  # Devuelve servicio al llamador de la prueba.


def comprobar(resultado, especificaciones, lineas=None):  # Define la comprobación común de valores, referencias y estadísticas de los resultados.
    esperados, origenes = referencia(especificaciones)  # Guarda en (esperados, origenes) el resultado de referencia(especificaciones).
    cantidad = len(esperados)  # Guarda en cantidad el resultado de len(esperados).
    assert resultado.fallo_etapa_posterior is None  # Comprueba que fallo técnico de una fase posterior de resultado sea exactamente None (ausente).
    assert len(resultado.bloques_validos) == len(especificaciones)  # Comprueba que el número de elementos de bloques válidos de resultado sea igual a el número de elementos de especificaciones.
    assert len(resultado.subredes_vlsm) == cantidad  # Comprueba que el número de elementos de subredes VLSM de resultado sea igual a cantidad.
    original = resultado.codigo_intermedio.triplos  # Establece original con resultado.codigo_intermedio.triplos para preparar o registrar el estado de prueba.
    opt = resultado.optimizacion  # Establece opt con resultado.optimizacion para preparar o registrar el estado de prueba.
    assert len(original) == len(especificaciones) + 7 * cantidad  # Comprueba que el número de elementos de original sea igual a len(especificaciones) + 7 * cantidad.
    assert opt.cantidad_optimizada == len(especificaciones) + 3 * cantidad  # Comprueba que cantidad de triplos optimizados de opt sea igual a len(especificaciones) + 3 * cantidad.
    assert opt.instrucciones_eliminadas == 4 * cantidad  # Comprueba que cantidad de triplos eliminados de opt sea igual a 4 * cantidad.
    assert len(opt.cambios) == cantidad  # Comprueba que el número de elementos de transformaciones aplicadas de opt sea igual a cantidad.
    assert all(c.codigo == "OPT001" for c in opt.cambios)  # Comprueba que se cumplan todas las condiciones del recorrido (c.codigo == 'OPT001' for c in opt.cambios).
    assert sorted(opt.correspondencia.values()) == list(range(opt.cantidad_optimizada))  # Comprueba que sorted(opt.correspondencia.values()) sea igual a list(range(opt.cantidad_optimizada)).
    for viejo, nuevo in opt.correspondencia.items():  # Recorre opt.correspondencia.items() y asigna cada elemento a (viejo, nuevo).
        assert original[viejo].origen == opt.codigo.triplos[nuevo].origen  # Comprueba que procedencia de original en el índice viejo sea igual a procedencia de secuencia de triplos de opt.codigo en el índice nuevo.
        assert resultado.ejecucion_intermedia.valores[viejo] == resultado.ejecucion_optimizada.valores[nuevo]  # Comprueba que resultados calculados de ejecución intermedia original de resultado en el índice viejo sea igual a resultados calculados de ejecución optimizada de resultado en el índice nuevo.
    for triplos, ejecucion in (  # Recorre ((original, resultado.ejecucion_intermedia), (opt.codigo.triplos, resultado.ejecucion_optimizada)) y asigna cada elemento a (triplos, ejecucion).
        (original, resultado.ejecucion_intermedia),  # Incluye (original, resultado.ejecucion_intermedia) en los datos o argumentos de la expresión iniciada en la línea 77.
        (opt.codigo.triplos, resultado.ejecucion_optimizada),  # Incluye (opt.codigo.triplos, resultado.ejecucion_optimizada) en los datos o argumentos de la expresión iniciada en la línea 77.
    ):  # Cierra la expresión iniciada en la línea 77.
        asignaciones = [t for t in triplos if t.operador == "ASIGNAR_VLSM"]  # Establece asignaciones con [t for t in triplos if t.operador == 'ASIGNAR_VLSM'] para preparar o registrar el estado de prueba.
        assert [(t.origen.indice_bloque, t.origen.indice_host) for t in asignaciones] == origenes  # Comprueba que [(t.origen.indice_bloque, t.origen.indice_host) for t in asignaciones] sea igual a origenes.
        if lineas is not None:  # Selecciona este caso cuando lineas no sea None (ausente).
            assert [t.origen.linea_origen for t in asignaciones] == [  # Comprueba que [t.origen.linea_origen for t in asignaciones] sea igual a [lineas[bloque] for bloque, _ in origenes].
                lineas[bloque] for bloque, _ in origenes  # Completa la comparación de esta aserción con lineas[bloque] for bloque, _ in origenes.
            ]  # Cierra la expresión iniciada en la línea 84.
        valores = [ejecucion.valores[t.indice] for t in asignaciones]  # Establece valores con [ejecucion.valores[t.indice] for t in asignaciones] para preparar o registrar el estado de prueba.
        assert all(isinstance(v, AsignacionVLSM) for v in valores)  # Comprueba que se cumplan todas las condiciones del recorrido (isinstance(v, AsignacionVLSM) for v in valores).
        assert [(int(v.subred.network_address), int(v.subred.broadcast_address),  # Comprueba que [(int(v.subred.network_address), int(v.subred.broadcast_address), v.subred.prefixlen, v.hosts) for v in valores] sea igual a esperados.
                 v.subred.prefixlen, v.hosts) for v in valores] == esperados  # Completa la comparación de esta aserción con v.subred.prefixlen, v.hosts) for v in valores] == esperados.
    for subred, (inicio, fin, prefijo, hosts) in zip(resultado.subredes_vlsm, esperados):  # Recorre zip(resultado.subredes_vlsm, esperados) y asigna cada elemento a (subred, (inicio, fin, prefijo, hosts)).
        assert subred.direccion_de_red == str(IPv4Address(inicio))  # Comprueba que dirección de red de subred sea igual a str(IPv4Address(inicio)).
        assert subred.direccion_de_broadcast == str(IPv4Address(fin))  # Comprueba que broadcast de subred sea igual a str(IPv4Address(fin)).
        assert subred.nueva_mascara == f"/{prefijo}"  # Comprueba que máscara CIDR de subred sea igual a f'/{prefijo}'.
        assert subred.hosts_solicitados == hosts  # Comprueba que hosts solicitados de subred sea igual a hosts.
        assert subred.hosts_disponibles == fin - inicio - 1  # Comprueba que hosts utilizables de subred sea igual a fin - inicio - 1.
        assert subred.primera_ip_utilizable == str(IPv4Address(inicio + 1))  # Comprueba que primera IP utilizable de subred sea igual a str(IPv4Address(inicio + 1)).
        assert subred.ultima_ip_utilizable == str(IPv4Address(fin - 1))  # Comprueba que última IP utilizable de subred sea igual a str(IPv4Address(fin - 1)).
        assert subred.mascara_decimal == str(IPv4Network((inicio, prefijo)).netmask)  # Comprueba que máscara decimal de subred sea igual a str(IPv4Network((inicio, prefijo)).netmask).
    assert resultado.codigo_objeto is not None  # Comprueba que resultado del ensamblado de resultado no sea None (ausente).
    assert resultado.codigo_objeto.ensamblador == resultado.ensamblador  # Comprueba que texto ensamblador de resultado del ensamblado de resultado sea igual a texto ensamblador de resultado.
    return esperados  # Devuelve esperados al llamador de la prueba.


def fronteras():  # Genera solicitudes alrededor de potencias de dos para probar los cambios de prefijo.
    # Cada solicitud ocupa su propia red /8, evitando conflictos entre bloques.
    cantidades = [1, 2] + [h for k in range(3, 24)  # Establece cantidades con [1, 2] + [h for k in range(3, 24) for h in (2 ** k - 3, 2 ** k - 2, 2 ** k - 1)] para preparar o registrar el estado de prueba.
                            for h in (2**k - 3, 2**k - 2, 2**k - 1)]  # Completa el recorrido de la comprensión con for h in (2**k - 3, 2**k - 2, 2**k - 1)].
    cantidades += [16777213, 16777214]  # Actualiza cantidades mediante cantidades += [16777213, 16777214] para continuar el cálculo o recorrido.
    return [(f"{i+10}.0.0.0", 8, [h]) for i, h in enumerate(cantidades)]  # Devuelve [(f'{i + 10}.0.0.0', 8, [h]) for i, h in enumerate(cantidades)] al llamador de la prueba.


GRANDE = [("172.16.0.0", 16, [1, 14, 30, 7, 2, 62] * 64)]  # Establece GRANDE con [('172.16.0.0', 16, [1, 14, 30, 7, 2, 62] * 64)] para preparar o registrar el estado de prueba.
CASOS = [  # Prepara CASOS con los datos de prueba declarados en esta expresión.
    [("0.0.0.0", 30, [1])],  # Incluye [("0.0.0.0", 30, [1])] en los datos o argumentos de la expresión iniciada en la línea 114.
    [("255.255.255.252", 30, [2])],  # Incluye [("255.255.255.252", 30, [2])] en los datos o argumentos de la expresión iniciada en la línea 114.
    [("192.168.1.0", 24, [30, 126, 30, 62])],  # Incluye [("192.168.1.0", 24, [30, 126, 30, 62])] en los datos o argumentos de la expresión iniciada en la línea 114.
    [("192.168.0.0", 24, [20, 20, 1, 20]), ("10.0.0.0", 8, [16777214])],  # Incluye [("192.168.0.0", 24, [20, 20, 1, 20]), ("10.0.0.0", 8, [16777214])] en los datos o argumentos de la expresión iniciada en la línea 114.
    fronteras(),  # Incluye fronteras() en los datos o argumentos de la expresión iniciada en la línea 114.
    GRANDE,  # Incluye GRANDE en los datos o argumentos de la expresión iniciada en la línea 114.
]  # Cierra la expresión iniciada en la línea 114.


@pytest.mark.parametrize("especificaciones", CASOS,  # Parametriza la prueba para ejecutar cada caso de 'especificaciones' con los valores declarados.
                         ids=["ipv4-cero", "ipv4-maxima", "capacidad-exacta",  # Completa la parametrización o requisitos del decorador con ids=["ipv4-cero", "ipv4-maxima", "capacidad-exacta".
                              "varias-redes", "fronteras-potencias", "384-solicitudes"])  # Completa la parametrización o requisitos del decorador con "varias-redes", "fronteras-potencias", "384-solicitudes"]).
def prueba_regresion_integral(especificaciones):  # Define el caso de prueba: regresion integral.
    servicio = servicio_simulado()  # Guarda en servicio el resultado de servicio_simulado().
    resultado = FlujoCompilacion(servicio).analizar(fuente_de(especificaciones))  # Guarda en resultado el resultado de FlujoCompilacion(servicio).analizar(fuente_de(especificaciones)).
    assert not resultado.tiene_errores, resultado.diagnosticos  # Comprueba que no se cumpla indicador de errores de resultado.
    comprobar(resultado, especificaciones, list(range(1, len(especificaciones) + 1)))  # Invoca comprobar con resultado, especificaciones, list(range(1, len(especificaciones) + 1)).
    servicio.ensamblar.assert_called_once_with(resultado.ensamblador)  # Comprueba que servicio.ensamblar se invocó una sola vez con resultado.ensamblador.


@pytest.mark.parametrize("semilla", [14, 2026, 140])  # Parametriza la prueba para ejecutar cada caso de 'semilla' con los valores declarados.
def prueba_combinaciones_reproducibles(semilla):  # Define el caso de prueba: combinaciones reproducibles.
    rng = random.Random(semilla)  # Guarda en rng el resultado de random.Random(semilla).
    especificaciones = [  # Establece especificaciones con [(f'10.{i}.0.0', 16, [rng.randint(1, 510) for _ in range(48)]) for i in range(4)] para preparar o registrar el estado de prueba.
        (f"10.{i}.0.0", 16, [rng.randint(1, 510) for _ in range(48)])  # Incluye (f"10.{i}.0.0", 16, [rng.randint(1, 510) for _ in range(48)]) en los datos o argumentos de la expresión iniciada en la línea 138.
        for i in range(4)  # Completa el recorrido de la comprensión con for i in range(4).
    ]  # Cierra la expresión iniciada en la línea 138.
    resultado = FlujoCompilacion(servicio_simulado()).analizar(fuente_de(especificaciones))  # Guarda en resultado el resultado de FlujoCompilacion(servicio_simulado()).analizar(fuente_de(especificaciones)).
    assert not resultado.tiene_errores, resultado.diagnosticos  # Comprueba que no se cumpla indicador de errores de resultado.
    comprobar(resultado, especificaciones)  # Invoca comprobar con resultado, especificaciones.


def prueba_recuperacion_entre_redes_validas():  # Define el caso de prueba: recuperacion entre redes validas.
    especificaciones = [("10.0.0.0", 24, [50, 1]), ("10.0.2.0", 24, [2, 30])]  # Establece especificaciones con [('10.0.0.0', 24, [50, 1]), ('10.0.2.0', 24, [2, 30])] para preparar o registrar el estado de prueba.
    fuente = ("IP 10.0.0.0 MASK /24 HOSTS 50,1 NAME Red0\n"  # Establece fuente con 'IP 10.0.0.0 MASK /24 HOSTS 50,1 NAME Red0\nIP 10.0.1.0 MASK /30 HOSTS 50\nIP 10.0.2.0 MASK /24 HOSTS 2,30 NAME Red1' para preparar o registrar el estado de prueba.
              "IP 10.0.1.0 MASK /30 HOSTS 50\n"  # Incluye "IP 10.0.1.0 MASK /30 HOSTS 50\n" en los datos o argumentos de la expresión iniciada en la línea 149.
              "IP 10.0.2.0 MASK /24 HOSTS 2,30 NAME Red1")  # Incluye "IP 10.0.2.0 MASK /24 HOSTS 2,30 NAME Red1") en los datos o argumentos de la expresión iniciada en la línea 149.
    resultado = FlujoCompilacion(servicio_simulado()).analizar(fuente)  # Guarda en resultado el resultado de FlujoCompilacion(servicio_simulado()).analizar(fuente).
    assert resultado.tiene_errores  # Comprueba que indicador de errores de resultado sea verdadero.
    assert any(d.codigo == "ADV-001" for d in resultado.diagnosticos)  # Comprueba que se cumpla al menos una condición del recorrido (d.codigo == 'ADV-001' for d in resultado.diagnosticos).
    comprobar(resultado, especificaciones, [1, 3])  # Invoca comprobar con resultado, especificaciones, [1, 3].
    assert "0x0A000100" not in resultado.ensamblador  # Comprueba que '0x0A000100' no esté contenido en texto ensamblador de resultado.


def prueba_rechazo_capacidad_excedida():  # Define el caso de prueba: rechazo capacidad excedida.
    servicio = servicio_simulado()  # Guarda en servicio el resultado de servicio_simulado().
    resultado = FlujoCompilacion(servicio).analizar("IP 192.168.0.0 MASK /24 HOSTS 126,126,1")  # Guarda en resultado el resultado de FlujoCompilacion(servicio).analizar('IP 192.168.0.0 MASK /24 HOSTS 126,126,1').
    assert resultado.tiene_errores  # Comprueba que indicador de errores de resultado sea verdadero.
    assert any(d.codigo == "SEM-004" for d in resultado.diagnosticos)  # Comprueba que se cumpla al menos una condición del recorrido (d.codigo == 'SEM-004' for d in resultado.diagnosticos).
    assert not resultado.bloques_validos and not resultado.subredes_vlsm  # Comprueba que no se cumpla bloques válidos de resultado y que no se cumpla subredes VLSM de resultado.
    assert resultado.ensamblador is None and resultado.codigo_objeto is None  # Comprueba que texto ensamblador de resultado sea exactamente None (ausente) y que resultado del ensamblado de resultado sea exactamente None (ausente).
    servicio.ensamblar.assert_not_called()  # Comprueba que no se invocó servicio.ensamblar.


@pytest.mark.skipif(  # Omite la prueba cuando no se cumplen sus requisitos de plataforma o herramientas.
    sys.platform != "win32" or platform.machine().upper() not in {"AMD64", "X86_64"}  # Completa la parametrización o requisitos del decorador con sys.platform != "win32" or platform.machine().upper() not in {"AMD64", "X86_64"}.
    or not shutil.which("nasm") or not shutil.which("lld-link"),  # Completa la parametrización o requisitos del decorador con or not shutil.which("nasm") or not shutil.which("lld-link").
    reason="Requiere Windows AMD64, NASM y lld-link en PATH",  # Completa la parametrización o requisitos del decorador con reason="Requiere Windows AMD64, NASM y lld-link en PATH".
)  # Completa la parametrización o requisitos del decorador con ).
@pytest.mark.parametrize("especificaciones", [CASOS[2], CASOS[3], GRANDE],  # Parametriza la prueba para ejecutar cada caso de 'especificaciones' con los valores declarados.
                         ids=["capacidad-exacta", "varias-redes", "384-solicitudes"])  # Completa la parametrización o requisitos del decorador con ids=["capacidad-exacta", "varias-redes", "384-solicitudes"]).
def prueba_objeto_integrado_ejecutable(especificaciones, tmp_path):  # Define el caso de prueba: objeto integrado ejecutable.
    # Se enlaza exactamente el objeto producido por FlujoCompilacion,
    # sin regenerarlo mediante llamadas directas al optimizador o generador.
    resultado = FlujoCompilacion().analizar(fuente_de(especificaciones))  # Guarda en resultado el resultado de FlujoCompilacion().analizar(fuente_de(especificaciones)).
    assert not resultado.tiene_errores, resultado.diagnosticos  # Comprueba que no se cumpla indicador de errores de resultado.
    esperados = comprobar(resultado, especificaciones)  # Guarda en esperados el resultado de comprobar(resultado, especificaciones).
    objeto = tmp_path / "integrado.obj"  # Establece objeto con tmp_path / 'integrado.obj' para preparar o registrar el estado de prueba.
    dll = tmp_path / "integrado.dll"  # Establece dll con tmp_path / 'integrado.dll' para preparar o registrar el estado de prueba.
    objeto.write_bytes(resultado.codigo_objeto.objeto)  # Escribe los bytes de prueba resultado.codigo_objeto.objeto en objeto.
    assert objeto.read_bytes()[:2] == b"\x64\x86"  # Comprueba que bytes leídos de objeto en el índice :2 sea igual a b'd\x86'.
    assert extraer_codigo_maquina(objeto.read_bytes()) == resultado.codigo_objeto.codigo_maquina  # Comprueba que extraer_codigo_maquina(objeto.read_bytes()) sea igual a bytes de la sección .text de resultado del ensamblado de resultado.
    enlace = subprocess.run(  # Prepara enlace con los datos de prueba declarados en esta expresión.
        [shutil.which("lld-link"), "/dll", "/noentry", "/nodefaultlib",  # Incluye [shutil.which("lld-link"), "/dll", "/noentry", "/nodefaultlib" en los datos o argumentos de la expresión iniciada en la línea 187.
         "/machine:x64", "/export:tnf_calcular_vlsm", f"/out:{dll}", str(objeto)],  # Incluye "/machine:x64", "/export:tnf_calcular_vlsm", f"/out:{dll}", str(objeto)] en los datos o argumentos de la expresión iniciada en la línea 187.
        cwd=tmp_path, capture_output=True, text=True, timeout=30,  # Configura los argumentos de esta llamada: cwd=tmp_path, capture_output=True, text=True, timeout=30.
    )  # Cierra la expresión iniciada en la línea 187.
    assert enlace.returncode == 0, enlace.stderr + enlace.stdout  # Comprueba que código de salida de enlace sea igual a 0.
    # Solo código producido por entradas fijas de prueba; nunca archivos externos.
    capacidad = len(esperados) + 1  # Establece capacidad con len(esperados) + 1 para preparar o registrar el estado de prueba.
    proceso = subprocess.run(  # Guarda en proceso el resultado de subprocess.run([sys.executable, '-X', 'faulthandler', '-c', EJECUTOR, str(dll), str(capacidad), '0'], capture_output=True, text=True, timeout=30).
        [sys.executable, "-X", "faulthandler", "-c", EJECUTOR,  # Incluye [sys.executable, "-X", "faulthandler", "-c", EJECUTOR en los datos o argumentos de la expresión iniciada en la línea 195.
         str(dll), str(capacidad), "0"],  # Incluye str(dll), str(capacidad), "0"] en los datos o argumentos de la expresión iniciada en la línea 195.
        capture_output=True, text=True, timeout=30,  # Configura los argumentos de esta llamada: capture_output=True, text=True, timeout=30.
    )  # Cierra la expresión iniciada en la línea 195.
    assert proceso.returncode == 0, proceso.stderr  # Comprueba que código de salida de proceso sea igual a 0.
    retorno, datos = json.loads(proceso.stdout)  # Guarda en (retorno, datos) el resultado de json.loads(proceso.stdout).
    assert retorno == len(esperados)  # Comprueba que retorno sea igual a el número de elementos de esperados.
    # El registro extra del búfer debe quedar intacto (inicializado a cero).
    assert datos == [v for registro in esperados for v in registro] + [0, 0, 0, 0]  # Comprueba que datos sea igual a [v for registro in esperados for v in registro] + [0, 0, 0, 0].
