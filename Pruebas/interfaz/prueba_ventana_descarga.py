# Pruebas de la presentación y del ciclo de vida, sin descargas reales.
from dataclasses import replace
import os
import subprocess
import sys

import pytest
from PySide6.QtCore import QCoreApplication, QEvent
from shiboken6 import isValid

from Interfaz.actualizaciones.ventana_descarga import EstadoVentanaDescarga as Estado, VentanaDescarga
from Interfaz.actualizaciones.trabajadores_actualizaciones import ErrorOperacion
from Motor.configuracion.preferencias_aplicacion import PreferenciasAplicacion
from Motor.configuracion.preferencias_tema import PreferenciasTema
from Pruebas.actualizaciones.prueba_descargador_instalador import _resultado


@pytest.fixture
def crear_ventana(tmp_path, monkeypatch, aplicacion_qt_compartida):
    monkeypatch.setenv('LOCALAPPDATA', str(tmp_path))
    ventanas = []
    def crear(resultado=None, idioma='es', tema='oscuro_tecnet'):
        PreferenciasAplicacion().establecer_idioma_interfaz(idioma)
        PreferenciasTema().establecer_tema(tema)
        ventana = VentanaDescarga(resultado if resultado is not None else _resultado())
        ventanas.append(ventana)
        return ventana
    yield crear
    for ventana in ventanas:
        if isValid(ventana):
            ventana.marcar_cancelada()
            ventana.close()
            ventana.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def prueba_estado_inicial(crear_ventana):
    v = crear_ventana()
    assert v.estado is Estado.PREPARANDO
    assert v.barra_progreso.value() == 0
    assert v.boton_continuar.isHidden()
    assert v.boton_reintentar.isHidden()
    assert v.boton_cancelar.isEnabled()


def prueba_progreso_y_verificacion_separados(crear_ventana):
    v = crear_ventana()
    v.actualizar_progreso(v.total // 2, v.total)
    assert v.estado is Estado.DESCARGANDO
    assert v.barra_progreso.value() == (v.total // 2) * 100 // v.total
    v.actualizar_progreso(v.total, v.total)
    assert v.estado is Estado.VERIFICANDO
    assert v.barra_progreso.value() == 100
    assert not v.boton_continuar.isEnabled()
    v.accept()
    assert v.result() == 0
    v.marcar_verificada('ruta simulada')
    assert v.estado is Estado.VERIFICADA
    assert v.boton_continuar.isEnabled()
    v.boton_continuar.click()
    assert v.result() == 1


def prueba_exito_sin_muestra_final(crear_ventana):
    v = crear_ventana()
    v.marcar_verificada('ruta simulada')
    assert v.barra_progreso.value() == 100
    assert v.estado is Estado.VERIFICADA


@pytest.mark.parametrize('recibidos,total', [(-1, 0), (1, 0), (True, 0), ('12', 0)])
def prueba_ignora_muestras_invalidas(crear_ventana, recibidos, total):
    v = crear_ventana()
    v.actualizar_progreso(recibidos, total)
    assert v.estado is Estado.PREPARANDO
    assert v.recibidos == 0


def prueba_ignora_retroceso_y_exceso(crear_ventana):
    v = crear_ventana()
    v.actualizar_progreso(5, v.total)
    v.actualizar_progreso(4, v.total)
    v.actualizar_progreso(v.total + 1, v.total)
    assert v.recibidos == 5


@pytest.mark.parametrize('accion', ['reject', 'close', 'boton_cancelar', 'barra_titulo'])
def prueba_cancelacion_no_cierra_hasta_confirmacion(crear_ventana, accion):
    v = crear_ventana()
    v.show()
    emisiones = []
    v.cancelacion_solicitada.connect(lambda: emisiones.append(True))
    if accion == 'boton_cancelar':
        v.boton_cancelar.click()
    elif accion == 'barra_titulo':
        v.barra_titulo.boton_cerrar.click()
    else:
        getattr(v, accion)()
    v.reject()
    assert emisiones == [True]
    assert v.isVisible()
    assert v.estado is Estado.CANCELANDO
    assert not v.boton_cancelar.isEnabled()
    v.marcar_verificada('ruta simulada')
    assert v.estado is Estado.CANCELANDO
    v.marcar_cancelada()
    assert v.estado is Estado.CANCELADA
    v.close()
    assert not v.isVisible()


def prueba_error_de_limpieza_durante_cancelacion(crear_ventana):
    v = crear_ventana()
    v.solicitar_cancelacion()
    v.mostrar_error(ErrorOperacion('descarga', 'error_archivo'))
    assert v.estado is Estado.ERROR
    assert v.etiqueta_detalle.text() == v._t('descarga_error_error_archivo')
    assert not v.boton_continuar.isEnabled()


@pytest.mark.parametrize('codigo', ['hash_incorrecto', 'tamano_incorrecto', 'error_red', 'origen_no_permitido', 'metadatos_invalidos', 'error_hilo', 'error_inesperado', 'https://privado.test/secreto'])
def prueba_error_traducido(crear_ventana, codigo):
    v = crear_ventana()
    v.mostrar_error(ErrorOperacion('descarga', codigo))
    assert v.estado is Estado.ERROR
    assert not v.boton_continuar.isEnabled()
    esperado = 'error_inesperado' if codigo.startswith('https') else codigo
    assert v.etiqueta_detalle.text() == v._t('descarga_error_' + esperado)


def prueba_reintento_requiere_aceptacion_del_controlador(crear_ventana):
    v = crear_ventana()
    v.actualizar_progreso(5, v.total)
    v.marcar_cancelada()
    emisiones = []
    v.reintento_solicitado.connect(lambda: emisiones.append(True))
    v.boton_reintentar.click()
    assert emisiones == [True]
    assert v.estado is Estado.CANCELADA
    v.reiniciar()
    assert v.estado is Estado.PREPARANDO
    assert v.recibidos == 0
    assert v.boton_reintentar.isHidden()


def prueba_rechaza_instalador_sin_hash(crear_ventana):
    r = _resultado()
    with pytest.raises(ValueError):
        crear_ventana(replace(r, release=replace(r.release, instalador=replace(r.release.instalador, sha256=None))))


@pytest.mark.parametrize('idioma,tema', [('en','claro_tecnet'), ('de','oscuro_tecnet'), ('la','claro_marfil')])
def prueba_idioma_y_tema(crear_ventana, idioma, tema):
    v = crear_ventana(idioma=idioma, tema=tema)
    assert v.traducciones.idioma == idioma
    assert v.colores['id'] == tema
    assert v.boton_cancelar.text() == v._t('descarga_cancelar')
    assert '{' not in v.etiqueta_transferencia.text()
    assert v.colores['acento'] in v.styleSheet()


def prueba_cierre_descarga_en_subproceso(tmp_path):
    codigo = '''
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QCoreApplication, QEvent
from Interfaz.actualizaciones.ventana_descarga import VentanaDescarga
from Pruebas.actualizaciones.prueba_descargador_instalador import _resultado
app = QApplication([])
v = VentanaDescarga(_resultado())
v.show()
app.processEvents()
v.solicitar_cancelacion()
v.marcar_cancelada()
v.close()
v.deleteLater()
QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
'''
    proceso = subprocess.run([sys.executable, '-X', 'faulthandler', '-c', codigo], env={**os.environ, 'LOCALAPPDATA': str(tmp_path), 'QT_QPA_PLATFORM': 'offscreen'}, capture_output=True, text=True, timeout=20)
    assert proceso.returncode == 0, proceso.stdout + proceso.stderr
