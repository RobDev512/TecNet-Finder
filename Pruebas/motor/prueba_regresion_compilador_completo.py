"""Regresiones finales del compilador TNF desde el DSL hasta COFF.

La referencia calcula los tamaños por duplicación, sin reutilizar el
optimizador, el intérprete ni la calculadora VLSM de la aplicación.
"""
from ipaddress import IPv4Address, IPv4Network
import json
import platform
import random
import shutil
import subprocess
import sys
from unittest.mock import Mock

import pytest

from Motor.compilacion.codigo_objeto import ResultadoCodigoObjeto, extraer_codigo_maquina
from Motor.compilacion.ensamblador_objeto import EnsambladorObjeto
from Motor.compilacion.flujo_compilacion import FlujoCompilacion
from Motor.compilacion.interprete_triplos import AsignacionVLSM
from Pruebas.motor.prueba_ejecucion_codigo_objeto import EJECUTOR


def fuente_de(especificaciones):
    return "\n".join(
        f"IP {ip} MASK /{prefijo} HOSTS {','.join(map(str, hosts))} NAME Red{i}"
        for i, (ip, prefijo, hosts) in enumerate(especificaciones)
    )


def referencia(especificaciones):
    registros = []
    origenes = []
    for bloque, (ip, prefijo, hosts) in enumerate(especificaciones):
        red = IPv4Network(f"{ip}/{prefijo}")
        cursor = int(red.network_address)
        # sorted es estable: solicitudes iguales mantienen su orden original.
        for indice, cantidad in sorted(enumerate(hosts), key=lambda par: -par[1]):
            tamano, bits = 1, 0
            while tamano < cantidad + 2:
                tamano *= 2
                bits += 1
            fin = cursor + tamano - 1
            assert cursor % tamano == 0
            assert fin <= int(red.broadcast_address)
            registros.append((cursor, fin, 32 - bits, cantidad))
            origenes.append((bloque, indice))
            cursor = fin + 1
    return registros, origenes


def servicio_simulado():
    servicio = Mock(spec=EnsambladorObjeto)
    servicio.ensamblar.side_effect = lambda asm: ResultadoCodigoObjeto(
        asm, b"objeto simulado", "listado simulado", b"\xc3"
    )
    return servicio


def comprobar(resultado, especificaciones, lineas=None):
    esperados, origenes = referencia(especificaciones)
    cantidad = len(esperados)
    assert resultado.fallo_etapa_posterior is None
    assert len(resultado.bloques_validos) == len(especificaciones)
    assert len(resultado.subredes_vlsm) == cantidad
    original = resultado.codigo_intermedio.triplos
    opt = resultado.optimizacion
    assert len(original) == len(especificaciones) + 7 * cantidad
    assert opt.cantidad_optimizada == len(especificaciones) + 3 * cantidad
    assert opt.instrucciones_eliminadas == 4 * cantidad
    assert len(opt.cambios) == cantidad
    assert all(c.codigo == "OPT001" for c in opt.cambios)
    assert sorted(opt.correspondencia.values()) == list(range(opt.cantidad_optimizada))
    for viejo, nuevo in opt.correspondencia.items():
        assert original[viejo].origen == opt.codigo.triplos[nuevo].origen
        assert resultado.ejecucion_intermedia.valores[viejo] == resultado.ejecucion_optimizada.valores[nuevo]
    for triplos, ejecucion in (
        (original, resultado.ejecucion_intermedia),
        (opt.codigo.triplos, resultado.ejecucion_optimizada),
    ):
        asignaciones = [t for t in triplos if t.operador == "ASIGNAR_VLSM"]
        assert [(t.origen.indice_bloque, t.origen.indice_host) for t in asignaciones] == origenes
        if lineas is not None:
            assert [t.origen.linea_origen for t in asignaciones] == [
                lineas[bloque] for bloque, _ in origenes
            ]
        valores = [ejecucion.valores[t.indice] for t in asignaciones]
        assert all(isinstance(v, AsignacionVLSM) for v in valores)
        assert [(int(v.subred.network_address), int(v.subred.broadcast_address),
                 v.subred.prefixlen, v.hosts) for v in valores] == esperados
    for subred, (inicio, fin, prefijo, hosts) in zip(resultado.subredes_vlsm, esperados):
        assert subred.direccion_de_red == str(IPv4Address(inicio))
        assert subred.direccion_de_broadcast == str(IPv4Address(fin))
        assert subred.nueva_mascara == f"/{prefijo}"
        assert subred.hosts_solicitados == hosts
        assert subred.hosts_disponibles == fin - inicio - 1
        assert subred.primera_ip_utilizable == str(IPv4Address(inicio + 1))
        assert subred.ultima_ip_utilizable == str(IPv4Address(fin - 1))
        assert subred.mascara_decimal == str(IPv4Network((inicio, prefijo)).netmask)
    assert resultado.codigo_objeto is not None
    assert resultado.codigo_objeto.ensamblador == resultado.ensamblador
    return esperados


def fronteras():
    # Cada solicitud ocupa su propia red /8, evitando conflictos entre bloques.
    cantidades = [1, 2] + [h for k in range(3, 24)
                            for h in (2**k - 3, 2**k - 2, 2**k - 1)]
    cantidades += [16777213, 16777214]
    return [(f"{i+10}.0.0.0", 8, [h]) for i, h in enumerate(cantidades)]


