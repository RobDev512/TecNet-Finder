# ============================================================
# Proyecto: TecNet Finder
# Coordina actualizaciones en el hilo propietario de Qt.
# No abre ventanas ni ejecuta instaladores.
# ============================================================
from enum import Enum
from pathlib import Path

from PySide6.QtCore import QObject, QTimer, Signal, Slot

from Motor.actualizaciones.detector_actualizaciones import DetectorActualizaciones
from Motor.actualizaciones.descargador_instalador import DescargadorInstalador, EstadoDescarga
from Motor.actualizaciones.modelos import ResultadoBusqueda
from Motor.actualizaciones.preferencias_actualizaciones import PreferenciasActualizaciones
from Interfaz.actualizaciones.trabajadores_actualizaciones import (
    ErrorOperacion, FinBusqueda, FinDescarga, FinRecuperacion,
    crear_trabajador_busqueda, crear_trabajador_descarga, crear_trabajador_recuperacion,
)


class EstadoActualizaciones(str, Enum):
    REPOSO = "reposo"
    BUSCANDO = "buscando"
    DISPONIBLE = "disponible"
    DESCARGANDO = "descargando"
    CANCELANDO = "cancelando"
    VERIFICADO = "verificado"
    RECUPERANDO = "recuperando"
    CERRANDO = "cerrando"
    CERRADO = "cerrado"


