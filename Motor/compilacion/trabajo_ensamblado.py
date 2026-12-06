"""Ejecuta NASM fuera del hilo gráfico y entrega un resultado aislado."""
from dataclasses import dataclass
from queue import Empty, Queue
from threading import Thread

from Motor.compilacion.codigo_objeto import ResultadoCodigoObjeto
from Motor.compilacion.modelos import FalloEtapaPosterior


@dataclass(frozen=True)
class SalidaEnsamblado:
    objeto: ResultadoCodigoObjeto | None = None
    fallo: FalloEtapaPosterior | None = None


def _ensamblar(servicio, texto: str, cola: Queue):
    try:
        salida = SalidaEnsamblado(objeto=servicio.ensamblar(texto))
    except Exception as error:
        # Incluso los fallos imprevistos se comunican sin bloquear la interfaz.
        salida = SalidaEnsamblado(fallo=FalloEtapaPosterior("ensamblado", str(error)))
    cola.put(salida)


class TrabajoEnsamblado:
    def __init__(self, servicio, texto: str):
        self._cola = Queue(maxsize=1)
        # No daemon: se permite terminar la limpieza de archivos temporales
        # del servicio, cuyo subprocess.run tiene un timeout de 30 segundos.
        self._hilo = Thread(target=_ensamblar, args=(servicio, texto, self._cola),
                            name="TNF-NASM", daemon=False)
        self._hilo.start()

    def consultar(self) -> SalidaEnsamblado | None:
        try:
            return self._cola.get_nowait()
        except Empty:
            return None
