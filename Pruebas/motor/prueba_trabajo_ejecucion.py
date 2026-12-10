"""Supervisión cancelable de procesos y entrega de resultados sin Qt."""
from threading import Event, Thread
from time import monotonic, sleep
from unittest.mock import Mock
import subprocess
import sys

import pytest
from Motor.compilacion import trabajo_ejecucion as modulo
from Motor.compilacion.trabajo_ejecucion import (
    EjecucionCancelada, TrabajoEjecucionNativa, ejecutar_proceso_cancelable,
)


def prueba_proceso_correcto():
    r = ejecutar_proceso_cancelable(Event(), [sys.executable, '-c', 'print(42)'],
                                     timeout=5, text=True)
    assert r.returncode == 0 and r.stdout.strip() == '42'


def prueba_cancelacion_previa(monkeypatch):
    evento = Event()
    evento.set()
    popen = Mock()
    monkeypatch.setattr(subprocess, 'Popen', popen)
    with pytest.raises(EjecucionCancelada):
        ejecutar_proceso_cancelable(evento, ['no iniciar'], timeout=1)
    popen.assert_not_called()


def prueba_cancelacion_proceso_activo(monkeypatch):
    evento = Event()
    real = subprocess.Popen
    procesos = []
    iniciado = Event()
    def iniciar(*args, **kwargs):
        p = real(*args, **kwargs)
        procesos.append(p)
        iniciado.set()
        return p
    monkeypatch.setattr(subprocess, 'Popen', iniciar)
    def cancelar():
        iniciado.wait(5)
        evento.set()
    hilo = Thread(target=cancelar)
    hilo.start()
    try:
        with pytest.raises(EjecucionCancelada):
            ejecutar_proceso_cancelable(evento, [sys.executable, '-c', 'import time; time.sleep(20)'], timeout=10)
    finally:
        hilo.join(5)
    assert procesos and procesos[0].poll() is not None


def prueba_timeout_recoge_proceso(monkeypatch):
    real = subprocess.Popen
    procesos = []
    def iniciar(*args, **kwargs):
        p = real(*args, **kwargs)
        procesos.append(p)
        return p
    monkeypatch.setattr(subprocess, 'Popen', iniciar)
    with pytest.raises(subprocess.TimeoutExpired):
        ejecutar_proceso_cancelable(Event(), [sys.executable, '-c', 'import time; time.sleep(20)'], timeout=0.2)
    assert procesos[0].poll() is not None


def esperar(trabajo):
    limite = monotonic() + 5
    while monotonic() < limite:
        r = trabajo.consultar()
        if r is not None:
            return r
        sleep(0.01)
    pytest.fail('El trabajo no entregó una respuesta.')


def prueba_trabajo_publica_salida(monkeypatch):
    salida = object()
    monkeypatch.setattr(modulo, 'ejecutar_compilacion', lambda c, s: salida)
    trabajo = TrabajoEjecucionNativa(object())
    assert esperar(trabajo).salida is salida
    assert trabajo.consultar() is None


def prueba_trabajo_publica_error(monkeypatch):
    monkeypatch.setattr(modulo, 'ejecutar_compilacion', Mock(side_effect=ValueError('detalle')))
    assert esperar(TrabajoEjecucionNativa(object())).error == 'detalle'


def prueba_trabajo_cancelado_no_publica_salida(monkeypatch):
    inicio, fin = Event(), Event()
    def ejecutar(*_):
        inicio.set()
        fin.wait(5)
        return object()
    monkeypatch.setattr(modulo, 'ejecutar_compilacion', ejecutar)
    trabajo = TrabajoEjecucionNativa(object())
    try:
        assert inicio.wait(5)
        trabajo.cancelar()
    finally:
        fin.set()
    r = esperar(trabajo)
    assert r.cancelado and r.salida is None


def prueba_trabajo_nativo_real():
    from Pruebas.motor.prueba_integracion_ejecucion_nativa import (
        FUENTE, exigir_herramientas, REGISTROS,
    )
    from Motor.compilacion.flujo_compilacion import FlujoCompilacion
    exigir_herramientas()
    c = FlujoCompilacion().analizar(FUENTE)
    respuesta = esperar(TrabajoEjecucionNativa(c))
    assert respuesta.error is None and not respuesta.cancelado
    assert respuesta.salida.resultado.registros == REGISTROS
