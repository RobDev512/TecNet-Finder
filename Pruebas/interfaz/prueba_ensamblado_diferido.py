"""Regresiones de la ventana: NASM lento, resultados vigentes y cierre."""
from threading import Event
from time import monotonic
from unittest.mock import Mock

import pytest
from PySide6.QtGui import QCloseEvent
from PySide6.QtTest import QTest

from Interfaz.internacionalizacion.control_cierre_interfaz import ControlCierreInterfaz
from Motor.compilacion.codigo_objeto import ResultadoCodigoObjeto
from Motor.compilacion.ensamblador_objeto import ErrorEnsamblado
from Motor.compilacion.flujo_compilacion import FlujoCompilacion
from Pruebas.motor.prueba_ensamblador_objeto import objeto_ejemplo, MAQUINA

FUENTE = "IP 192.168.1.0 MASK /24 HOSTS 50,30,10 NAME Oficina"


@pytest.fixture
def ensamblado_lento(ventana_prueba):
    ventana = ventana_prueba
    iniciado, liberar = Event(), Event()
    servicio = Mock()
    fallo = []

    def ensamblar(asm):
        iniciado.set()
        if not liberar.wait(5):
            raise ErrorEnsamblado("Tiempo agotado de prueba")
        if fallo:
            raise ErrorEnsamblado("Fallo NASM simulado")
        return ResultadoCodigoObjeto(asm, objeto_ejemplo(), "listado de prueba", MAQUINA)

    servicio.ensamblar.side_effect = ensamblar
    ventana.flujo = FlujoCompilacion(servicio)
    ventana.editor_codigo.setPlainText(FUENTE)
    try:
        yield ventana, iniciado, liberar, fallo, servicio
    finally:
        liberar.set()
        if ventana._trabajo_ensamblado is not None:
            _, trabajo = ventana._trabajo_ensamblado
            trabajo._hilo.join(5)
            ventana._recoger_ensamblado()


def _terminar(ventana, liberar):
    _, trabajo = ventana._trabajo_ensamblado
    liberar.set()
    trabajo._hilo.join(5)
    assert not trabajo._hilo.is_alive()
    limite = monotonic() + 2
    while ventana._trabajo_ensamblado is not None and monotonic() < limite:
        QTest.qWait(20)  # Deja que el temporizador real entregue la salida.
    assert ventana._trabajo_ensamblado is None


@pytest.mark.parametrize("localizado", [False, True])
def prueba_ensamblado_no_bloquea_ventana(ensamblado_lento, localizado, tmp_path):
    v, iniciado, liberar, _, servicio = ensamblado_lento
    if localizado:
        control = ControlCierreInterfaz(v)
        control._analizar_codigo()
    else:
        v._analizar_codigo()
    assert iniciado.wait(2)
    panel = v.panel_resultados
    visor = panel.visor_codigo_objeto
    r = panel.resultado_actual
    assert r.ensamblado_pendiente and not visor.boton_guardar.isEnabled()
    assert "NASM" in visor.etiqueta_estado.text()
    assert len(r.subredes_vlsm) == 3 and panel.visor_optimizacion.boton_copiar.isEnabled()
    assert not panel.boton_analizar.isEnabled()
    visor.selector_instruccion.setCurrentIndex(1)
    clave = visor.selector_instruccion.currentData()
    v._analizar_codigo()  # No permite otra compilación mientras NASM trabaja.
    assert servicio.ensamblar.call_count == 1
    _terminar(v, liberar)
    assert not r.ensamblado_pendiente and r.codigo_objeto is not None
    assert visor.boton_guardar.isEnabled() and panel.boton_analizar.isEnabled()
    assert visor.selector_instruccion.currentData() == clave
    ruta = tmp_path / "salida.obj"
    visor.guardar_objeto(ruta)
    assert ruta.read_bytes() == r.codigo_objeto.objeto


def prueba_edicion_descarta_objeto_tardio(ensamblado_lento):
    v, iniciado, liberar, _, _ = ensamblado_lento
    v._analizar_codigo()
    assert iniciado.wait(2)
    anterior = v.panel_resultados.resultado_actual
    # Incluso si el usuario restaura el mismo texto, el resultado fue invalidado.
    v.editor_codigo.setPlainText(FUENTE + "\n")
    v.editor_codigo.setPlainText(FUENTE)
    _terminar(v, liberar)
    assert v.panel_resultados.resultado_actual is None
    assert anterior.codigo_objeto is None
    assert not v.panel_resultados.visor_codigo_objeto.boton_guardar.isEnabled()
    assert v.panel_resultados.boton_analizar.isEnabled()


def prueba_fallo_diferido_conserva_ensamblador(ensamblado_lento):
    v, iniciado, liberar, fallo, _ = ensamblado_lento
    fallo.append(True)
    v._analizar_codigo()
    assert iniciado.wait(2)
    _terminar(v, liberar)
    r = v.panel_resultados.resultado_actual
    visor = v.panel_resultados.visor_codigo_objeto
    assert r.codigo_objeto is None and not r.ensamblado_pendiente
    assert r.fallo_etapa_posterior.etapa == "ensamblado"
    assert visor.boton_copiar.isEnabled() and not visor.boton_guardar.isEnabled()
    assert "Fallo NASM simulado" in visor.etiqueta_estado.text()


def prueba_cierre_detiene_consulta_sin_tocar_trabajador(ensamblado_lento):
    v, iniciado, liberar, _, _ = ensamblado_lento
    v._analizar_codigo()
    assert iniciado.wait(2)
    r, trabajo = v._trabajo_ensamblado
    try:
        v.cierre_autorizado = True
        evento = QCloseEvent()
        v.closeEvent(evento)
        assert evento.isAccepted() and not v._consulta_ensamblado.isActive()
        assert v._trabajo_ensamblado is None
    finally:
        liberar.set()
        trabajo._hilo.join(5)
    assert r.codigo_objeto is None
