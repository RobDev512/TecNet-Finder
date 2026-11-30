# ============================================================
# Pruebas del controlador Qt con trabajadores y red simulada.
# No abre ventanas, no ejecuta instaladores y aísla preferencias.
# ============================================================
from dataclasses import replace
from pathlib import Path
from threading import Event, get_ident
from time import monotonic, sleep
from types import SimpleNamespace

import pytest
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QCoreApplication, QEvent

from Interfaz.actualizaciones.control_actualizaciones import ControlActualizaciones, EstadoActualizaciones as Estado
from Interfaz.actualizaciones.trabajadores_actualizaciones import ErrorOperacion
from Motor.actualizaciones.descargador_instalador import ErrorDescarga, EstadoDescarga
from Motor.actualizaciones.modelos import EstadoBusqueda
from Motor.actualizaciones.preferencias_actualizaciones import PreferenciasActualizaciones
from Pruebas.actualizaciones.prueba_descargador_instalador import _resultado, _descargador, DATOS


def _esperar(condicion, segundos=5):
    limite = monotonic() + segundos
    while not condicion() and monotonic() < limite:
        QApplication.processEvents()
        sleep(0.005)
    assert condicion(), "La operacion no termino dentro del plazo de prueba."


@pytest.fixture
def crear_control(tmp_path, aplicacion_qt_compartida):
    controles = []
    def crear(**opciones):
        opciones.setdefault("detector", SimpleNamespace(buscar=_resultado))
        opciones.setdefault("preferencias", PreferenciasActualizaciones(tmp_path))
        opciones.setdefault("descargador", _descargador(tmp_path / "descargas"))
        control = ControlActualizaciones(intervalo_ms=5, **opciones)
        controles.append(control)
        return control
    yield crear
    for control in controles:
        assert control.finalizar(6000)
        control.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def _disponible(control):
    assert control.buscar(manual=True)
    _esperar(lambda: control.estado is Estado.DISPONIBLE)


def prueba_control_busca_sin_bloquear_y_emite_en_hilo_grafico(crear_control):
    entrada, salida = Event(), Event()
    hilos = []
    def consultar():
        hilos.append(get_ident())
        entrada.set()
        assert salida.wait(5)
        return _resultado()
    control = crear_control(detector=SimpleNamespace(buscar=consultar))
    avisos = []
    control.actualizacion_disponible.connect(lambda r: avisos.append((r, get_ident())))
    try:
        assert control.buscar()
        assert entrada.wait(2)
        assert control.estado is Estado.BUSCANDO
        assert not control.buscar(manual=True)
        assert not control.descargar()
        assert not control.omitir_version()
    finally:
        salida.set()
    _esperar(lambda: control.estado is Estado.DISPONIBLE)
    assert avisos == [(_resultado(), get_ident())]
    assert hilos[0] != get_ident()
    assert control.preferencias.leer().ultima_busqueda is not None


def prueba_control_respeta_inicio_desactivado_y_manual(crear_control):
    llamadas = []
    def consultar():
        llamadas.append(True)
        return _resultado()
    control = crear_control(detector=SimpleNamespace(buscar=consultar))
    control.preferencias.establecer_busqueda_automatica(False)
    omitidas = []
    control.busqueda_omitida.connect(lambda: omitidas.append(True))
    assert control.buscar()
    _esperar(lambda: control.estado is Estado.REPOSO)
    assert omitidas == [True] and not llamadas
    _disponible(control)
    assert llamadas == [True]


def prueba_control_omite_version_y_manual_permite_recuperarla(crear_control):
    control = crear_control()
    _disponible(control)
    assert control.omitir_version()
    assert control.estado is Estado.REPOSO
    assert control.resultado_disponible is None
    assert control.buscar()
    _esperar(lambda: control.estado is Estado.REPOSO)
    assert control.resultado_disponible is None
    _disponible(control)


@pytest.mark.parametrize("estado", [EstadoBusqueda.SIN_ACTUALIZACION, EstadoBusqueda.ERROR_CONEXION])
def prueba_control_comunica_resultado_sin_novedades(crear_control, estado):
    resultado = replace(_resultado(), estado=estado, release=None)
    control = crear_control(detector=SimpleNamespace(buscar=lambda: resultado))
    resultados = []
    control.busqueda_finalizada.connect(resultados.append)
    assert control.buscar(manual=True)
    _esperar(lambda: control.estado is Estado.REPOSO)
    assert resultados == [resultado]
    assert not control.descargar()


