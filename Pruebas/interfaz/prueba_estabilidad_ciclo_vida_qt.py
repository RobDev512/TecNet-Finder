# ============================================================
# Archivo: prueba_estabilidad_ciclo_vida_qt.py
# Proyecto: TecNet Finder
# Materia: Lenguajes y Automatas II
#
# Descripcion:
# Previene regresiones en la administracion de objetos nativos,
# referencias y temporizadores de PySide6 y Shiboken6.
# ============================================================

import os
import sys
import subprocess
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEvent
from PySide6.QtWidgets import QApplication, QScrollArea
from shiboken6 import delete, isValid

from Interfaz.resultados.visor_triplos import (
    SelectorInstruccionTriplos,
    DelegadoOpcionesTriplos,
)

from Interfaz.ventanas.ventana_mantenimiento import (
    DesplazamientoSuave,
)


def _app():
    return QApplication.instance() or QApplication([])


def prueba_delegado_ignora_selector_destruido():
    app = _app()

    selector = SelectorInstruccionTriplos()

    # El delegado independiente permite comprobar su
    # comportamiento despues de destruir el selector.
    delegado = DelegadoOpcionesTriplos(selector)

    try:
        delete(selector)

        assert not isValid(selector)

        fondo, texto = delegado.colores_fila(0)

        assert fondo == delegado.color_normal
        assert texto == delegado.texto_normal

    finally:
        if isValid(delegado):
            delete(delegado)

        if isValid(selector):
            delete(selector)


def prueba_desplazamiento_ignora_area_destruida():
    app = _app()

    area = QScrollArea()
    controlador = DesplazamientoSuave(area)

    # Conserva el controlador para comprobar su respuesta
    # cuando el area desplazable deja de existir.
    controlador.setParent(None)

    try:
        delete(area)

        assert not isValid(area)

        assert controlador.eventFilter(
            controlador,
            QEvent(QEvent.Type.Hide)
        ) is False

        # Evento sintetico para comprobar la validacion
        # previa al procesamiento real de la rueda.
        assert controlador.eventFilter(
            controlador,
            QEvent(QEvent.Type.Wheel)
        ) is False

    finally:
        if isValid(controlador):
            delete(controlador)

        if isValid(area):
            delete(area)


# Ejecuta el dialogo en un interprete independiente para
# detectar errores que ocurran despues de terminar Python.
CODIGO_SUBPROCESO = """
import os
import sys

os.environ["QT_QPA_PLATFORM"] = "offscreen"

from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtWidgets import QApplication, QTabWidget
from shiboken6 import isValid

from Interfaz.ventanas.ventana_mantenimiento import (
    VentanaMantenimiento,
)

app = QApplication([])
modo = sys.argv[1]

ventana = VentanaMantenimiento()

if modo in ("visible", "temporizadores"):
    ventana.show()
    app.processEvents()

    pestanas = ventana.findChild(
        QTabWidget,
        "MantenimientoPestanas"
    )

    assert pestanas is not None
    assert pestanas.count() >= 2

    pestanas.setCurrentIndex(1)
    app.processEvents()
    pestanas.setCurrentIndex(0)

ventana.close()

if modo == "temporizadores":
    # Destruye el dialogo antes de atender los
    # temporizadores pendientes del cambio de pestana.
    ventana.deleteLater()

    QCoreApplication.sendPostedEvents(
        None,
        QEvent.Type.DeferredDelete
    )

    assert not isValid(ventana)

    app.processEvents()

del ventana

print("CICLO_QT_CORRECTO", flush=True)
"""


