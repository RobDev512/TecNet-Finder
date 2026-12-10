"""Trabajo nativo cancelable sin referencias a objetos Qt."""
from dataclasses import dataclass
from functools import partial
from queue import Empty, Queue
from threading import Event, Thread
from time import monotonic
import subprocess

from Motor.compilacion.enlazador_objeto import EnlazadorObjeto
from Motor.compilacion.ejecucion_nativa import ServicioEjecucionNativa
from Motor.compilacion.integracion_ejecucion_nativa import (
    SalidaEjecucionNativa, ejecutar_compilacion,
)


class EjecucionCancelada(RuntimeError):
    """Cancelación solicitada por el usuario."""


def ejecutar_proceso_cancelable(cancelacion, argumentos, *, timeout,
                                capture_output=True, **opciones):
    """Supervisa un proceso directo y lo recoge antes de liberar recursos."""
    if cancelacion.is_set():
        raise EjecucionCancelada()
    if not capture_output:
        raise ValueError("Se requiere capturar la salida del proceso.")
    limite = monotonic() + timeout
    with subprocess.Popen(argumentos, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, **opciones) as proceso:
        try:
            while True:
                if cancelacion.is_set():
                    raise EjecucionCancelada()
                restante = limite - monotonic()
                if restante <= 0:
                    raise subprocess.TimeoutExpired(argumentos, timeout)
                try:
                    salida, error = proceso.communicate(timeout=min(0.1, restante))
                    if cancelacion.is_set():
                        raise EjecucionCancelada()
                    return subprocess.CompletedProcess(argumentos, proceso.returncode,
                                                       salida, error)
                except subprocess.TimeoutExpired:
                    continue
        except BaseException:
            if proceso.poll() is None:
                proceso.kill()
            proceso.communicate()
            raise


@dataclass(frozen=True)
class ResultadoTrabajoNativo:
    salida: SalidaEjecucionNativa | None = None
    error: str | None = None
    cancelado: bool = False


def _ejecutar(compilacion, cancelacion, cola):
    try:
        runner = partial(ejecutar_proceso_cancelable, cancelacion)
        servicio = ServicioEjecucionNativa(
            EnlazadorObjeto(ejecutar_proceso=runner), ejecutar_proceso=runner)
        salida = ejecutar_compilacion(compilacion, servicio)
        resultado = ResultadoTrabajoNativo(salida=salida)
    except EjecucionCancelada:
        resultado = ResultadoTrabajoNativo(cancelado=True)
    except Exception as error:
        resultado = ResultadoTrabajoNativo(error=str(error)[:2000])
    if cancelacion.is_set():
        resultado = ResultadoTrabajoNativo(cancelado=True)
    cola.put(resultado)


class TrabajoEjecucionNativa:
    """Publica una sola respuesta después de limpiar los procesos y archivos."""
    def __init__(self, compilacion):
        self._cancelacion = Event()
        self._cola = Queue(maxsize=1)
        self._hilo = Thread(target=_ejecutar,
                            args=(compilacion, self._cancelacion, self._cola),
                            name="TNF-Nativo", daemon=False)
        self._hilo.start()

    def cancelar(self, *_):
        self._cancelacion.set()

    def consultar(self):
        try:
            return self._cola.get_nowait()
        except Empty:
            return None
