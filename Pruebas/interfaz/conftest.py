# ============================================================
# Archivo: conftest.py
# Proyecto: TecNet Finder
# Materia: Lenguajes y Autómatas II
#
# Descripción:
# Administra explícitamente las ventanas de las pruebas que
# construyen la interfaz principal y el selector de modos.
# ============================================================

import pytest

from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtWidgets import QApplication  # Garantiza la disponibilidad del fixture de sesión.
from shiboken6 import isValid


def _liberar_ventanas(aplicacion, ventanas):
    # Mantiene las referencias hasta completar la destrucción nativa.
    for ventana in ventanas:
        if isValid(ventana):
            ventana.hide()

    # Procesa las operaciones inmediatas mientras los objetos son válidos.
    aplicacion.processEvents()

    for ventana in ventanas:
        if isValid(ventana):
            ventana.deleteLater()

    # Completa las eliminaciones diferidas sin esperar a otra prueba.
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    assert all(not isValid(ventana) for ventana in ventanas)


@pytest.fixture
def ventana_prueba(aplicacion_qt_compartida):
    from Interfaz.ventanas.ventana_principal import VentanaPrincipal

    ventana = VentanaPrincipal()
    # El selector de la barra es una ventana independiente sin padre Qt.
    selector = ventana.barra_titulo.selector_media_pantalla
    ventanas = [selector, ventana] if selector is not None else [ventana]
    try:
        yield ventana
    finally:
        _liberar_ventanas(aplicacion_qt_compartida, ventanas)


@pytest.fixture
def selector_prueba(aplicacion_qt_compartida):
    from Interfaz.ventanas.barra_titulo import SelectorMediaPantalla

    selector = SelectorMediaPantalla()
    try:
        yield selector
    finally:
        _liberar_ventanas(aplicacion_qt_compartida, [selector])


@pytest.fixture
def mantenimiento_prueba(aplicacion_qt_compartida):
    # close() solo oculta el diálogo: no completa su destrucción nativa.
    # Conservamos el árbol Qt hasta DeferredDelete, antes de otra prueba.
    from Interfaz.ventanas.ventana_mantenimiento import VentanaMantenimiento

    ventana = VentanaMantenimiento()
    try:
        yield ventana
    finally:
        _liberar_ventanas(aplicacion_qt_compartida, [ventana])
