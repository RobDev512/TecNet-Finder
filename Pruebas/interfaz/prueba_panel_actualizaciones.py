# Pruebas con el coordinador real y operaciones externas simuladas.
from dataclasses import replace
import pytest
from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtWidgets import QTabWidget
from shiboken6 import isValid
from Interfaz.ventanas.ventana_mantenimiento import VentanaMantenimiento
from Interfaz.actualizaciones.ventana_actualizacion import VentanaActualizacion
from Interfaz.actualizaciones.ventana_instalacion import VentanaInstalacion
from Motor.actualizaciones.modelos import EstadoBusqueda
from Motor.actualizaciones.registro_instalador import RegistroInstalador
from Pruebas.actualizaciones.prueba_descargador_instalador import _resultado, _descargador
from Pruebas.interfaz.prueba_control_actualizaciones import _esperar
from Pruebas.interfaz.prueba_coordinador_actualizaciones import crear


@pytest.fixture
def abrir(crear, aplicacion_qt_compartida):
    dialogos = []
    def construir(**opciones):
        ventana, c, llamadas = crear(**opciones)
        ventana.coordinador_actualizaciones = c
        dialogo = VentanaMantenimiento(ventana)
        dialogos.append(dialogo)
        pestanas = dialogo.findChild(QTabWidget, 'MantenimientoPestanas')
        pestanas.setCurrentWidget(dialogo.panel_actualizaciones)
        dialogo.open()
        return dialogo, c, llamadas, dialogo.panel_actualizaciones
    yield construir
    for dialogo in dialogos:
        if isValid(dialogo):
            dialogo.hide()
    # Procesar los eventos mientras los objetos siguen vivos, como en el fixture general.
    aplicacion_qt_compartida.processEvents()
    for dialogo in dialogos:
        if isValid(dialogo):
            dialogo.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    assert all(not isValid(dialogo) for dialogo in dialogos)
    aplicacion_qt_compartida.processEvents()


def prueba_pestanas_y_preferencias(abrir):
    dialogo, c, _, panel = abrir()
    assert dialogo.findChild(QTabWidget, 'MantenimientoPestanas').count() == 3
    assert panel.opcion_inicio.isChecked()
    assert panel.opcion_inicio.text() == '✓'
    assert panel.opcion_inicio.objectName() == 'BotonPrincipal'
    panel.opcion_inicio.click()
    assert not c.control.preferencias.leer().buscar_al_iniciar
    assert panel.opcion_inicio.text() == ''
    assert panel.opcion_inicio.objectName() == 'CasillaIA'
    # Refrescar con señales bloqueadas también debe actualizar la apariencia.
    c.control.preferencias.establecer_busqueda_automatica(True)
    panel.refrescar()
    assert panel.opcion_inicio.isChecked()
    assert panel.opcion_inicio.text() == '✓'
    assert panel.opcion_inicio.objectName() == 'BotonPrincipal'
    c.control.preferencias.omitir_version('1.3.1')
    panel.refrescar()
    assert panel.boton_omision.isEnabled()
    panel.boton_omision.click()
    assert c.control.preferencias.leer().version_omitida is None


def prueba_busqueda_manual_sin_novedades(abrir):
    resultado = replace(_resultado(), estado=EstadoBusqueda.SIN_ACTUALIZACION)
    dialogo, c, llamadas, panel = abrir(resultado=resultado)
    c.control.preferencias.establecer_busqueda_automatica(False)
    panel.refrescar()
    panel.boton_buscar.click()
    assert not panel.boton_buscar.isEnabled()
    _esperar(lambda: panel.boton_buscar.isEnabled())
    assert llamadas.busquedas == [True]
    assert dialogo.isVisible() and c._dialogo is None
    assert panel._t('mant_resultado_sin_actualizacion') in panel.estado.text()


def prueba_busqueda_manual_abre_aviso(abrir):
    dialogo, c, llamadas, panel = abrir()
    panel.boton_buscar.click()
    _esperar(lambda: isinstance(c._dialogo, VentanaActualizacion))
    assert not dialogo.isVisible() and not llamadas.descargas
    c._dialogo.boton_despues.click()


def prueba_recuperacion_desde_pestana(abrir, tmp_path):
    dialogo, c, llamadas, panel = abrir()
    registro = RegistroInstalador(tmp_path / 'descargas')
    registro.guardar(_resultado(), _descargador(registro.directorio).descargar(_resultado()))
    c.control.registro = registro
    panel.refrescar()
    panel.boton_recuperar.click()
    _esperar(lambda: isinstance(c._dialogo, VentanaInstalacion))
    assert not dialogo.isVisible() and not llamadas.descargas and not llamadas.instalaciones
    c._dialogo.boton_despues.click()
    assert registro.leer() is not None


def prueba_olvidar_no_borra_archivo(abrir, tmp_path):
    _, c, _, panel = abrir()
    registro = RegistroInstalador(tmp_path / 'descargas')
    ruta = _descargador(registro.directorio).descargar(_resultado())
    registro.guardar(_resultado(), ruta)
    c.control.registro = registro
    panel.refrescar()
    panel.boton_olvidar.click()
    assert registro.leer() is None and ruta.exists()
    assert not panel.boton_recuperar.isEnabled()


def prueba_busqueda_manual_error_conexion(abrir):
    resultado = replace(_resultado(), estado=EstadoBusqueda.ERROR_CONEXION, release=None)
    dialogo, c, _, panel = abrir(resultado=resultado)
    panel.boton_buscar.click()
    _esperar(lambda: panel.boton_buscar.isEnabled())
    assert dialogo.isVisible() and c._dialogo is None
    assert panel._t('mant_resultado_error_conexion') in panel.estado.text()


def prueba_recuperacion_fallida_permanece_en_mantenimiento(abrir, tmp_path):
    resultado = replace(_resultado(), estado=EstadoBusqueda.ERROR_CONEXION, release=None)
    dialogo, c, llamadas, panel = abrir(resultado=resultado)
    registro = RegistroInstalador(tmp_path / 'descargas')
    registro.guardar(_resultado(), _descargador(registro.directorio).descargar(_resultado()))
    c.control.registro = registro
    panel.refrescar()
    panel.boton_recuperar.click()
    _esperar(lambda: panel.boton_recuperar.isEnabled())
    assert dialogo.isVisible() and c._dialogo is None
    assert not llamadas.instalaciones and not llamadas.descargas
    assert panel.mensaje.text() == panel._t('mant_recuperacion_error_conexion')


def prueba_destruccion_con_refresco_y_apertura_pendientes(abrir, aplicacion_qt_compartida):
    dialogo, c, _, panel = abrir()
    ajuste = dialogo._ajuste_mantenimiento
    panel._programar()
    # Simular explícitamente un ajuste pendiente, sin depender del tiempo de apertura.
    ajuste._temporizador_apertura.start(0)
    assert panel._temporizador_refresco.isActive()
    assert ajuste._temporizador_apertura.isActive()
    dialogo.hide()
    dialogo.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    assert not isValid(dialogo) and not isValid(panel) and not isValid(ajuste)
    # El siguiente ciclo no debe ejecutar métodos de widgets ya destruidos.
    aplicacion_qt_compartida.processEvents()
    assert c.puede_operar_mantenimiento()
