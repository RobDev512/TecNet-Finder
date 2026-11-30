# Pruebas del aviso de actualización con publicaciones ficticias.
from dataclasses import replace
from types import SimpleNamespace
import os
import subprocess
import sys

import pytest
from PySide6.QtCore import QCoreApplication, QEvent, Qt
from shiboken6 import isValid

from Interfaz.actualizaciones import ventana_actualizacion as modulo
from Interfaz.actualizaciones.ventana_actualizacion import DecisionActualizacion, VentanaActualizacion
from Motor.actualizaciones.modelos import EstadoBusqueda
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
        ventana = VentanaActualizacion(resultado if resultado is not None else _resultado())
        ventanas.append(ventana)
        return ventana
    yield crear
    for ventana in ventanas:
        if isValid(ventana):
            ventana.close()
            ventana.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def prueba_presenta_versiones_y_notas_sin_html(crear_ventana):
    resultado = _resultado()
    texto = '<img src="https://evil.test/a">\n# Novedades'
    ventana = crear_ventana(replace(resultado, release=replace(resultado.release, titulo=texto, novedades=texto)))
    assert ventana.etiqueta_publicacion.textFormat() == Qt.TextFormat.PlainText
    assert ventana.etiqueta_publicacion.text() == texto
    assert ventana.notas.toPlainText() == texto
    assert ventana.notas.isReadOnly()
    assert ventana.etiqueta_tamano.text().endswith('MiB')


@pytest.mark.parametrize('boton,decision', [('boton_descargar', DecisionActualizacion.DESCARGAR), ('boton_omitir', DecisionActualizacion.OMITIR), ('boton_despues', DecisionActualizacion.DESPUES)])
def prueba_decision_explicita(crear_ventana, boton, decision):
    ventana = crear_ventana()
    emisiones = []
    ventana.finished.connect(emisiones.append)
    getattr(ventana, boton).click()
    assert emisiones == [int(decision)]
    assert ventana.result() == int(decision)


def prueba_cerrar_equivale_a_posponer(crear_ventana):
    ventana = crear_ventana()
    ventana.show()
    ventana.barra_titulo.boton_cerrar.click()
    assert ventana.result() == int(DecisionActualizacion.DESPUES)
    assert not ventana.isVisible()


@pytest.mark.parametrize('sin_instalador', [False, True])
def prueba_descarga_deshabilitada_sin_integridad(crear_ventana, sin_instalador):
    resultado = _resultado()
    instalador = None if sin_instalador else replace(resultado.release.instalador, sha256=None)
    ventana = crear_ventana(replace(resultado, release=replace(resultado.release, instalador=instalador)))
    assert not ventana.boton_descargar.isEnabled()
    assert ventana.boton_publicacion.isEnabled()
    assert ventana.boton_omitir.isEnabled()
    ventana._descargar()
    assert ventana.result() == int(DecisionActualizacion.DESPUES)


def prueba_enlace_solo_por_accion_explicita(crear_ventana, monkeypatch):
    urls = []
    monkeypatch.setattr(modulo, 'QDesktopServices', SimpleNamespace(openUrl=lambda url: urls.append(url.toString()) or True))
    ventana = crear_ventana()
    assert urls == []
    ventana.boton_publicacion.click()
    assert urls == [_resultado().release.url]


def prueba_enlace_no_oficial_deshabilitado(crear_ventana):
    resultado = _resultado()
    ventana = crear_ventana(replace(resultado, release=replace(resultado.release, url='https://evil.test')))
    assert not ventana.boton_publicacion.isEnabled()


def prueba_notas_vacias(crear_ventana):
    resultado = _resultado()
    ventana = crear_ventana(replace(resultado, release=replace(resultado.release, novedades=' ')))
    assert ventana.notas.toPlainText() == ventana._t('sin_notas')


def prueba_no_permite_aviso_sin_actualizacion(crear_ventana):
    with pytest.raises(ValueError):
        crear_ventana(replace(_resultado(), estado=EstadoBusqueda.SIN_ACTUALIZACION))


@pytest.mark.parametrize('idioma,tema', [('en','claro_tecnet'), ('de','oscuro_tecnet'), ('la','claro_marfil')])
def prueba_adapta_idioma_y_tema(crear_ventana, idioma, tema):
    ventana = crear_ventana(idioma=idioma, tema=tema)
    assert ventana.traducciones.idioma == idioma
    assert ventana.colores['id'] == tema
    assert ventana.boton_descargar.text() == ventana._t('descargar')
    assert ventana.colores['acento'] in ventana.styleSheet()


def prueba_cierre_aviso_en_subproceso(tmp_path):
    # Comprueba también la destrucción del intérprete tras cerrar la ventana.
    codigo = '''
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QCoreApplication, QEvent
from Interfaz.actualizaciones.ventana_actualizacion import VentanaActualizacion
from Pruebas.actualizaciones.prueba_descargador_instalador import _resultado
app = QApplication([])
ventana = VentanaActualizacion(_resultado())
ventana.show()
app.processEvents()
ventana.boton_despues.click()
ventana.deleteLater()
QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
'''
    proceso = subprocess.run([sys.executable, '-X', 'faulthandler', '-c', codigo], env={**os.environ, 'LOCALAPPDATA': str(tmp_path), 'QT_QPA_PLATFORM': 'offscreen'}, capture_output=True, text=True, timeout=20)
    assert proceso.returncode == 0, proceso.stdout + proceso.stderr