def prueba_control_no_descarga_sin_hash(crear_control):
    resultado = _resultado()
    release = replace(resultado.release, instalador=replace(resultado.release.instalador, sha256=None))
    control = crear_control(detector=SimpleNamespace(buscar=lambda: replace(resultado, release=release)))
    errores = []
    control.error.connect(errores.append)
    _disponible(control)
    assert not control.descargar()
    assert errores == [ErrorOperacion("descarga", "metadatos_invalidos")]
    assert control.estado is Estado.DISPONIBLE


def prueba_control_descarga_solo_tras_autorizacion(crear_control):
    control = crear_control()
    progreso, rutas = [], []
    control.progreso_descarga.connect(lambda a, b: progreso.append((a, b, get_ident())))
    control.descarga_verificada.connect(rutas.append)
    assert not control.descargar()
    _disponible(control)
    assert control.ruta_verificada is None and not progreso and not rutas
    assert control.descargar()
    assert not control.descargar()
    assert not control.buscar()
    _esperar(lambda: control.estado is Estado.VERIFICADO)
    assert rutas == [control.ruta_verificada]
    assert rutas[0].read_bytes() == DATOS
    assert progreso[-1] == (len(DATOS), len(DATOS), get_ident())
    assert not control.descargar()


@pytest.mark.parametrize("error", [EstadoDescarga.CANCELADA, EstadoDescarga.ERROR_ARCHIVO])
def prueba_control_cancelacion_no_oculta_error_de_limpieza(crear_control, error):
    entrada, salida = Event(), Event()
    def descargar(_resultado, *, progreso, cancelar):
        entrada.set()
        progreso(1, 5)
        assert salida.wait(5)
        assert cancelar()
        raise ErrorDescarga(error)
    control = crear_control(descargador=SimpleNamespace(descargar=descargar))
    canceladas, errores, rutas = [], [], []
    control.descarga_cancelada.connect(lambda: canceladas.append(True))
    control.error.connect(errores.append)
    control.descarga_verificada.connect(rutas.append)
    _disponible(control)
    try:
        assert control.descargar()
        assert entrada.wait(2)
        assert control.cancelar_descarga()
        assert control.estado is Estado.CANCELANDO
        assert not control.cancelar_descarga()
        assert not control.buscar()
    finally:
        salida.set()
    _esperar(lambda: control.estado is Estado.DISPONIBLE)
    assert not rutas and control.ruta_verificada is None
    if error is EstadoDescarga.CANCELADA:
        assert canceladas == [True] and not errores
    else:
        assert not canceladas and errores == [ErrorOperacion("descarga", error.value)]


def prueba_control_cancelacion_tardia_no_publica_ruta(crear_control, tmp_path):
    entrada, salida = Event(), Event()
    def descargar(_resultado, *, progreso, cancelar):
        entrada.set()
        assert salida.wait(5)
        return tmp_path / "ya-verificado.exe"
    control = crear_control(descargador=SimpleNamespace(descargar=descargar))
    rutas, canceladas = [], []
    control.descarga_verificada.connect(rutas.append)
    control.descarga_cancelada.connect(lambda: canceladas.append(True))
    _disponible(control)
    try:
        assert control.descargar()
        assert entrada.wait(2)
        assert control.cancelar_descarga()
    finally:
        salida.set()
    _esperar(lambda: control.estado is Estado.DISPONIBLE)
    assert not rutas and canceladas == [True]
    assert control.ruta_verificada is None


def prueba_control_error_permite_reintentar(crear_control):
    def fallar(*_args, **_kwargs):
        raise ErrorDescarga(EstadoDescarga.HASH_INCORRECTO)
    control = crear_control(descargador=SimpleNamespace(descargar=fallar))
    errores = []
    control.error.connect(errores.append)
    _disponible(control)
    for _ in range(2):
        assert control.descargar()
        _esperar(lambda: control.estado is Estado.DISPONIBLE)
    assert errores == [ErrorOperacion("descarga", "hash_incorrecto")] * 2


