# Integración de ventanas, trabajador y cierre. Sin red ni ejecutables reales.
from dataclasses import replace
from pathlib import Path
from threading import Event
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtWidgets import QWidget, QPlainTextEdit, QDialog, QMessageBox
from shiboken6 import isValid

from Interfaz.actualizaciones.control_actualizaciones import ControlActualizaciones, EstadoActualizaciones as Estado
from Interfaz.actualizaciones.coordinador_actualizaciones import CoordinadorActualizaciones
from Interfaz.actualizaciones.ventana_actualizacion import VentanaActualizacion
from Interfaz.actualizaciones.ventana_descarga import VentanaDescarga, EstadoVentanaDescarga
from Interfaz.actualizaciones.ventana_instalacion import VentanaInstalacion
from Motor.actualizaciones.descargador_instalador import ErrorDescarga, EstadoDescarga
from Motor.actualizaciones.ejecutor_instalador import ErrorInstalacion, EstadoInstalacion
from Motor.actualizaciones.modelos import EstadoBusqueda
from Motor.actualizaciones.preferencias_actualizaciones import PreferenciasActualizaciones
from Pruebas.actualizaciones.prueba_descargador_instalador import _resultado
from Pruebas.interfaz.prueba_control_actualizaciones import _esperar


class VentanaPrueba(QWidget):
    # Imita únicamente el contrato de cierre; la regresión nativa usa VentanaPrincipal real.
    def __init__(self):
        super().__init__()
        self.transicion_ventana_activa = False
        self.editor_codigo = QPlainTextEdit(self)
        self.permitir_cierre = True

    def closeEvent(self, evento):
        if not self.permitir_cierre:
            evento.ignore()
            return
        self.coordinador.preparar_cierre()
        self.coordinador.confirmar_cierre()
        evento.accept()


@pytest.fixture
def crear(tmp_path, monkeypatch, aplicacion_qt_compartida):
    monkeypatch.setenv('LOCALAPPDATA', str(tmp_path))
    ventanas = []
    def construir(*, resultado=None, descargador=None, ejecutor=None):
        llamadas = SimpleNamespace(busquedas=[], descargas=[], instalaciones=[])
        resultado = resultado if resultado is not None else _resultado()
        def buscar():
            llamadas.busquedas.append(True)
            return resultado
        def descargar(publicacion, *, progreso, cancelar):
            llamadas.descargas.append(publicacion)
            if descargador is not None:
                return descargador(publicacion, progreso=progreso, cancelar=cancelar)
            total = publicacion.release.instalador.tamano
            progreso(total, total)
            return tmp_path / 'simulado.exe'
        def ejecutar(publicacion, ruta, *, autorizado):
            llamadas.instalaciones.append((publicacion, ruta, autorizado))
            if ejecutor is not None:
                return ejecutor(publicacion, ruta, autorizado=autorizado)
        ventana = VentanaPrueba()
        control = ControlActualizaciones(detector=SimpleNamespace(buscar=buscar),
            preferencias=PreferenciasActualizaciones(tmp_path),
            descargador=SimpleNamespace(descargar=descargar), intervalo_ms=5)
        c = CoordinadorActualizaciones(ventana, control=control, ejecutor=SimpleNamespace(ejecutar=ejecutar))
        ventana.coordinador = c
        ventanas.append((ventana, c))
        ventana.show()
        return ventana, c, llamadas
    yield construir
    for ventana, c in ventanas:
        if isValid(ventana):
            c.finalizar()
            ventana.hide()
            ventana.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def _aviso(c):
    assert c.buscar(manual=True)
    _esperar(lambda: isinstance(c._dialogo, VentanaActualizacion))
    return c._dialogo


def _instalacion(c):
    _aviso(c).boton_descargar.click()
    _esperar(lambda: isinstance(c._dialogo, VentanaDescarga) and c._dialogo.estado is EstadoVentanaDescarga.VERIFICADA)
    c._dialogo.boton_continuar.click()
    _esperar(lambda: isinstance(c._dialogo, VentanaInstalacion))
    return c._dialogo


def prueba_inicio_respeta_preferencias(crear):
    _, c, llamadas = crear()
    c.control.preferencias.establecer_busqueda_automatica(False)
    c.programar_inicio()
    _esperar(lambda: not c._inicio.isActive() and c.control.estado is Estado.REPOSO)
    assert not llamadas.busquedas and c._dialogo is None


