# ============================================================
# Archivo: conftest.py
# Proyecto: TecNet Finder
# Materia: Lenguajes y Autómatas II
#
# Descripción:
# Administra explícitamente las ventanas de las pruebas que
# construyen la interfaz principal y el selector de modos.
# ============================================================

import pytest  # Importa pytest para definir pruebas, parametrizaciones y excepciones esperadas.

from PySide6.QtCore import QCoreApplication, QEvent  # Importa QCoreApplication para procesar los eventos diferidos de Qt, QEvent para identificar el evento de destrucción diferida desde PySide6.QtCore.
from PySide6.QtWidgets import QApplication  # Garantiza la disponibilidad del fixture de sesión.
from shiboken6 import isValid  # Importa isValid para comprobar si el objeto nativo de Qt continúa existiendo desde shiboken6.


def _liberar_ventanas(aplicacion, ventanas):  # Destruye de forma ordenada las ventanas de Qt creadas en las pruebas.
    # Mantiene las referencias hasta completar la destrucción nativa.
    for ventana in ventanas:  # Recorre todas las ventanas conservadas por la preparación de prueba.
        if isValid(ventana):  # Comprueba que la ventana todavía tenga un objeto nativo válido.
            ventana.hide()  # Oculta la ventana sin perder la referencia que permitirá destruirla de forma ordenada.

    # Procesa las operaciones inmediatas mientras los objetos son válidos.
    aplicacion.processEvents()  # Procesa los eventos inmediatos antes de solicitar la destrucción diferida.

    for ventana in ventanas:  # Recorre nuevamente las ventanas después de procesar los eventos de cierre y ocultación.
        if isValid(ventana):  # Evita llamar a deleteLater sobre un objeto que ya fue destruido.
            ventana.deleteLater()  # Solicita la destrucción diferida del objeto nativo de Qt.

    # Completa las eliminaciones diferidas sin esperar a otra prueba.
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)  # Procesa los eventos publicados de Qt de tipo QEvent.Type.DeferredDelete para completar la destrucción.
    assert all(not isValid(ventana) for ventana in ventanas)  # Verifica que todas las ventanas hayan dejado de ser objetos nativos válidos antes de continuar.


@pytest.fixture  # Registra una preparación reutilizable de pytest con su ciclo de vida de prueba.
def ventana_prueba(aplicacion_qt_compartida):  # Define el fixture que suministra una ventana principal a la prueba y administra su destrucción.
    from Interfaz.ventanas.ventana_principal import VentanaPrincipal  # Importa VentanaPrincipal desde Interfaz.ventanas.ventana_principal.

    ventana = VentanaPrincipal()  # Construye la ventana principal que se probará con la QApplication compartida.
    # El selector de la barra es una ventana independiente sin padre Qt.
    selector = ventana.barra_titulo.selector_media_pantalla  # Recupera el selector independiente de la barra de título para incluirlo en la limpieza.
    ventanas = [selector, ventana] if selector is not None else [ventana]  # Conserva ambos objetos en el orden de destrucción previsto, o únicamente la ventana si no hay selector.
    try:  # Protege las operaciones de prueba para ejecutar también su manejo de excepciones o limpieza.
        yield ventana  # Entrega ventana a la prueba y reanuda la limpieza después de ella.
    finally:  # Garantiza la limpieza o liberación de recursos aunque falle la comprobación.
        _liberar_ventanas(aplicacion_qt_compartida, ventanas)  # Libera los objetos del fixture después de la prueba, incluso si falló alguna aserción.


@pytest.fixture  # Registra una preparación reutilizable de pytest con su ciclo de vida de prueba.
def selector_prueba(aplicacion_qt_compartida):  # Define el fixture que administra el selector de media pantalla de forma independiente.
    from Interfaz.ventanas.barra_titulo import SelectorMediaPantalla  # Importa SelectorMediaPantalla desde Interfaz.ventanas.barra_titulo.

    selector = SelectorMediaPantalla()  # Construye el selector que recibirá la prueba.
    try:  # Protege las operaciones de prueba para ejecutar también su manejo de excepciones o limpieza.
        yield selector  # Entrega selector a la prueba y reanuda la limpieza después de ella.
    finally:  # Garantiza la limpieza o liberación de recursos aunque falle la comprobación.
        _liberar_ventanas(aplicacion_qt_compartida, [selector])  # Completa la destrucción nativa del selector antes de iniciar otra prueba gráfica.


@pytest.fixture  # Registra una preparación reutilizable de pytest con su ciclo de vida de prueba.
def mantenimiento_prueba(aplicacion_qt_compartida):  # Administra una ventana de mantenimiento y garantiza la destrucción nativa al concluir la prueba.
    # close() solo oculta el diálogo: no completa su destrucción nativa.
    # Conservamos el árbol Qt hasta DeferredDelete, antes de otra prueba.
    from Interfaz.ventanas.ventana_mantenimiento import VentanaMantenimiento  # Importa VentanaMantenimiento desde Interfaz.ventanas.ventana_mantenimiento.

    ventana = VentanaMantenimiento()  # Construye el diálogo de mantenimiento que utilizará la prueba.
    try:  # Protege las operaciones de prueba para ejecutar también su manejo de excepciones o limpieza.
        yield ventana  # Entrega ventana a la prueba y reanuda la limpieza después de ella.
    finally:  # Garantiza la limpieza o liberación de recursos aunque falle la comprobación.
        _liberar_ventanas(aplicacion_qt_compartida, [ventana])  # Completa la destrucción diferida del diálogo antes de abandonar el fixture.
