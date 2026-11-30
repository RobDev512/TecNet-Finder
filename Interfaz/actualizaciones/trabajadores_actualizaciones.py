# ============================================================
# Proyecto: TecNet Finder
# Ejecuta operaciones bloqueantes sin acceder a objetos Qt.
# ============================================================
from dataclasses import dataclass
from pathlib import Path
from threading import Event, Lock, Thread
from typing import Callable

from Motor.actualizaciones.descargador_instalador import ErrorDescarga, EstadoDescarga
from Motor.actualizaciones.modelos import ResultadoBusqueda, EstadoBusqueda
from Motor.actualizaciones.ejecutor_instalador import EjecutorInstalador, ErrorInstalacion


@dataclass(frozen=True)
class ErrorOperacion:
    operacion: str
    codigo: str


@dataclass(frozen=True)
class FinBusqueda:
    resultado: ResultadoBusqueda | None = None
    notificar: bool = False
    advertencia: ErrorOperacion | None = None


@dataclass(frozen=True)
class FinDescarga:
    ruta: Path
    advertencia: ErrorOperacion | None = None


@dataclass(frozen=True)
class FinRecuperacion:
    resultado: ResultadoBusqueda
    ruta: Path


class TrabajadorActualizaciones:
    """Hilo de un solo uso. Solo intercambia datos Python y nunca widgets."""

    def __init__(self, operacion: str, ejecutar: Callable):
        self.operacion = operacion
        self._ejecutar = ejecutar
        self._cancelacion = Event()
        self._bloqueo = Lock()
        self._progreso = None
        self._resultado = None
        # No es daemon: una descarga no debe abandonarse durante la escritura.
        self._hilo = Thread(target=self._ejecutar_protegido, name=f"TNF-{operacion}", daemon=False)

    def iniciar(self) -> None:
        self._hilo.start()

    def cancelar(self) -> None:
        self._cancelacion.set()  # No depende de un bucle de eventos en el hilo ocupado.

    def activo(self) -> bool:
        return self._hilo.is_alive()

    def esperar(self, segundos: float | None = None) -> bool:
        self._hilo.join(segundos)
        return not self._hilo.is_alive()

    def tomar_progreso(self) -> tuple[int, int] | None:
        # Conserva solo la muestra mas reciente, sin acumular una cola ilimitada.
        with self._bloqueo:
            progreso, self._progreso = self._progreso, None
            return progreso

    def resultado(self) -> FinBusqueda | FinDescarga | FinRecuperacion | ErrorOperacion:
        if self.activo() or self._resultado is None:
            raise RuntimeError("La operación todavía no ha terminado.")
        return self._resultado

    def _registrar_progreso(self, recibidos: int, total: int) -> None:
        with self._bloqueo:
            self._progreso = (recibidos, total)

    def _ejecutar_protegido(self) -> None:
        try:
            self._resultado = self._ejecutar(self._cancelacion, self._registrar_progreso)
        except ErrorDescarga as error:
            self._resultado = ErrorOperacion(self.operacion, error.estado.value)
        except Exception:
            # No presenta rutas, credenciales ni trazas de red en la interfaz.
            self._resultado = ErrorOperacion(self.operacion, "error_inesperado")
        finally:
            # Libera las referencias de la tarea incluso si esta falla.
            self._ejecutar = None
            if self._resultado is None:
                self._resultado = ErrorOperacion(self.operacion, "error_inesperado")


def crear_trabajador_busqueda(detector, preferencias, *, manual: bool) -> TrabajadorActualizaciones:
    def ejecutar(cancelacion, _progreso):
        if cancelacion.is_set() or not preferencias.debe_buscar(manual=manual):
            return FinBusqueda()
        resultado = detector.buscar()
        if cancelacion.is_set():
            return FinBusqueda()  # El detector no ofrece cancelacion de una lectura en curso.
        advertencia = None
        try:
            preferencias.registrar_busqueda(resultado)
        except OSError:
            # Una escritura fallida no invalida los metadatos recibidos de GitHub.
            advertencia = ErrorOperacion("preferencias", "error_archivo")
        return FinBusqueda(resultado, preferencias.debe_notificar(resultado, manual=manual), advertencia)

    return TrabajadorActualizaciones("busqueda", ejecutar)


def crear_trabajador_descarga(descargador, resultado: ResultadoBusqueda, registro=None) -> TrabajadorActualizaciones:
    def ejecutar(cancelacion, progreso):
        if cancelacion.is_set():
            raise ErrorDescarga(EstadoDescarga.CANCELADA)
        ruta = descargador.descargar(resultado, progreso=progreso, cancelar=cancelacion.is_set)
        # Si el archivo ya supero la verificacion, se conserva aunque llegue una
        # cancelacion tardia. El controlador no autorizara su instalacion.
        advertencia = None
        if registro is not None and not cancelacion.is_set():
            try:
                registro.guardar(resultado, ruta)
            except (OSError, ValueError, ErrorInstalacion):
                # Un fallo al registrar no invalida la descarga ya verificada.
                advertencia = ErrorOperacion("registro", "error_archivo")
        return FinDescarga(ruta, advertencia)

    return TrabajadorActualizaciones("descarga", ejecutar)


def crear_trabajador_recuperacion(detector, registro) -> TrabajadorActualizaciones:
    def ejecutar(cancelacion, _progreso):
        pendiente = registro.leer()
        if pendiente is None:
            return ErrorOperacion("recuperacion", "sin_pendiente")
        if cancelacion.is_set():
            return ErrorOperacion("recuperacion", "cancelada")
        # El JSON local es únicamente una referencia; la fuente de integridad es GitHub.
        resultado = detector.buscar()
        if cancelacion.is_set():
            return ErrorOperacion("recuperacion", "cancelada")
        if resultado.estado in (EstadoBusqueda.ERROR_CONEXION, EstadoBusqueda.ERROR_SERVICIO, EstadoBusqueda.RESPUESTA_INVALIDA):
            return ErrorOperacion("recuperacion", resultado.estado.value)
        if not resultado.actualizacion_disponible or resultado.release is None or resultado.release.version != pendiente.version:
            return ErrorOperacion("recuperacion", "version_no_vigente")
        try:
            ruta = EjecutorInstalador(registro.directorio).verificar(resultado, registro.ruta(pendiente))
        except ErrorInstalacion as error:
            return ErrorOperacion("recuperacion", error.estado.value)
        if cancelacion.is_set():
            return ErrorOperacion("recuperacion", "cancelada")
        return FinRecuperacion(resultado, ruta)

    return TrabajadorActualizaciones("recuperacion", ejecutar)