def prueba_sin_novedades_no_abre_ventana(crear):
    _, c, llamadas = crear(resultado=replace(_resultado(), estado=EstadoBusqueda.SIN_ACTUALIZACION, release=None))
    c.programar_inicio()
    _esperar(lambda: llamadas.busquedas and c.control.estado is Estado.REPOSO)
    assert c._pendiente is None and c._dialogo is None and not llamadas.descargas


def prueba_aviso_espera_modal_existente(crear):
    ventana, c, _ = crear()
    modal = QDialog(ventana)
    try:
        modal.open()
        assert c.buscar()
        _esperar(lambda: c._pendiente is not None)
        c._presentar_pendiente()
        assert c._dialogo is None
        modal.reject()
        _esperar(lambda: isinstance(c._dialogo, VentanaActualizacion))
    finally:
        modal.reject()
        modal.deleteLater()


@pytest.mark.parametrize('omitir', [False, True])
def prueba_posponer_u_omitir_no_descarga(crear, omitir):
    _, c, llamadas = crear()
    aviso = _aviso(c)
    (aviso.boton_omitir if omitir else aviso.boton_despues).click()
    assert c._dialogo is None and not llamadas.descargas
    assert (c.control.preferencias.leer().version_omitida is not None) == omitir
    assert c.ejecutar_tras_cierre(0) == 0 and not llamadas.instalaciones


def prueba_cancelar_y_reintentar(crear):
    inicio = Event()
    intentos = []
    def descargar(resultado, *, progreso, cancelar):
        intentos.append(True)
        if len(intentos) == 1:
            from time import monotonic, sleep
            inicio.set()
            limite = monotonic() + 5
            while not cancelar() and monotonic() < limite:
                sleep(.005)
            raise ErrorDescarga(EstadoDescarga.CANCELADA)
        progreso(resultado.release.instalador.tamano, resultado.release.instalador.tamano)
        return Path('simulado.exe')
    _, c, llamadas = crear(descargador=descargar)
    _aviso(c).boton_descargar.click()
    assert inicio.wait(2)
    c._dialogo.boton_cancelar.click()
    _esperar(lambda: c._dialogo.estado is EstadoVentanaDescarga.CANCELADA)
    c._dialogo.boton_reintentar.click()
    _esperar(lambda: c._dialogo.estado is EstadoVentanaDescarga.VERIFICADA)
    assert len(intentos) == 2 and not llamadas.instalaciones


def prueba_error_descarga_y_reintento(crear):
    intentos = []
    def descargar(resultado, *, progreso, cancelar):
        intentos.append(True)
        if len(intentos) == 1:
            raise ErrorDescarga(EstadoDescarga.HASH_INCORRECTO)
        return Path('simulado.exe')
    _, c, _ = crear(descargador=descargar)
    _aviso(c).boton_descargar.click()
    _esperar(lambda: c._dialogo.estado is EstadoVentanaDescarga.ERROR)
    c._dialogo.boton_reintentar.click()
    _esperar(lambda: c._dialogo.estado is EstadoVentanaDescarga.VERIFICADA)


def prueba_posponer_instalacion_conserva_ruta(crear):
    ventana, c, llamadas = crear()
    _instalacion(c).boton_despues.click()
    assert c.control.ruta_verificada is not None
    ventana.close()
    c.finalizar()
    assert c.ejecutar_tras_cierre(0) == 0 and not llamadas.instalaciones


def prueba_instalacion_solo_tras_cierre_confirmado(crear):
    ventana, c, llamadas = crear()
    _instalacion(c).boton_instalar.click()
    assert not ventana.isVisible() and c._cierre_confirmado
    assert not llamadas.instalaciones
    c.finalizar()
    assert c.ejecutar_tras_cierre(0) == 0
    assert len(llamadas.instalaciones) == 1 and llamadas.instalaciones[0][2] is True
    c.ejecutar_tras_cierre(0)
    assert len(llamadas.instalaciones) == 1


def prueba_cierre_rechazado_no_ejecuta(crear):
    ventana, c, llamadas = crear()
    ventana.permitir_cierre = False
    _instalacion(c).boton_instalar.click()
    assert ventana.isVisible() and c._solicitud is None
    c.finalizar()
    assert c.ejecutar_tras_cierre(0) == 0 and not llamadas.instalaciones