@pytest.mark.parametrize(
    "modo",
    ["cerrada", "visible", "temporizadores"]
)
def prueba_mantenimiento_finaliza_sin_error_nativo(modo):
    raiz = Path(__file__).resolve().parents[2]

    entorno = os.environ.copy()
    entorno["QT_QPA_PLATFORM"] = "offscreen"
    entorno["PYTHONIOENCODING"] = "utf-8"

    resultado = subprocess.run(
        [
            sys.executable,
            "-X",
            "faulthandler",
            "-c",
            CODIGO_SUBPROCESO,
            modo,
        ],
        cwd=raiz,
        env=entorno,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=30,
    )

    diagnostico = (
        f"Modo: {modo}\n"
        f"Salida: {resultado.returncode}\n"
        f"{resultado.stdout}\n"
        f"{resultado.stderr}"
    )

    assert resultado.returncode == 0, diagnostico
    assert "CICLO_QT_CORRECTO" in resultado.stdout
    assert "access violation" not in resultado.stderr.lower()
    assert "already deleted" not in resultado.stderr.lower()
    assert "Error calling Python override" not in resultado.stderr
    assert "Traceback" not in resultado.stderr


@pytest.mark.skipif(
    sys.platform != "win32",
    reason="Regresion especifica del cierre nativo en Windows"
)
def prueba_aplicacion_completa_finaliza_sin_error_nativo(tmp_path):
    raiz = Path(__file__).resolve().parents[2]

    codigo = """
import sys
import uuid

from PySide6.QtCore import QTimer

import principal

# Aisla la instancia de pruebas de una sesion real.
principal.NOMBRE_SERVIDOR_INSTANCIA = (
    "TecNetFinder_Prueba_" + uuid.uuid4().hex
)

# Evita iniciar o detener el runtime externo de IA.
principal.GestorComponenteIA.instalado = lambda self: False
principal.GestorOllama.detener = lambda self: None

mostrar_original = (
    principal._mostrar_ventana_segun_preferencias
)

def mostrar_y_cerrar(app, ventana, preferencias):
    mostrar_original(app, ventana, preferencias)

    def comprobar_configuracion():
        control = ventana.control_configuracion

        assert control.ventana_configuracion_preparada is not None

        print("CONFIGURACION_PREPARADA", flush=True)

    QTimer.singleShot(
        1000,
        ventana,
        comprobar_configuracion
    )

    QTimer.singleShot(
        1800,
        ventana,
        ventana.close
    )

principal._mostrar_ventana_segun_preferencias = mostrar_y_cerrar

from Interfaz.actualizaciones.coordinador_actualizaciones import CoordinadorActualizaciones
from Interfaz.actualizaciones.control_actualizaciones import ControlActualizaciones
from Motor.actualizaciones.modelos import EstadoBusqueda, ResultadoBusqueda, VersionEstable
from types import SimpleNamespace

def fabrica_actualizaciones(ventana):
    detector = SimpleNamespace(buscar=lambda: ResultadoBusqueda(
        EstadoBusqueda.SIN_ACTUALIZACION, VersionEstable(1, 3, 0)))
    return CoordinadorActualizaciones(ventana, control=ControlActualizaciones(detector=detector))

resultado = principal.iniciar_aplicacion(fabrica_actualizaciones=fabrica_actualizaciones)

print("CIERRE_TNF_CORRECTO", flush=True)

sys.exit(resultado)
"""

    entorno = os.environ.copy()
    entorno["QT_QPA_PLATFORM"] = "windows"
    entorno["PYTHONIOENCODING"] = "utf-8"
    entorno["LOCALAPPDATA"] = str(tmp_path)
    entorno["APPDATA"] = str(tmp_path)

    resultado = subprocess.run(
        [
            sys.executable,
            "-X",
            "faulthandler",
            "-c",
            codigo,
        ],
        cwd=raiz,
        env=entorno,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=30,
    )

    diagnostico = (
        f"Salida: {resultado.returncode}\n"
        f"{resultado.stdout}\n"
        f"{resultado.stderr}"
    )

    assert resultado.returncode == 0, diagnostico
    assert "CONFIGURACION_PREPARADA" in resultado.stdout
    assert "CIERRE_TNF_CORRECTO" in resultado.stdout
    assert "access violation" not in resultado.stderr.lower()
    assert "already deleted" not in resultado.stderr.lower()
    assert "Error calling Python override" not in resultado.stderr
    assert "Traceback" not in resultado.stderr
