"""Comprueba que NASM pueda diferirse sin modificar el flujo síncrono."""
from threading import Event
from unittest.mock import Mock

import pytest

from Motor.compilacion.codigo_objeto import ResultadoCodigoObjeto
from Motor.compilacion.ensamblador_objeto import ErrorEnsamblado
from Motor.compilacion.flujo_compilacion import FlujoCompilacion
from Motor.compilacion.trabajo_ensamblado import TrabajoEnsamblado

FUENTE = "IP 192.168.1.0 MASK /24 HOSTS 50,30,10"


def prueba_diferir_ensamblado_conserva_fases():
    servicio = Mock()
    r = FlujoCompilacion(servicio).analizar(FUENTE, ensamblar=False)
    servicio.ensamblar.assert_not_called()
    assert r.ensamblado_pendiente and r.codigo_objeto is None
    assert r.fallo_etapa_posterior is None
    assert r.ensamblador and len(r.subredes_vlsm) == 3
    assert r.optimizacion.cantidad_optimizada == 10


def prueba_entrada_invalida_no_deja_ensamblado_pendiente():
    servicio = Mock()
    r = FlujoCompilacion(servicio).analizar("IP 192.168.1.0 MASK /31 HOSTS 1", ensamblar=False)
    assert not r.ensamblado_pendiente
    assert r.codigo_objeto is None
    servicio.ensamblar.assert_not_called()


@pytest.mark.parametrize("fallo", [False, True])
def prueba_trabajo_no_bloquea_y_entrega_salida(fallo):
    iniciado, liberar = Event(), Event()
    servicio = Mock()
    objeto = ResultadoCodigoObjeto("asm", b"obj", "lst", b"\xc3")

    def ensamblar(texto):
        iniciado.set()
        assert liberar.wait(5)
        if fallo:
            raise ErrorEnsamblado("NASM simulado")
        return objeto

    servicio.ensamblar.side_effect = ensamblar
    trabajo = TrabajoEnsamblado(servicio, "asm")
    try:
        assert iniciado.wait(2)
        assert trabajo.consultar() is None
    finally:
        liberar.set()
        trabajo._hilo.join(5)
    salida = trabajo.consultar()
    assert salida is not None
    if fallo:
        assert salida.objeto is None and salida.fallo.etapa == "ensamblado"
        assert salida.fallo.detalle == "NASM simulado"
    else:
        assert salida.objeto is objeto and salida.fallo is None
    assert trabajo.consultar() is None
