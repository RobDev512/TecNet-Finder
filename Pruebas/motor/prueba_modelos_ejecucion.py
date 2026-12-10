
"""Pruebas de los modelos de ejecución nativa."""

import pytest

from Motor.compilacion.modelos_ejecucion import (
    RegistroNativo,
    ResultadoEjecucionNativa,
)


def prueba_registro_vlsm():
    registro = RegistroNativo(
        0xC0A80100,
        0xC0A8013F,
        26,
        50,
    )

    assert registro.direccion_red == "192.168.1.0"
    assert registro.direccion_broadcast == "192.168.1.63"
    assert registro.cidr == "/26"
    assert registro.mascara == "255.255.255.192"
    assert registro.hosts_disponibles == 62
    assert registro.primera_ip == "192.168.1.1"
    assert registro.ultima_ip == "192.168.1.62"

    assert registro.como_tupla() == (
        0xC0A80100,
        0xC0A8013F,
        26,
        50,
    )


def prueba_limite_ipv4():
    registro = RegistroNativo(
        0xFFFFFFFC,
        0xFFFFFFFF,
        30,
        2,
    )

    assert registro.direccion_broadcast == "255.255.255.255"
    assert registro.primera_ip == "255.255.255.253"
    assert registro.ultima_ip == "255.255.255.254"


@pytest.mark.parametrize("datos", [
    (-1, 63, 26, 50),
    (0, 0x100000000, 26, 50),
    (0, 63, 33, 50),
    (0, 1, 31, 1),
    (0, 63, 26, 0),
    (0, 63, 26, 63),
    (1, 63, 26, 50),
    (0, 62, 26, 50),
    (False, 63, 26, 50),
])
def prueba_registro_invalido(datos):
    with pytest.raises(ValueError):
        RegistroNativo(*datos)


def prueba_resultado_correcto():
    registro = RegistroNativo(0, 63, 26, 50)

    resultado = ResultadoEjecucionNativa(
        1,
        2,
        (registro,),
    )

    assert resultado.exitoso
    assert resultado.cantidad_subredes == 1
    assert resultado.bytes_capacidad == 32
    assert resultado.bytes_resultados == 16
    assert resultado.error_nativo is None


def prueba_resultado_vacio():
    resultado = ResultadoEjecucionNativa(0, 0, ())

    assert resultado.exitoso
    assert resultado.cantidad_subredes == 0


@pytest.mark.parametrize("retorno,error", [
    (-1, "BUFFER_INVALIDO"),
    (-2, "ERROR_RED"),
])
def prueba_error_nativo(retorno, error):
    resultado = ResultadoEjecucionNativa(retorno, 1, ())

    assert not resultado.exitoso
    assert resultado.error_nativo == error
    assert resultado.bytes_resultados == 0


@pytest.mark.parametrize("retorno,capacidad", [
    (2, 1),
    (1, 1),
    (-3, 1),
    (0, -1),
])
def prueba_resultado_inconsistente(retorno, capacidad):
    with pytest.raises(ValueError):
        ResultadoEjecucionNativa(retorno, capacidad, ())


def prueba_error_con_resultados_parciales():
    registro = RegistroNativo(0, 63, 26, 50)

    with pytest.raises(ValueError):
        ResultadoEjecucionNativa(-2, 1, (registro,))
