"""Comprueba procedencia, equivalencia, exportación y ejecución externa."""

import platform
import shutil
import subprocess
import sys
from unittest.mock import Mock

import pytest

from Motor.compilacion.codigo_objeto import ResultadoCodigoObjeto
from Motor.compilacion.ejecucion_nativa import ErrorEjecucionNativa
from Motor.compilacion.enlazador_objeto import EnlazadorObjeto, ErrorEnlazado
from Motor.compilacion.ensamblador_objeto import EnsambladorObjeto, ErrorEnsamblado
from Motor.compilacion.flujo_compilacion import FlujoCompilacion
from Motor.compilacion.integracion_ejecucion_nativa import (
    ejecutar_compilacion, exportar_ejecucion_txt, generar_texto_ejecucion,
    obtener_referencias,
)
from Motor.compilacion.ejecucion_externa import generar_script_powershell
from Motor.compilacion.modelos_ejecucion import RegistroNativo, ResultadoEjecucionNativa

FUENTE = ("IP 192.168.1.0 MASK /24 HOSTS 10,50,30 NAME Oficina\n"
          "IP 255.255.255.252 MASK /30 HOSTS 2")

REGISTROS = (
    RegistroNativo(0xC0A80100, 0xC0A8013F, 26, 50),
    RegistroNativo(0xC0A80140, 0xC0A8015F, 27, 30),
    RegistroNativo(0xC0A80160, 0xC0A8016F, 28, 10),
    RegistroNativo(0xFFFFFFFC, 0xFFFFFFFF, 30, 2),
)


def compilar_simulado(fuente):
    ensamblador = Mock()
    ensamblador.ensamblar.side_effect = lambda asm: ResultadoCodigoObjeto(
        asm, b"COFF simulado", "", b"codigo simulado")
    return FlujoCompilacion(ensamblador).analizar(fuente)


def servicio_simulado(registros=REGISTROS, capacidad=4, retorno=None):
    servicio = Mock()
    servicio.ejecutar.return_value = ResultadoEjecucionNativa(
        len(registros) if retorno is None else retorno, capacidad, registros)
    return servicio


def prueba_equivalencia_y_origen(tmp_path):
    compilacion = compilar_simulado(FUENTE)
    servicio = servicio_simulado()
    salida = ejecutar_compilacion(compilacion, servicio)
    servicio.ejecutar.assert_called_once_with(compilacion.codigo_objeto, 4)
    assert salida.equivalente and not salida.parcial
    assert [f.indice_host for f in salida.filas] == [1, 2, 0, 0]
    assert [f.linea_origen for f in salida.filas] == [1, 1, 1, 2]
    assert salida.filas[-1].nombre_red == "255.255.255.252"
    assert [f.como_subred() for f in salida.filas] == compilacion.subredes_vlsm
    texto = generar_texto_ejecucion(salida)
    assert "Subredes generadas: 4" in texto
    assert "Oficina | 50 | 62 | 192.168.1.0 | /26" in texto
    ruta = exportar_ejecucion_txt(salida, tmp_path / "salida.txt")
    assert ruta.read_text(encoding="utf-8") == texto


def prueba_diferencia_no_publica():
    compilacion = compilar_simulado(FUENTE)
    diferente = (RegistroNativo(0xC0A80100, 0xC0A8013F, 26, 49), *REGISTROS[1:])
    with pytest.raises(ErrorEjecucionNativa) as error:
        ejecutar_compilacion(compilacion, servicio_simulado(diferente))
    assert error.value.codigo == "DIFERENCIA_VLSM"


def prueba_cantidad_distinta():
    with pytest.raises(ErrorEjecucionNativa) as error:
        ejecutar_compilacion(compilar_simulado(FUENTE), servicio_simulado(REGISTROS[:3]))
    assert error.value.codigo == "DIFERENCIA_VLSM"


def prueba_error_nativo_no_publica():
    with pytest.raises(ErrorEjecucionNativa) as error:
        ejecutar_compilacion(compilar_simulado(FUENTE), servicio_simulado((), retorno=-1))
    assert error.value.codigo == "BUFFER_INVALIDO"


def prueba_objeto_ausente():
    compilacion = FlujoCompilacion().analizar(FUENTE, ensamblar=False)
    servicio = Mock()
    with pytest.raises(ErrorEjecucionNativa) as error:
        ejecutar_compilacion(compilacion, servicio)
    assert error.value.codigo == "OBJETO_NO_DISPONIBLE"
    servicio.ejecutar.assert_not_called()


def prueba_parcial():
    fuente = FUENTE + "\nIP 172.16.0.0 MASK /30 HOSTS 50"
    compilacion = compilar_simulado(fuente)
    assert compilacion.tiene_errores
    salida = ejecutar_compilacion(compilacion, servicio_simulado())
    assert salida.parcial and len(salida.filas) == 4
    assert "entrada parcial" in generar_texto_ejecucion(salida)


def cuerpo(script):
    assert script.isascii()
    lineas = script.splitlines()
    assert lineas[1] == "@'" and lineas[-1] == "'@ | python -"
    return "\n".join(lineas[2:-1])


@pytest.mark.parametrize("usar_objeto", [False, True])
def prueba_script_generado(usar_objeto):
    compilacion = compilar_simulado(FUENTE)
    script = generar_script_powershell(compilacion, usar_objeto=usar_objeto)
    espacio = {"__name__": "prueba"}
    exec(compile(cuerpo(script), "<script generado>", "exec"), espacio)
    compile(espacio["WORKER"], "<proceso auxiliar externo>", "exec")
    assert len(espacio["REFERENCIAS"]) == 4
    assert espacio["MODO"] == ("objeto" if usar_objeto else "ensamblador")
    assert espacio["OBJETO"] if usar_objeto else espacio["ENSAMBLADOR"]


def exigir_herramientas():
    if sys.platform != "win32" or platform.machine().upper() not in {"AMD64", "X86_64"}:
        pytest.skip("Requiere Windows x64.")
    try:
        EnsambladorObjeto().resolver_ejecutable()
        EnlazadorObjeto().resolver_ejecutable()
    except (ErrorEnsamblado, ErrorEnlazado) as error:
        pytest.skip(str(error))


def prueba_integracion_real():
    exigir_herramientas()
    compilacion = FlujoCompilacion().analizar(FUENTE)
    salida = ejecutar_compilacion(compilacion)
    assert tuple(f.registro for f in salida.filas) == REGISTROS


@pytest.mark.parametrize("usar_objeto", [False, True])
def prueba_programa_externo_real(usar_objeto):
    exigir_herramientas()
    compilacion = FlujoCompilacion().analizar(FUENTE)
    programa = cuerpo(generar_script_powershell(compilacion, usar_objeto=usar_objeto))
    proceso = subprocess.run([sys.executable, "-"], input=programa.encode("ascii"),
                             capture_output=True, timeout=90)
    assert proceso.returncode == 0, proceso.stderr
    texto = proceso.stdout.decode("utf-8", errors="replace")
    assert "Subredes generadas: 4" in texto
    assert "Oficina | 50 | 62 | 192.168.1.0 | /26" in texto
    assert "255.255.255.255" in texto
