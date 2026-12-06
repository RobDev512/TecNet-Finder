"""Regresiones del orden de destrucción nativa entre pruebas gráficas."""  # Describe el objetivo del módulo de pruebas.
import os  # Importa os para trabajar con el entorno del proceso.
from pathlib import Path  # Importa Path para construir rutas temporales y localizar archivos del proyecto desde pathlib.
import subprocess  # Importa subprocess para ejecutar procesos aislados y observar su código de salida.
import sys  # Importa sys para consultar el intérprete y la plataforma de ejecución.

import pytest  # Importa pytest para definir pruebas, parametrizaciones y excepciones esperadas.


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


@pytest.mark.parametrize('orden', ['mantenimiento', 'con_ensamblado'])  # Parametriza la prueba para ejecutar cada caso de 'orden' con los valores declarados.
def prueba_orden_mantenimiento_con_gc_y_cierre_real(orden, tmp_path):  # Define el caso de prueba: orden mantenimiento con gc y cierre real.
    raiz = Path(__file__).resolve().parents[2]  # Establece raiz con Path(__file__).resolve().parents[2] para preparar o registrar el estado de prueba.
    entorno = os.environ.copy()  # Guarda en entorno el resultado de os.environ.copy().
    entorno.update(QT_QPA_PLATFORM='offscreen', PYTHONIOENCODING='utf-8',  # Invoca entorno.update con QT_QPA_PLATFORM='offscreen', PYTHONIOENCODING='utf-8', LOCALAPPDATA=str(tmp_path), APPDATA=str(tmp_path).
                   LOCALAPPDATA=str(tmp_path), APPDATA=str(tmp_path))  # Configura los argumentos de esta llamada: LOCALAPPDATA=str(tmp_path), APPDATA=str(tmp_path)).
    salida = subprocess.run(  # Guarda en salida el resultado de subprocess.run([sys.executable, '-X', 'faulthandler', '-c', CODIGO, orden], cwd=raiz, env=entorno, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=60).
        [sys.executable, '-X', 'faulthandler', '-c', CODIGO, orden],  # Incluye [sys.executable, '-X', 'faulthandler', '-c', CODIGO, orden] en los datos o argumentos de la expresión iniciada en la línea 52.
        cwd=raiz, env=entorno, capture_output=True, text=True,  # Configura los argumentos de esta llamada: cwd=raiz, env=entorno, capture_output=True, text=True.
        encoding='utf-8', errors='replace', timeout=60,  # Configura los argumentos de esta llamada: encoding='utf-8', errors='replace', timeout=60.
    )  # Cierra la expresión iniciada en la línea 52.
    diagnostico = f'{salida.returncode}\n{salida.stdout}\n{salida.stderr}'  # Establece diagnostico con f'{salida.returncode}\n{salida.stdout}\n{salida.stderr}' para preparar o registrar el estado de prueba.
    assert salida.returncode == 0, diagnostico  # Comprueba que código de salida de salida sea igual a 0.
    assert 'CIERRE_ORDEN_QT_CORRECTO' in salida.stdout, diagnostico  # Comprueba que 'CIERRE_ORDEN_QT_CORRECTO' esté contenido en salida estándar de salida.
    for error in ('access violation', 'already deleted', 'Traceback',  # Recorre ('access violation', 'already deleted', 'Traceback', 'Error calling Python override') y asigna cada elemento a error.
                  'Error calling Python override'):  # Incluye 'Error calling Python override'): en los datos o argumentos de la expresión iniciada en la línea 60.
        assert error.lower() not in salida.stderr.lower(), diagnostico  # Comprueba que error.lower() no esté contenido en salida.stderr.lower().
