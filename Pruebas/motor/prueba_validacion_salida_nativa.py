"""Regresión final de la salida nativa, con casos de referencia independientes."""
import subprocess
import sys
from ipaddress import IPv4Network
from unittest.mock import Mock

import pytest

from Motor.compilacion.ejecucion_externa import generar_script_powershell
from Motor.compilacion.ejecucion_nativa import ErrorEjecucionNativa
from Motor.compilacion.flujo_compilacion import FlujoCompilacion
from Motor.compilacion.integracion_ejecucion_nativa import (
    ejecutar_compilacion, exportar_ejecucion_txt, obtener_referencias,
)
from Pruebas.motor.prueba_integracion_ejecucion_nativa import (
    compilar_simulado, cuerpo, exigir_herramientas,
)

# Las direcciones, prefijos, nombres y hosts esperados son independientes
# del generador de triplos, la calculadora y el intérprete del compilador.
CASOS = [
    pytest.param(
        "IP 192.168.1.0 MASK /24 HOSTS 50,30,10 NAME Oficina\n"
        "IP 10.0.0.0 MASK /24 HOSTS 100,50,20 NAME Administracion\n"
        "IP 255.255.255.252 MASK /30 HOSTS 2 NAME LimiteIPv4",
        False,
        [("Oficina", "192.168.1.0/26", 50),
         ("Oficina", "192.168.1.64/27", 30),
         ("Oficina", "192.168.1.96/28", 10),
         ("Administracion", "10.0.0.0/25", 100),
         ("Administracion", "10.0.0.128/26", 50),
         ("Administracion", "10.0.0.192/27", 20),
         ("LimiteIPv4", "255.255.255.252/30", 2)], id="limite-ipv4"),
    pytest.param(
        "IP 192.168.2.0 MASK /24 HOSTS 10,50,10",
        False,
        [("192.168.2.0", "192.168.2.0/26", 50),
         ("192.168.2.0", "192.168.2.64/28", 10),
         ("192.168.2.0", "192.168.2.80/28", 10)], id="orden-y-nombre"),
    pytest.param(
        "IP 172.16.0.0 MASK /24 HOSTS 25 NAME Laboratorio\n"
        "IP 10.0.0.0 MASK /30 HOSTS 50 NAME Invalida\n"
        "IP 255.255.255.252 MASK /30 HOSTS 2 NAME LimiteIPv4",
        True,
        [("Laboratorio", "172.16.0.0/27", 25),
         ("LimiteIPv4", "255.255.255.252/30", 2)], id="recuperacion-parcial"),
]


def columnas_esperadas(esperados):
    """Deriva las nueve columnas desde las subredes de referencia fijas."""
    filas = []
    for nombre, cidr, hosts in esperados:
        red = IPv4Network(cidr)
        filas.append((nombre, str(hosts), str(red.num_addresses - 2),
                      str(red.network_address), f"/{red.prefixlen}",
                      str(red.netmask), str(red.network_address + 1),
                      str(red.broadcast_address - 1), str(red.broadcast_address)))
    return filas


@pytest.mark.parametrize("fuente,parcial,esperados", CASOS)
def prueba_referencias_casos_finales(fuente, parcial, esperados):
    # Esta prueba no ejecuta código máquina: verifica compilación y procedencia.
    compilacion = compilar_simulado(fuente)
    assert compilacion.tiene_errores == parcial
    referencias = obtener_referencias(compilacion)
    esperado = []
    for nombre, cidr, hosts in esperados:
        red = IPv4Network(cidr)
        esperado.append((nombre, (int(red.network_address),
                                  int(red.broadcast_address), red.prefixlen, hosts)))
    assert [(r.nombre_red, r.valores) for r in referencias] == esperado


@pytest.mark.parametrize("fuente,parcial,esperados", CASOS)
def prueba_tres_modalidades_salida_completa(fuente, parcial, esperados, tmp_path):
    exigir_herramientas()
    compilacion = FlujoCompilacion().analizar(fuente)
    salida = ejecutar_compilacion(compilacion)
    assert salida.parcial == parcial and salida.equivalente
    assert salida.resultado.retorno == len(esperados)
    assert salida.resultado.bytes_resultados == 16 * len(esperados)
    filas = columnas_esperadas(esperados)
    assert [f.columnas() for f in salida.filas] == filas
    # Repetir la ejecución del objeto existente sin recompilar.
    assert ejecutar_compilacion(compilacion) == salida
    reporte = exportar_ejecucion_txt(salida, tmp_path / "interno.txt")
    lineas = [" | ".join(fila) for fila in filas]
    assert reporte.read_text(encoding="utf-8").splitlines()[8:] == lineas
    # Ejecutar ambos lanzadores desde un directorio ajeno al repositorio.
    for usar_objeto in (False, True):
        programa = cuerpo(generar_script_powershell(compilacion, usar_objeto=usar_objeto))
        proceso = subprocess.run([sys.executable, "-"], input=programa.encode("ascii"),
                                 cwd=tmp_path, capture_output=True, timeout=90)
        assert proceso.returncode == 0, proceso.stderr
        texto = proceso.stdout.decode("utf-8", errors="replace").splitlines()
        assert texto[1] == f"Subredes generadas: {len(filas)}"
        assert texto[2] == f"Retorno: {len(filas)}"
        assert texto[3] == f"Bytes de resultados: {16 * len(filas)}"
        assert texto[4] == "Equivalencia con triplos: correcta"
        assert texto[5] == ("Alcance: bloques validos (entrada parcial)" if parcial
                            else "Alcance: compilacion completa")
        assert texto[8:] == lineas


def prueba_sin_bloques_validos_no_ejecuta_ni_exporta_scripts():
    compilacion = compilar_simulado("IP 10.0.0.0 MASK /30 HOSTS 50 NAME Invalida")
    assert compilacion.tiene_errores and not compilacion.bloques_validos
    servicio = Mock()
    with pytest.raises(ErrorEjecucionNativa):
        ejecutar_compilacion(compilacion, servicio)
    servicio.ejecutar.assert_not_called()
    for modo in (False, True):
        with pytest.raises(ErrorEjecucionNativa):
            generar_script_powershell(compilacion, usar_objeto=modo)
