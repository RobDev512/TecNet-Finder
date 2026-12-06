"""Comprueba que NASM pueda diferirse sin modificar el flujo síncrono."""  # Describe el objetivo del módulo de pruebas.
from threading import Event  # Importa Event para sincronizar los hilos de prueba sin esperas arbitrarias desde threading.
from unittest.mock import Mock  # Importa Mock para sustituir dependencias externas por servicios controlados desde unittest.mock.

import pytest  # Importa pytest para definir pruebas, parametrizaciones y excepciones esperadas.

from Motor.compilacion.codigo_objeto import ResultadoCodigoObjeto  # Importa ResultadoCodigoObjeto para construir o comprobar una salida de ensamblado desde Motor.compilacion.codigo_objeto.
from Motor.compilacion.ensamblador_objeto import ErrorEnsamblado  # Importa ErrorEnsamblado para simular o comprobar fallos controlados de NASM desde Motor.compilacion.ensamblador_objeto.
from Motor.compilacion.flujo_compilacion import FlujoCompilacion  # Importa FlujoCompilacion para probar las etapas a partir del DSL desde Motor.compilacion.flujo_compilacion.
from Motor.compilacion.trabajo_ensamblado import TrabajoEnsamblado  # Importa TrabajoEnsamblado para comprobar la ejecución diferida de NASM desde Motor.compilacion.trabajo_ensamblado.

FUENTE = "IP 192.168.1.0 MASK /24 HOSTS 50,30,10"  # Establece FUENTE con 'IP 192.168.1.0 MASK /24 HOSTS 50,30,10' para preparar o registrar el estado de prueba.


def prueba_diferir_ensamblado_conserva_fases():  # Define el caso de prueba: diferir ensamblado conserva fases.
    servicio = Mock()  # Guarda en servicio el resultado de Mock().
    r = FlujoCompilacion(servicio).analizar(FUENTE, ensamblar=False)  # Guarda en r el resultado de FlujoCompilacion(servicio).analizar(FUENTE, ensamblar=False).
    servicio.ensamblar.assert_not_called()  # Comprueba que no se invocó servicio.ensamblar.
    assert r.ensamblado_pendiente and r.codigo_objeto is None  # Comprueba que indicador de ensamblado pendiente de r sea verdadero y que resultado del ensamblado de r sea exactamente None (ausente).
    assert r.fallo_etapa_posterior is None  # Comprueba que fallo técnico de una fase posterior de r sea exactamente None (ausente).
    assert r.ensamblador and len(r.subredes_vlsm) == 3  # Comprueba que texto ensamblador de r sea verdadero y que el número de elementos de subredes VLSM de r sea igual a 3.
    assert r.optimizacion.cantidad_optimizada == 10  # Comprueba que cantidad de triplos optimizados de resultado de optimización de r sea igual a 10.


def prueba_entrada_invalida_no_deja_ensamblado_pendiente():  # Define el caso de prueba: entrada invalida no deja ensamblado pendiente.
    servicio = Mock()  # Guarda en servicio el resultado de Mock().
    r = FlujoCompilacion(servicio).analizar("IP 192.168.1.0 MASK /31 HOSTS 1", ensamblar=False)  # Guarda en r el resultado de FlujoCompilacion(servicio).analizar('IP 192.168.1.0 MASK /31 HOSTS 1', ensamblar=False).
    assert not r.ensamblado_pendiente  # Comprueba que no se cumpla indicador de ensamblado pendiente de r.
    assert r.codigo_objeto is None  # Comprueba que resultado del ensamblado de r sea exactamente None (ausente).
    servicio.ensamblar.assert_not_called()  # Comprueba que no se invocó servicio.ensamblar.


@pytest.mark.parametrize("fallo", [False, True])  # Parametriza la prueba para ejecutar cada caso de 'fallo' con los valores declarados.
def prueba_trabajo_no_bloquea_y_entrega_salida(fallo):  # Define el caso de prueba: trabajo no bloquea y entrega salida.
    iniciado, liberar = Event(), Event()  # Establece (iniciado, liberar) con (Event(), Event()) para preparar o registrar el estado de prueba.
    servicio = Mock()  # Guarda en servicio el resultado de Mock().
    objeto = ResultadoCodigoObjeto("asm", b"obj", "lst", b"\xc3")  # Guarda en objeto el resultado de ResultadoCodigoObjeto('asm', b'obj', 'lst', b'\xc3').

    def ensamblar(texto):  # Define la función auxiliar ensamblar para preparar o comprobar el caso de prueba.
        iniciado.set()  # Activa el evento iniciado para comunicar la señal de sincronización.
        assert liberar.wait(5)  # Comprueba que liberar.wait(5) sea verdadero.
        if fallo:  # Selecciona este caso cuando fallo sea verdadero.
            raise ErrorEnsamblado("NASM simulado")  # Provoca el error ErrorEnsamblado('NASM simulado') para comprobar su tratamiento.
        return objeto  # Devuelve objeto al llamador de la prueba.

    servicio.ensamblar.side_effect = ensamblar  # Establece servicio.ensamblar.side_effect con ensamblar para preparar o registrar el estado de prueba.
    trabajo = TrabajoEnsamblado(servicio, "asm")  # Guarda en trabajo el resultado de TrabajoEnsamblado(servicio, 'asm').
    try:  # Protege las operaciones de prueba para ejecutar también su manejo de excepciones o limpieza.
        assert iniciado.wait(2)  # Comprueba que iniciado.wait(2) sea verdadero.
        assert trabajo.consultar() is None  # Comprueba que trabajo.consultar() sea exactamente None (ausente).
    finally:  # Garantiza la limpieza o liberación de recursos aunque falle la comprobación.
        liberar.set()  # Activa el evento liberar para comunicar la señal de sincronización.
        trabajo._hilo.join(5)  # Espera hasta 5 a que el hilo trabajo._hilo finalice.
    salida = trabajo.consultar()  # Guarda en salida el resultado de trabajo.consultar().
    assert salida is not None  # Comprueba que salida no sea None (ausente).
    if fallo:  # Selecciona este caso cuando fallo sea verdadero.
        assert salida.objeto is None and salida.fallo.etapa == "ensamblado"  # Comprueba que archivo COFF completo de salida sea exactamente None (ausente) y que etapa de salida.fallo sea igual a 'ensamblado'.
        assert salida.fallo.detalle == "NASM simulado"  # Comprueba que detalle del error de salida.fallo sea igual a 'NASM simulado'.
    else:  # Selecciona el caso alternativo a la condición anterior.
        assert salida.objeto is objeto and salida.fallo is None  # Comprueba que archivo COFF completo de salida sea exactamente objeto y que salida.fallo sea exactamente None (ausente).
    assert trabajo.consultar() is None  # Comprueba que trabajo.consultar() sea exactamente None (ausente).