def prueba_cancelar_guardado_no_cierra(crear, monkeypatch):
    ventana, c, llamadas = crear()
    ventana.editor_codigo.setPlainText('IP 192.168.0.0')
    monkeypatch.setattr(c, '_guardar_o_descartar_codigo', lambda _: False)
    _instalacion(c).boton_instalar.click()
    assert ventana.isVisible() and c._solicitud is None and not llamadas.instalaciones
    assert ventana.editor_codigo.toPlainText() == 'IP 192.168.0.0'


def prueba_salida_anormal_no_ejecuta(crear):
    _, c, llamadas = crear()
    _instalacion(c).boton_instalar.click()
    c.finalizar()
    assert c.ejecutar_tras_cierre(1) == 1 and not llamadas.instalaciones


def prueba_error_de_ejecucion_informado(crear, monkeypatch):
    avisos = []
    monkeypatch.setattr(QMessageBox, 'critical', lambda *args: avisos.append(args))
    def ejecutar(*args, **kwargs):
        raise ErrorInstalacion(EstadoInstalacion.HASH_INCORRECTO)
    _, c, llamadas = crear(ejecutor=ejecutar)
    _instalacion(c).boton_instalar.click()
    c.finalizar()
    assert c.ejecutar_tras_cierre(0) == 1 and len(avisos) == 1 and len(llamadas.instalaciones) == 1


def prueba_cierre_mientras_busca_suprime_aviso(crear):
    ventana, c, llamadas = crear()
    assert c.buscar()
    ventana.close()
    c.finalizar()
    assert c.control.estado is Estado.CERRADO and c._dialogo is None and c._pendiente is None
    assert c.ejecutar_tras_cierre(0) == 0 and not llamadas.instalaciones


@pytest.mark.skipif(__import__('sys').platform != 'win32', reason='Integración nativa en Windows')
def prueba_flujo_completo_en_subproceso(tmp_path):
    import os
    import subprocess
    import sys
    raiz = Path(__file__).resolve().parents[2]
    codigo = '''
import uuid
from PySide6.QtCore import QTimer
import principal
from Interfaz.actualizaciones.demostracion_integrada import main
from Interfaz.actualizaciones.ventana_actualizacion import VentanaActualizacion
from Interfaz.actualizaciones.ventana_descarga import VentanaDescarga, EstadoVentanaDescarga
from Interfaz.actualizaciones.ventana_instalacion import VentanaInstalacion
principal.NOMBRE_SERVIDOR_INSTANCIA = 'TecNetFinder_Prueba_' + uuid.uuid4().hex
principal.GestorComponenteIA.instalado = lambda self: False
principal.GestorOllama.detener = lambda self: None
mostrar = principal._mostrar_ventana_segun_preferencias

def conducir(app, ventana, preferencias):
    mostrar(app, ventana, preferencias)
    ventana.editor_codigo.clear()
    temporizador = QTimer(ventana)
    def paso():
        dialogo = ventana.coordinador_actualizaciones._dialogo
        if isinstance(dialogo, VentanaActualizacion):
            dialogo.boton_descargar.click()
        elif isinstance(dialogo, VentanaDescarga) and dialogo.estado is EstadoVentanaDescarga.VERIFICADA:
            dialogo.boton_continuar.click()
        elif isinstance(dialogo, VentanaInstalacion):
            temporizador.stop()
            dialogo.boton_instalar.click()
    temporizador.timeout.connect(paso)
    temporizador.start(100)
principal._mostrar_ventana_segun_preferencias = conducir
raise SystemExit(main())
'''
    entorno = os.environ.copy()
    entorno.update(QT_QPA_PLATFORM='windows', PYTHONIOENCODING='utf-8', LOCALAPPDATA=str(tmp_path), APPDATA=str(tmp_path))
    resultado = subprocess.run([sys.executable, '-X', 'faulthandler', '-c', codigo], cwd=raiz,
        env=entorno, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=40)
    diagnostico = f'{resultado.returncode}\n{resultado.stdout}\n{resultado.stderr}'
    assert resultado.returncode == 0, diagnostico
    assert 'INSTALACIÓN SIMULADA después del cierre' in resultado.stdout, diagnostico
    assert 'Traceback' not in resultado.stderr and 'access violation' not in resultado.stderr.lower(), diagnostico