GRANDE = [("172.16.0.0", 16, [1, 14, 30, 7, 2, 62] * 64)]
CASOS = [
    [("0.0.0.0", 30, [1])],
    [("255.255.255.252", 30, [2])],
    [("192.168.1.0", 24, [30, 126, 30, 62])],
    [("192.168.0.0", 24, [20, 20, 1, 20]), ("10.0.0.0", 8, [16777214])],
    fronteras(),
    GRANDE,
]


@pytest.mark.parametrize("especificaciones", CASOS,
                         ids=["ipv4-cero", "ipv4-maxima", "capacidad-exacta",
                              "varias-redes", "fronteras-potencias", "384-solicitudes"])
def prueba_regresion_integral(especificaciones):
    servicio = servicio_simulado()
    resultado = FlujoCompilacion(servicio).analizar(fuente_de(especificaciones))
    assert not resultado.tiene_errores, resultado.diagnosticos
    comprobar(resultado, especificaciones, list(range(1, len(especificaciones) + 1)))
    servicio.ensamblar.assert_called_once_with(resultado.ensamblador)


@pytest.mark.parametrize("semilla", [14, 2026, 140])
def prueba_combinaciones_reproducibles(semilla):
    rng = random.Random(semilla)
    especificaciones = [
        (f"10.{i}.0.0", 16, [rng.randint(1, 510) for _ in range(48)])
        for i in range(4)
    ]
    resultado = FlujoCompilacion(servicio_simulado()).analizar(fuente_de(especificaciones))
    assert not resultado.tiene_errores, resultado.diagnosticos
    comprobar(resultado, especificaciones)


def prueba_recuperacion_entre_redes_validas():
    especificaciones = [("10.0.0.0", 24, [50, 1]), ("10.0.2.0", 24, [2, 30])]
    fuente = ("IP 10.0.0.0 MASK /24 HOSTS 50,1 NAME Red0\n"
              "IP 10.0.1.0 MASK /30 HOSTS 50\n"
              "IP 10.0.2.0 MASK /24 HOSTS 2,30 NAME Red1")
    resultado = FlujoCompilacion(servicio_simulado()).analizar(fuente)
    assert resultado.tiene_errores
    assert any(d.codigo == "ADV-001" for d in resultado.diagnosticos)
    comprobar(resultado, especificaciones, [1, 3])
    assert "0x0A000100" not in resultado.ensamblador


def prueba_rechazo_capacidad_excedida():
    servicio = servicio_simulado()
    resultado = FlujoCompilacion(servicio).analizar("IP 192.168.0.0 MASK /24 HOSTS 126,126,1")
    assert resultado.tiene_errores
    assert any(d.codigo == "SEM-004" for d in resultado.diagnosticos)
    assert not resultado.bloques_validos and not resultado.subredes_vlsm
    assert resultado.ensamblador is None and resultado.codigo_objeto is None
    servicio.ensamblar.assert_not_called()


@pytest.mark.skipif(
    sys.platform != "win32" or platform.machine().upper() not in {"AMD64", "X86_64"}
    or not shutil.which("nasm") or not shutil.which("lld-link"),
    reason="Requiere Windows AMD64, NASM y lld-link en PATH",
)
@pytest.mark.parametrize("especificaciones", [CASOS[2], CASOS[3], GRANDE],
                         ids=["capacidad-exacta", "varias-redes", "384-solicitudes"])
def prueba_objeto_integrado_ejecutable(especificaciones, tmp_path):
    # Se enlaza exactamente el objeto producido por FlujoCompilacion,
    # sin regenerarlo mediante llamadas directas al optimizador o generador.
    resultado = FlujoCompilacion().analizar(fuente_de(especificaciones))
    assert not resultado.tiene_errores, resultado.diagnosticos
    esperados = comprobar(resultado, especificaciones)
    objeto = tmp_path / "integrado.obj"
    dll = tmp_path / "integrado.dll"
    objeto.write_bytes(resultado.codigo_objeto.objeto)
    assert objeto.read_bytes()[:2] == b"\x64\x86"
    assert extraer_codigo_maquina(objeto.read_bytes()) == resultado.codigo_objeto.codigo_maquina
    enlace = subprocess.run(
        [shutil.which("lld-link"), "/dll", "/noentry", "/nodefaultlib",
         "/machine:x64", "/export:tnf_calcular_vlsm", f"/out:{dll}", str(objeto)],
        cwd=tmp_path, capture_output=True, text=True, timeout=30,
    )
    assert enlace.returncode == 0, enlace.stderr + enlace.stdout
    # Solo código producido por entradas fijas de prueba; nunca archivos externos.
    capacidad = len(esperados) + 1
    proceso = subprocess.run(
        [sys.executable, "-X", "faulthandler", "-c", EJECUTOR,
         str(dll), str(capacidad), "0"],
        capture_output=True, text=True, timeout=30,
    )
    assert proceso.returncode == 0, proceso.stderr
    retorno, datos = json.loads(proceso.stdout)
    assert retorno == len(esperados)
    # El registro extra del búfer debe quedar intacto (inicializado a cero).
    assert datos == [v for registro in esperados for v in registro] + [0, 0, 0, 0]