def prueba_control_cierre_con_busqueda_pendiente(crear_control):
    entrada, salida = Event(), Event()
    def consultar():
        entrada.set()
        assert salida.wait(5)
        return _resultado()
    control = crear_control(detector=SimpleNamespace(buscar=consultar))
    avisos = []
    control.actualizacion_disponible.connect(avisos.append)
    control.busqueda_finalizada.connect(avisos.append)
    try:
        assert control.buscar()
        assert entrada.wait(2)
        assert not control.finalizar(0)
        assert control.estado is Estado.CERRANDO
        assert not control.buscar()
        assert not control.descargar()
    finally:
        salida.set()
    _esperar(lambda: control.estado is Estado.CERRADO)
    assert control.finalizar(0)
    assert not avisos
    assert control.preferencias.leer().ultima_busqueda is None


def prueba_control_cierre_cancela_descarga_y_espera(crear_control):
    entrada, salida = Event(), Event()
    def descargar(_resultado, *, progreso, cancelar):
        entrada.set()
        assert salida.wait(5)
        assert cancelar()
        raise ErrorDescarga(EstadoDescarga.CANCELADA)
    control = crear_control(descargador=SimpleNamespace(descargar=descargar))
    avisos = []
    control.descarga_verificada.connect(avisos.append)
    control.descarga_cancelada.connect(lambda: avisos.append(True))
    _disponible(control)
    try:
        assert control.descargar()
        assert entrada.wait(2)
        assert not control.finalizar(0)
    finally:
        salida.set()
    assert control.finalizar(5000)
    QApplication.processEvents()
    assert control.estado is Estado.CERRADO
    assert not avisos
    assert control.ruta_verificada is None


def prueba_control_cierre_en_reposo_es_idempotente(crear_control):
    control = crear_control()
    assert control.finalizar()
    assert control.finalizar()
    assert control.estado is Estado.CERRADO
    assert not control.buscar()
    assert not control.descargar()
    assert not control.omitir_version()
    assert not control.cancelar_descarga()


def prueba_control_cierre_desde_senal_no_emite_avisos_posteriores(crear_control):
    control = crear_control()
    avisos = []
    def cerrar(estado):
        if estado is Estado.DISPONIBLE:
            control.finalizar(0)
    control.estado_cambiado.connect(cerrar)
    control.busqueda_finalizada.connect(avisos.append)
    control.actualizacion_disponible.connect(avisos.append)
    assert control.buscar()
    _esperar(lambda: control.estado is Estado.CERRADO)
    assert not avisos


def prueba_control_cierre_en_subproceso(tmp_path):
    # Comprueba el codigo de salida real, incluyendo la destruccion de Qt.
    import os
    import subprocess
    import sys
    codigo = '''
import sys
from pathlib import Path
from types import SimpleNamespace
from time import monotonic, sleep
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QCoreApplication, QEvent
from Interfaz.actualizaciones.control_actualizaciones import ControlActualizaciones, EstadoActualizaciones
from Motor.actualizaciones.preferencias_actualizaciones import PreferenciasActualizaciones
from Pruebas.actualizaciones.prueba_descargador_instalador import _resultado, _descargador
app = QApplication([])
base = Path(sys.argv[1])
control = ControlActualizaciones(detector=SimpleNamespace(buscar=_resultado),
    preferencias=PreferenciasActualizaciones(base), descargador=_descargador(base / 'descargas'), intervalo_ms=5)
def esperar(estado):
    limite = monotonic() + 5
    while control.estado is not estado and monotonic() < limite:
        app.processEvents()
        sleep(0.005)
    assert control.estado is estado
try:
    assert control.buscar(manual=True)
    esperar(EstadoActualizaciones.DISPONIBLE)
    assert control.descargar()
    esperar(EstadoActualizaciones.VERIFICADO)
finally:
    assert control.finalizar(5000)
    control.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
print('CIERRE_OK', flush=True)
'''
    entorno = os.environ.copy()
    entorno["QT_QPA_PLATFORM"] = "offscreen"
    proceso = subprocess.run([sys.executable, "-X", "faulthandler", "-c", codigo, str(tmp_path)],
        cwd=Path(__file__).resolve().parents[2], env=entorno, capture_output=True, text=True, timeout=25)
    assert proceso.returncode == 0, proceso.stdout + proceso.stderr
    assert "CIERRE_OK" in proceso.stdout
