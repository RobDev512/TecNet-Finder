"""Pruebas del generador escrito manualmente; no requieren NASM."""
import pytest
from Compilador.generador_codigo_objeto import GeneradorCodigoObjeto
from Compilador.generador_triplos import GeneradorTriplos
from Compilador.optimizador_local import OptimizadorLocal
from Motor.compilacion.modelos import BloqueRed
from Motor.compilacion.triplos import ReferenciaTriplo, ResultadoIntermedio


def optimizar(bloques):
    return OptimizadorLocal().optimizar(GeneradorTriplos().generar(bloques)).codigo


@pytest.mark.parametrize("hosts", [1, 2, 3, 6, 7, 30, 31, 50, 62, 63, 16777214])
def prueba_tamano_y_traduccion(hosts):
    codigo = optimizar([BloqueRed("10.0.0.0", "/8", [hosts], None, 1)])
    anterior = codigo.triplos
    texto = GeneradorCodigoObjeto().generar(codigo)
    assert codigo.triplos == anterior
    assert f"mov r9d, {1 << (hosts + 1).bit_length()}\n" in texto
    assert f"mov dword [rcx + 12], {hosts}\n" in texto
    assert "bsr eax, r9d" in texto
    assert "lea r10, [r8 + r9 - 1]" in texto
    assert "mov rax, 1\n" in texto
    assert "cmp rdx, 1\n" in texto
    assert "global tnf_calcular_vlsm" in texto


def prueba_varias_redes_y_orden():
    codigo = optimizar([BloqueRed("192.168.1.0", "/24", [10, 50, 30], None, 1),
                       BloqueRed("172.16.0.0", "/16", [1000, 1000], None, 2)])
    texto = GeneradorCodigoObjeto().generar(codigo)
    assert texto.count("mov r8d,") == 2
    assert texto.count("add rcx, 16") == 5
    assert texto.index("mov r9d, 64\n") < texto.index("mov r9d, 32\n") < texto.index("mov r9d, 16\n")
    assert "mov rax, 5\n" in texto
    assert all(f"Triplo {t.indice}: {t.operador}" in texto for t in codigo.triplos)


def prueba_vacio():
    texto = GeneradorCodigoObjeto().generar(ResultadoIntermedio())
    assert "mov rax, 0\n" in texto
    assert "test rcx, rcx" not in texto


def prueba_rechaza_original():
    codigo = GeneradorTriplos().generar([BloqueRed("192.168.1.0", "/24", [50], None, 1)])
    with pytest.raises(ValueError):
        GeneradorCodigoObjeto().generar(codigo)


@pytest.mark.parametrize("tamano", [32, 52, 128])
def prueba_rechaza_constante_incorrecta(tamano):
    codigo = ResultadoIntermedio()
    codigo.agregar("INICIAR_RED", "192.168.1.0", "/24")
    codigo.agregar("SOLICITUD", 50, tamano)
    codigo.agregar("ASIGNAR_VLSM", ReferenciaTriplo(0), ReferenciaTriplo(1))
    codigo.agregar("SIGUIENTE_CURSOR", ReferenciaTriplo(2))
    with pytest.raises(ValueError):
        GeneradorCodigoObjeto().generar(codigo)


def prueba_rechaza_referencia_incorrecta():
    codigo = ResultadoIntermedio()
    codigo.agregar("INICIAR_RED", "192.168.1.0", "/24")
    codigo.agregar("SOLICITUD", 50, 64)
    codigo.agregar("ASIGNAR_VLSM", ReferenciaTriplo(1), ReferenciaTriplo(1))
    codigo.agregar("SIGUIENTE_CURSOR", ReferenciaTriplo(2))
    with pytest.raises(ValueError):
        GeneradorCodigoObjeto().generar(codigo)


@pytest.mark.parametrize("red,mascara", [("10.0.0.0", "/7"), ("192.168.1.1", "/24"), ("192.168.1.0", "/31")])
def prueba_rechaza_red_invalida(red, mascara):
    codigo = ResultadoIntermedio()
    codigo.agregar("INICIAR_RED", red, mascara)
    with pytest.raises(ValueError):
        GeneradorCodigoObjeto().generar(codigo)
