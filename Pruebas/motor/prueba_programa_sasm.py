"""Programa completo para SASM y compatibilidad con el objeto nativo."""
import pytest

from Motor.compilacion.flujo_compilacion import FlujoCompilacion
from Pruebas.motor.prueba_integracion_codigo_objeto import servicio_simulado


@pytest.mark.parametrize("fuente,cantidad", [
    ("IP 192.168.1.0 MASK /24 HOSTS 50,30,10", 3),
    ("IP 10.0.0.0 MASK /8 HOSTS 1", 1),
    ("IP 192.168.1.0 MASK /24 HOSTS 50,30,10\n"
     "IP 200.150.1.0 MASK /24 HOSTS 25,20,15,10,5", 8),
    ("IP 255.255.255.252 MASK /30 HOSTS 2", 1),
])
def prueba_programa_completo_y_contrato_nativo(fuente, cantidad):
    servicio = servicio_simulado()
    r = FlujoCompilacion(servicio).analizar(fuente)
    asm = r.ensamblador_sasm
    assert asm
    assert asm.count('%include "io64.inc"') == 1
    assert asm.count("main:") == 1
    assert asm.count("tnf_calcular_vlsm:") == 1
    assert f"%define TNF_CAPACIDAD {cantidad}\n" in asm
    assert "tnf_buffer resb TNF_CAPACIDAD * 16" in asm
    assert "call tnf_calcular_vlsm" in asm
    assert "mov eax, [r10 + 12]" in asm
    assert asm.endswith(r.ensamblador)
    assert f"mov rax, {cantidad}\n" in r.ensamblador
    assert "main:" not in r.ensamblador
    assert r.codigo_objeto.ensamblador == r.ensamblador
    servicio.ensamblar.assert_called_once_with(r.ensamblador)


def prueba_sasm_disponible_sin_ensamblado():
    servicio = servicio_simulado()
    r = FlujoCompilacion(servicio).analizar(
        "IP 10.0.0.0 MASK /24 HOSTS 10", ensamblar=False)
    assert r.ensamblador_sasm and r.ensamblado_pendiente
    assert r.codigo_objeto is None
    servicio.ensamblar.assert_not_called()


def prueba_sasm_no_emite_programa_sin_triplos():
    servicio = servicio_simulado()
    r = FlujoCompilacion(servicio).analizar("IP 10.0.0.0 MASK /31 HOSTS 1")
    assert r.ensamblador_sasm is None
    assert r.ensamblador is None
    servicio.ensamblar.assert_not_called()


def prueba_sasm_no_reutiliza_el_ejemplo_fijo():
    flujo = FlujoCompilacion(servicio_simulado())
    a = flujo.analizar("IP 192.168.1.0 MASK /24 HOSTS 50")
    b = flujo.analizar("IP 10.0.0.0 MASK /24 HOSTS 2,1")
    assert "0xC0A80100" in a.ensamblador_sasm
    assert "0xC0A80100" not in b.ensamblador_sasm
    assert "0x0A000000" in b.ensamblador_sasm
    assert "%define TNF_CAPACIDAD 2" in b.ensamblador_sasm
