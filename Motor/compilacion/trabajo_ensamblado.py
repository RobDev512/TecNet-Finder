"""Ejecuta NASM fuera del hilo gráfico y entrega un resultado aislado."""  # Documenta la separación entre el proceso NASM y el hilo de la interfaz.
from dataclasses import dataclass  # Importa el decorador para definir la salida del trabajador.
from queue import Empty, Queue  # Importa la cola segura entre hilos y la excepción de cola vacía.
from threading import Thread  # Importa el hilo de Python que ejecutará el servicio sin objetos gráficos.

from Motor.compilacion.codigo_objeto import ResultadoCodigoObjeto  # Importa el tipo que agrupa el resultado completo de NASM.
from Motor.compilacion.modelos import FalloEtapaPosterior  # Importa el modelo de fallo técnico que recibe la interfaz.


@dataclass(frozen=True)  # Define una salida cuyos atributos no se reasignan entre hilos.
class SalidaEnsamblado:  # Representa el resultado exitoso o el fallo del ensamblado diferido.
    objeto: ResultadoCodigoObjeto | None = None  # Conserva el objeto validado si el servicio terminó correctamente.
    fallo: FalloEtapaPosterior | None = None  # Conserva el fallo técnico cuando no pudo generarse el objeto.


def _ensamblar(servicio, texto: str, cola: Queue):  # Define la función ejecutada en el hilo de trabajo con sus entradas aisladas.
    try:  # Protege la ejecución para comunicar también los errores imprevistos del servicio.
        salida = SalidaEnsamblado(objeto=servicio.ensamblar(texto))  # Ensambla el texto en el trabajador y prepara la salida de éxito.
    except Exception as error:  # Captura una excepción ordinaria antes de que se pierda la comunicación del resultado.
        # Incluso los fallos imprevistos se comunican sin bloquear la interfaz.
        salida = SalidaEnsamblado(fallo=FalloEtapaPosterior("ensamblado", str(error)))  # Envuelve el mensaje de error como fallo de la etapa de ensamblado.
    cola.put(salida)  # Publica una única salida en la cola para que pueda consultarla la interfaz.


class TrabajoEnsamblado:  # Encapsula un trabajo de ensamblado independiente y su canal de resultados.
    def __init__(self, servicio, texto: str):  # Recibe el servicio y la fuente que se ejecutarán fuera del hilo principal.
        self._cola = Queue(maxsize=1)  # Crea una cola de capacidad uno porque cada trabajo genera un único resultado.
        # No daemon: se permite terminar la limpieza de archivos temporales
        # del servicio, cuyo subprocess.run tiene un timeout de 30 segundos.
        self._hilo = Thread(target=_ensamblar, args=(servicio, texto, self._cola),  # Construye un hilo con la función, el servicio, la fuente y la cola de comunicación.
                            name="TNF-NASM", daemon=False)  # Asigna un nombre al hilo y permite que finalice su limpieza antes de cerrar el proceso.
        self._hilo.start()  # Inicia el trabajo sin esperar de forma síncrona al resultado de NASM.

    def consultar(self) -> SalidaEnsamblado | None:  # Consulta la salida de ensamblado sin bloquear el hilo de la ventana.
        try:  # Protege la consulta de una cola que puede permanecer vacía.
            return self._cola.get_nowait()  # Recupera el resultado inmediatamente si el trabajador ya lo publicó.
        except Empty:  # Atiende el caso en que NASM todavía no haya terminado.
            return None  # Devuelve None para que la interfaz pueda volver a consultar posteriormente.
