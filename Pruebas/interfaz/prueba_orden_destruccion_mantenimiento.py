"""Regresiones del orden de destrucción nativa entre pruebas gráficas."""
import os
from pathlib import Path
import subprocess
import sys

import pytest


CODIGO = r'''
import gc
import threading
import pytest
from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtWidgets import QApplication, QWidget

class RecoleccionEntrePruebas:
    @pytest.hookimpl(hookwrapper=True)
    def pytest_runtest_teardown(self, item, nextitem):
        yield
        # Presiona el ciclo de vida sin desactivar ni modificar el umbral del GC.
        gc.collect()

app = QApplication.instance() or QApplication([])
archivos = [
    "Pruebas/interfaz/prueba_integracion_selector_mantenimiento.py",
    "Pruebas/interfaz/prueba_mantenimiento_actualizaciones.py",
]
if __import__('sys').argv[1] == 'con_ensamblado':
    archivos.insert(0, "Pruebas/interfaz/prueba_ensamblado_diferido.py")
resultado = pytest.main(['-q', *archivos], plugins=[RecoleccionEntrePruebas()])
assert resultado == 0, resultado
assert gc.isenabled()
assert not [h.name for h in threading.enumerate() if h.name.startswith('TNF-')]
QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
app.processEvents()
gc.collect()
# Antes de la corrección el fallo aparece aquí o al crear VentanaPrueba.
ventana = QWidget()
ventana.deleteLater()
QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
print('CIERRE_ORDEN_QT_CORRECTO', flush=True)
'''


@pytest.mark.parametrize('orden', ['mantenimiento', 'con_ensamblado'])
def prueba_orden_mantenimiento_con_gc_y_cierre_real(orden, tmp_path):
    raiz = Path(__file__).resolve().parents[2]
    entorno = os.environ.copy()
    entorno.update(QT_QPA_PLATFORM='offscreen', PYTHONIOENCODING='utf-8',
                   LOCALAPPDATA=str(tmp_path), APPDATA=str(tmp_path))
    salida = subprocess.run(
        [sys.executable, '-X', 'faulthandler', '-c', CODIGO, orden],
        cwd=raiz, env=entorno, capture_output=True, text=True,
        encoding='utf-8', errors='replace', timeout=60,
    )
    diagnostico = f'{salida.returncode}\n{salida.stdout}\n{salida.stderr}'
    assert salida.returncode == 0, diagnostico
    assert 'CIERRE_ORDEN_QT_CORRECTO' in salida.stdout, diagnostico
    for error in ('access violation', 'already deleted', 'Traceback',
                  'Error calling Python override'):
        assert error.lower() not in salida.stderr.lower(), diagnostico
