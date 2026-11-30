# ============================================================
# Archivo: conftest.py
# Proyecto: TecNet Finder
# Materia: Lenguajes y Automatas II
#
# Descripcion:
# Conserva una instancia compartida de QApplication durante
# toda la sesion de pruebas graficas.
# ============================================================

import os
import sys
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture(scope="session", autouse=True)
def aplicacion_qt_compartida():
    # Evita iniciar Qt cuando solo se ejecutan pruebas no graficas.
    if "PySide6.QtWidgets" not in sys.modules:
        yield None
        return

    from PySide6.QtWidgets import QApplication

    # Reutiliza la instancia existente o crea una nueva.
    aplicacion = QApplication.instance()

    if aplicacion is None:
        aplicacion = QApplication([])

    # Conserva la referencia durante toda la sesion.
    yield aplicacion
