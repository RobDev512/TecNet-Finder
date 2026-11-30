# ============================================================
# Comprueba trabajadores reales de Python sin depender de Qt.
# Todas las respuestas de red son simuladas.
# ============================================================
from dataclasses import replace
from threading import Event, get_ident
from types import SimpleNamespace

import pytest

from Interfaz.actualizaciones.trabajadores_actualizaciones import (
    ErrorOperacion, FinBusqueda, FinDescarga, TrabajadorActualizaciones,
    crear_trabajador_busqueda, crear_trabajador_descarga,
)
from Motor.actualizaciones.descargador_instalador import ErrorDescarga, EstadoDescarga
from Motor.actualizaciones.modelos import EstadoBusqueda
from Motor.actualizaciones.preferencias_actualizaciones import PreferenciasActualizaciones
from Pruebas.actualizaciones.prueba_descargador_instalador import _resultado, _descargador, DATOS
from Pruebas.actualizaciones.prueba_detector_actualizaciones import buscar, release


def _ejecutar(trabajador):
    trabajador.iniciar()
    assert trabajador.esperar(5)
    return trabajador.resultado()


@pytest.mark.parametrize("manual,automatica,omitida,espera_buscar,espera_notificar", [
    (False, False, False, False, False),
    (False, True, False, True, True),
    (False, True, True, True, False),
    (True, False, True, True, True),
])
def prueba_busqueda_respeta_preferencias(tmp_path, manual, automatica, omitida, espera_buscar, espera_notificar):
    preferencias = PreferenciasActualizaciones(tmp_path)
    preferencias.establecer_busqueda_automatica(automatica)
    if omitida:
        preferencias.omitir_version("1.3.1")
    llamadas = []
    def consultar():
        llamadas.append(get_ident())
        return buscar(release())
    trabajador = crear_trabajador_busqueda(SimpleNamespace(buscar=consultar), preferencias, manual=manual)
    fin = _ejecutar(trabajador)
    assert isinstance(fin, FinBusqueda)
    assert (fin.resultado is not None) is espera_buscar
    assert fin.notificar is espera_notificar
    assert bool(llamadas) is espera_buscar
    assert all(identificador != get_ident() for identificador in llamadas)
    assert (preferencias.leer().ultima_busqueda is not None) is espera_buscar


@pytest.mark.parametrize("estado", [EstadoBusqueda.SIN_ACTUALIZACION, EstadoBusqueda.ERROR_CONEXION, EstadoBusqueda.ERROR_SERVICIO])
def prueba_busqueda_registra_estados_sin_notificar(tmp_path, estado):
    preferencias = PreferenciasActualizaciones(tmp_path)
    resultado = replace(_resultado(), estado=estado, release=None)
    fin = _ejecutar(crear_trabajador_busqueda(SimpleNamespace(buscar=lambda: resultado), preferencias, manual=True))
    assert fin == FinBusqueda(resultado, False)
    assert preferencias.leer().ultima_busqueda.estado is estado


def prueba_error_guardado_no_impide_notificar(tmp_path, monkeypatch):
    preferencias = PreferenciasActualizaciones(tmp_path)
    def fallar(_resultado):
        raise PermissionError("Simulado")
    monkeypatch.setattr(preferencias, "registrar_busqueda", fallar)
    resultado = _resultado()
    fin = _ejecutar(crear_trabajador_busqueda(SimpleNamespace(buscar=lambda: resultado), preferencias, manual=True))
    assert fin == FinBusqueda(resultado, True, ErrorOperacion("preferencias", "error_archivo"))


def prueba_busqueda_cancelada_antes_de_consultar(tmp_path):
    preferencias = PreferenciasActualizaciones(tmp_path)
    llamadas = []
    trabajador = crear_trabajador_busqueda(SimpleNamespace(buscar=lambda: llamadas.append(True)), preferencias, manual=True)
    trabajador.cancelar()
    assert _ejecutar(trabajador) == FinBusqueda()
    assert not llamadas
    assert preferencias.leer().ultima_busqueda is None


def prueba_cierre_durante_busqueda_descarta_resultado(tmp_path):
    entrada, salida = Event(), Event()
    preferencias = PreferenciasActualizaciones(tmp_path)
    def consultar():
        entrada.set()
        assert salida.wait(5)
        return _resultado()
    trabajador = crear_trabajador_busqueda(SimpleNamespace(buscar=consultar), preferencias, manual=True)
    trabajador.iniciar()
    try:
        assert entrada.wait(5)
        trabajador.cancelar()
        assert not trabajador.esperar(0)
    finally:
        salida.set()
        assert trabajador.esperar(5)
    assert trabajador.resultado() == FinBusqueda()
    assert preferencias.leer().ultima_busqueda is None


def prueba_descarga_real_simulada_con_progreso(tmp_path):
    trabajador = crear_trabajador_descarga(_descargador(tmp_path), _resultado())
    fin = _ejecutar(trabajador)
    assert isinstance(fin, FinDescarga)
    assert fin.ruta.read_bytes() == DATOS
    assert trabajador.tomar_progreso() == (len(DATOS), len(DATOS))
    assert trabajador.tomar_progreso() is None


def prueba_descarga_cancelada_antes_de_iniciar(tmp_path):
    trabajador = crear_trabajador_descarga(_descargador(tmp_path), _resultado())
    trabajador.cancelar()
    assert _ejecutar(trabajador) == ErrorOperacion("descarga", "cancelada")
    assert not list(tmp_path.iterdir())


def prueba_cancelacion_cooperativa_desde_otro_hilo():
    entrada, salida = Event(), Event()
    def descargar(_resultado, *, progreso, cancelar):
        entrada.set()
        progreso(1, 10)
        assert salida.wait(5)
        assert cancelar()
        raise ErrorDescarga(EstadoDescarga.CANCELADA)
    trabajador = crear_trabajador_descarga(SimpleNamespace(descargar=descargar), _resultado())
    trabajador.iniciar()
    try:
        assert entrada.wait(5)
        trabajador.cancelar()
        assert not trabajador.esperar(0)
        with pytest.raises(RuntimeError):
            trabajador.resultado()
    finally:
        salida.set()
        assert trabajador.esperar(5)
    assert trabajador.resultado() == ErrorOperacion("descarga", "cancelada")


@pytest.mark.parametrize("estado", list(EstadoDescarga))
def prueba_conserva_codigo_de_error_descarga(estado):
    def descargar(*_args, **_kwargs):
        raise ErrorDescarga(estado)
    fin = _ejecutar(crear_trabajador_descarga(SimpleNamespace(descargar=descargar), _resultado()))
    assert fin == ErrorOperacion("descarga", estado.value)


def prueba_error_inesperado_se_convierte_en_resultado():
    def fallar(_cancelacion, _progreso):
        raise RuntimeError("Datos privados simulados")
    assert _ejecutar(TrabajadorActualizaciones("busqueda", fallar)) == ErrorOperacion("busqueda", "error_inesperado")


def prueba_solo_conserva_ultimo_progreso(tmp_path):
    def ejecutar(_cancelacion, progreso):
        for i in range(1000):
            progreso(i, 999)
        return FinDescarga(tmp_path / "archivo.exe")
    trabajador = TrabajadorActualizaciones("descarga", ejecutar)
    _ejecutar(trabajador)
    assert trabajador.tomar_progreso() == (999, 999)
    assert trabajador.tomar_progreso() is None
