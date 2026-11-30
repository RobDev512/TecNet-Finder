# Pruebas de consentimiento; no se ejecutan instaladores.
from dataclasses import replace
import os
import subprocess
import sys

import pytest
from PySide6.QtCore import QCoreApplication, QEvent
from shiboken6 import isValid

from Interfaz.actualizaciones.ventana_instalacion import VentanaInstalacion, DecisionInstalacion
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
        ventana = VentanaInstalacion(resultado if resultado is not None else _resultado())
        ventanas.append(ventana)
        return ventana
    yield crear
    for ventana in ventanas:
        if isValid(ventana):
            ventana.hide()
    aplicacion_qt_compartida.processEvents()
    for ventana in ventanas:
        if isValid(ventana):
            ventana.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    assert all(not isValid(ventana) for ventana in ventanas)


def prueba_version_y_archivo(crear_ventana):
    ventana = crear_ventana()
    assert ventana.etiqueta_version.text() == 'v1.3.0  →  v1.3.1'
    assert ventana.etiqueta_archivo.text() == _resultado().release.instalador.nombre
    assert not ventana.boton_instalar.autoDefault()
    assert not ventana.boton_instalar.isDefault()


@pytest.mark.parametrize('boton,decision', [('boton_instalar', DecisionInstalacion.INSTALAR), ('boton_despues', DecisionInstalacion.DESPUES)])
def prueba_decisiones(crear_ventana, boton, decision):
    ventana = crear_ventana()
    emisiones = []
    ventana.finished.connect(emisiones.append)
    getattr(ventana, boton).click()
    assert emisiones == [int(decision)]


@pytest.mark.parametrize('accion', ['reject', 'close', 'barra'])
def prueba_cierre_no_autoriza(crear_ventana, accion):
    ventana = crear_ventana()
    ventana.show()
    if accion == 'barra':
        ventana.barra_titulo.boton_cerrar.click()
    else:
        getattr(ventana, accion)()
    assert ventana.result() == int(DecisionInstalacion.DESPUES)
    assert not ventana.isVisible()


def prueba_sin_hash_no_muestra_confirmacion(crear_ventana):
    resultado = _resultado()
    with pytest.raises(ValueError):
        crear_ventana(replace(resultado, release=replace(resultado.release, instalador=replace(resultado.release.instalador, sha256=None))))


@pytest.mark.parametrize('idioma,tema', [('en','claro_tecnet'), ('de','oscuro_tecnet'), ('la','claro_marfil')])
def prueba_tema_idioma(crear_ventana, idioma, tema):
    ventana = crear_ventana(idioma=idioma, tema=tema)
    assert ventana.traducciones.idioma == idioma
    assert ventana.colores['id'] == tema
    assert ventana.boton_instalar.text() == ventana._t('instalacion_instalar')
    assert ventana.colores['acento'] in ventana.styleSheet()


def prueba_cierre_en_subproceso(tmp_path):
    codigo = '''
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QCoreApplication, QEvent
from Interfaz.actualizaciones.ventana_instalacion import VentanaInstalacion
from Pruebas.actualizaciones.prueba_descargador_instalador import _resultado
app = QApplication([])
ventana = VentanaInstalacion(_resultado())
ventana.show()
app.processEvents()
ventana.boton_despues.click()
ventana.deleteLater()
QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
'''
    proceso = subprocess.run([sys.executable, '-X', 'faulthandler', '-c', codigo], env={**os.environ, 'LOCALAPPDATA': str(tmp_path), 'QT_QPA_PLATFORM': 'offscreen'}, capture_output=True, text=True, timeout=20)
    assert proceso.returncode == 0, proceso.stdout + proceso.stderr



def prueba_geometria_preparada_antes_de_abrir(crear_ventana):
    ventana = crear_ventana(idioma="de")
    ventana.setMinimumHeight(400)
    ventana.preparar_geometria()
    assert ventana.width() >= ventana.minimumSizeHint().width()
    assert ventana.height() >= max(400, ventana.minimumSizeHint().height(),
                                    ventana.layout().totalHeightForWidth(ventana.width()))
    assert not ventana.isVisible()