class ControlActualizaciones(QObject):
    # Las señales se emiten exclusivamente desde el hilo del controlador.
    estado_cambiado = Signal(object)
    busqueda_finalizada = Signal(object)  # ResultadoBusqueda, incluso sin novedades.
    actualizacion_disponible = Signal(object)  # Respeta la omision salvo busqueda manual.
    busqueda_omitida = Signal()
    progreso_descarga = Signal(object, object)  # Bytes Python, sin limite de entero Qt de 32 bits.
    descarga_verificada = Signal(object)  # Path, no implica autorizacion de instalacion.
    descarga_cancelada = Signal()
    instalador_recuperado = Signal(object)
    mantenimiento_cambiado = Signal()
    error = Signal(object)  # ErrorOperacion con codigo traducible.

    def __init__(self, padre=None, *, detector=None, preferencias=None, descargador=None, registro=None, intervalo_ms=50):
        super().__init__(padre)
        self._detector = detector if detector is not None else DetectorActualizaciones()
        self.preferencias = preferencias if preferencias is not None else PreferenciasActualizaciones()
        self._descargador = descargador if descargador is not None else DescargadorInstalador()
        self.registro = registro
        self._estado = EstadoActualizaciones.REPOSO
        self._trabajador = None
        self._publicacion = None
        self._ruta = None
        self._notificando = False
        self._temporizador = QTimer(self)
        self._temporizador.setInterval(intervalo_ms)
        self._temporizador.timeout.connect(self._consultar_trabajador)

    @property
    def estado(self) -> EstadoActualizaciones:
        return self._estado

    @property
    def resultado_disponible(self) -> ResultadoBusqueda | None:
        return self._publicacion

    @property
    def ruta_verificada(self) -> Path | None:
        return self._ruta

    def _cambiar_estado(self, estado):
        if self._estado is not estado:
            self._estado = estado
            self.estado_cambiado.emit(estado)

    def _puede_iniciar(self):
        return (not self._notificando and self._trabajador is None and self._estado in (
            EstadoActualizaciones.REPOSO, EstadoActualizaciones.DISPONIBLE, EstadoActualizaciones.VERIFICADO))

    def _iniciar(self, trabajador, estado):
        self._trabajador = trabajador
        try:
            trabajador.iniciar()
        except RuntimeError:
            self._trabajador = None
            self._cambiar_estado(EstadoActualizaciones.DISPONIBLE if self._publicacion else EstadoActualizaciones.REPOSO)
            self.error.emit(ErrorOperacion(trabajador.operacion, "error_hilo"))
            return False
        self._temporizador.start()
        self._cambiar_estado(estado)
        return True

    def buscar(self, *, manual: bool = False) -> bool:
        """True indica que se acepto la solicitud, no que exista una actualizacion."""
        if not self._puede_iniciar():
            return False
        self._publicacion = None
        self._ruta = None
        return self._iniciar(crear_trabajador_busqueda(self._detector, self.preferencias, manual=manual), EstadoActualizaciones.BUSCANDO)

    def descargar(self) -> bool:
        """Solo se invoca tras una decision explicita del usuario."""
        if not self._puede_iniciar() or self._estado is not EstadoActualizaciones.DISPONIBLE:
            return False
        if self._publicacion is None or not self._publicacion.instalador_verificable:
            self.error.emit(ErrorOperacion("descarga", EstadoDescarga.METADATOS_INVALIDOS.value))
            return False
        self._ruta = None
        return self._iniciar(crear_trabajador_descarga(self._descargador, self._publicacion, self.registro), EstadoActualizaciones.DESCARGANDO)

    def instalador_pendiente(self):
        return self.registro.leer() if self.registro is not None else None

    def recuperar_instalador(self):
        if not self._puede_iniciar() or self.registro is None or self.instalador_pendiente() is None:
            return False
        self._publicacion = None
        self._ruta = None
        return self._iniciar(crear_trabajador_recuperacion(self._detector, self.registro), EstadoActualizaciones.RECUPERANDO)

    def establecer_busqueda_automatica(self, activada):
        if not self._puede_iniciar():
            return False
        try:
            self.preferencias.establecer_busqueda_automatica(activada)
        except OSError:
            self.error.emit(ErrorOperacion("preferencias", "error_archivo"))
            return False
        self.mantenimiento_cambiado.emit()
        return True

    def quitar_omision(self):
        if not self._puede_iniciar():
            return False
        try:
            self.preferencias.quitar_omision()
        except OSError:
            self.error.emit(ErrorOperacion("preferencias", "error_archivo"))
            return False
        self.mantenimiento_cambiado.emit()
        return True

    def olvidar_instalador(self):
        if not self._puede_iniciar() or self.registro is None:
            return False
        try:
            self.registro.olvidar()
        except OSError:
            self.error.emit(ErrorOperacion("registro", "error_archivo"))
            return False
        self.mantenimiento_cambiado.emit()
        return True

    def cancelar_descarga(self) -> bool:
        if self._estado is not EstadoActualizaciones.DESCARGANDO or self._trabajador is None:
            return False
        self._trabajador.cancelar()
        self._cambiar_estado(EstadoActualizaciones.CANCELANDO)
        return True

    def omitir_version(self) -> bool:
        if not self._puede_iniciar() or self._estado is not EstadoActualizaciones.DISPONIBLE or self._publicacion is None:
            return False
        try:
            self.preferencias.omitir_version(self._publicacion.release.version)
        except OSError:
            self.error.emit(ErrorOperacion("preferencias", "error_archivo"))
            return False
        self._publicacion = None
        self._cambiar_estado(EstadoActualizaciones.REPOSO)
        return True

    @Slot()
    def _consultar_trabajador(self):
        trabajador = self._trabajador
        if trabajador is None:
            return
        if self._estado is EstadoActualizaciones.CERRANDO:
            if not trabajador.activo():
                self.finalizar(0)
            return
        if trabajador.activo():
            progreso = trabajador.tomar_progreso()
            if progreso is not None and self._estado is EstadoActualizaciones.DESCARGANDO:
                self.progreso_descarga.emit(*progreso)
            return  # La ultima muestra se recupera una vez que el hilo termina.
        trabajador.esperar(0)
        self._temporizador.stop()  # Evita reentradas si una señal abre un bucle de eventos.
        progreso = trabajador.tomar_progreso()
        if progreso is not None and self._estado is EstadoActualizaciones.DESCARGANDO:
            self.progreso_descarga.emit(*progreso)
        # Un receptor puede solicitar cierre o cancelacion durante una señal.
        if self._trabajador is not trabajador:
            return
        if self._estado is EstadoActualizaciones.CERRANDO:
            self.finalizar(0)
            return
        resultado = trabajador.resultado()
        cancelada = self._estado is EstadoActualizaciones.CANCELANDO
        self._trabajador = None
        self._temporizador.stop()
        # Evita iniciar una nueva operacion en mitad de las notificaciones de fin.
        self._notificando = True
        try:
            self._notificar_fin(resultado, cancelada)
        finally:
            self._notificando = False

    def _abierto(self):
        return self._estado not in (EstadoActualizaciones.CERRANDO, EstadoActualizaciones.CERRADO)

    def _notificar_fin(self, resultado, cancelada):
        if isinstance(resultado, FinBusqueda):
            self._publicacion = resultado.resultado if resultado.notificar else None
            self._cambiar_estado(EstadoActualizaciones.DISPONIBLE if self._publicacion else EstadoActualizaciones.REPOSO)
            if self._abierto() and resultado.advertencia:
                self.error.emit(resultado.advertencia)
            if self._abierto():
                if resultado.resultado is None:
                    self.busqueda_omitida.emit()
                else:
                    self.busqueda_finalizada.emit(resultado.resultado)
            if self._abierto() and self._publicacion is not None:
                self.actualizacion_disponible.emit(self._publicacion)
        elif isinstance(resultado, FinRecuperacion) and not cancelada:
            self._publicacion = resultado.resultado
            self._ruta = resultado.ruta
            self._cambiar_estado(EstadoActualizaciones.VERIFICADO)
            if self._abierto():
                self.instalador_recuperado.emit(resultado.ruta)
        elif isinstance(resultado, FinDescarga) and not cancelada:
            self._ruta = resultado.ruta
            self._cambiar_estado(EstadoActualizaciones.VERIFICADO)
            if self._abierto():
                self.descarga_verificada.emit(resultado.ruta)
            if self._abierto() and resultado.advertencia:
                self.error.emit(resultado.advertencia)
            if self._abierto():
                self.mantenimiento_cambiado.emit()
        else:
            self._cambiar_estado(EstadoActualizaciones.DISPONIBLE if self._publicacion else EstadoActualizaciones.REPOSO)
            if not self._abierto():
                return
            if isinstance(resultado, ErrorOperacion) and resultado.codigo != EstadoDescarga.CANCELADA.value:
                self.error.emit(resultado)  # No oculta errores de limpieza aunque se haya cancelado.
            elif cancelada or isinstance(resultado, ErrorOperacion) and resultado.codigo == EstadoDescarga.CANCELADA.value:
                self.descarga_cancelada.emit()

    def finalizar(self, tiempo_ms: int | None = None) -> bool:
        """Cancela y espera al trabajador. Si vence el plazo, NO destruir el controlador.

        El propietario debe invocar este metodo antes de destruir Qt. None espera
        hasta que termine la operacion de red; un plazo permite diferir el cierre.
        """
        if tiempo_ms is not None and tiempo_ms < 0:
            raise ValueError("El plazo no puede ser negativo.")
        if self._estado is EstadoActualizaciones.CERRADO:
            return True
        self._cambiar_estado(EstadoActualizaciones.CERRANDO)
        trabajador = self._trabajador
        if trabajador is not None:
            trabajador.cancelar()
            if not trabajador.esperar(None if tiempo_ms is None else tiempo_ms / 1000):
                return False  # El temporizador sigue comprobando el fin sin mostrar avisos.
        self._temporizador.stop()
        self._trabajador = None
        self._publicacion = None
        self._ruta = None
        self._cambiar_estado(EstadoActualizaciones.CERRADO)
        return True
