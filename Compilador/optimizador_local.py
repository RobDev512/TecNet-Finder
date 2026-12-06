# ============================================================
# Archivo: optimizador_local.py
# Proyecto: TecNet Finder
# Descripción: Optimización local del código intermedio VLSM.
# ============================================================

from collections import Counter  # Importa el contador que registra cuántas referencias apuntan a cada triplo.
from dataclasses import dataclass  # Importa el decorador para definir las estructuras de resultados.
from math import ceil, log2  # Importa el redondeo hacia arriba y el logaritmo en base dos usados por VLSM.

from Motor.compilacion.triplos import (  # Abre la importación de los tipos compartidos del código intermedio.
    ReferenciaTriplo,  # Identifica un operando que referencia el resultado de una instrucción previa.
    ResultadoIntermedio,  # Proporciona la colección que asigna índices a las nuevas operaciones.
    Triplo,  # Proporciona el modelo individual de una instrucción intermedia.
)  # Finaliza la importación de los tres modelos.

@dataclass(frozen=True)  # Declara un registro de transformación cuyos atributos no se reasignan.
class CambioOptimizacion:  # Describe una transformación aplicada por el optimizador.
    codigo: str  # Identifica la regla aplicada, por ejemplo OPT001.
    indices_originales: tuple[int, ...]  # Conserva los índices originales de la secuencia que se combina.
    indice_optimizado: int  # Identifica la instrucción resultante en la nueva numeración.
    hosts: int  # Conserva el número de hosts de la solicitud transformada.
    tamano_bloque: int  # Registra el tamaño de bloque obtenido mediante plegado.

@dataclass  # Genera el constructor del resultado global de la optimización.
class ResultadoOptimizacion:  # Agrupa la representación optimizada y su trazabilidad.
    codigo: ResultadoIntermedio  # Conserva el nuevo código sin modificar la colección original.
    cambios: tuple[CambioOptimizacion, ...]  # Almacena las transformaciones realizadas en orden de aparición.
    correspondencia: dict[int, int]  # Relaciona los índices originales retenidos con sus índices nuevos.
    cantidad_original: int  # Conserva el total de instrucciones antes de optimizar.

    @property  # Expone el número de instrucciones como atributo calculado.
    def cantidad_optimizada(self) -> int:  # Obtiene la cantidad de triplos que permanecen después del plegado.
        return len(self.codigo.triplos)  # Cuenta las instrucciones que contiene la nueva representación.

    @property  # Expone la reducción como atributo calculado.
    def instrucciones_eliminadas(self) -> int:  # Obtiene el número de instrucciones eliminadas por las transformaciones.
        return self.cantidad_original - self.cantidad_optimizada  # Resta la cantidad optimizada a la cantidad original.

class OptimizadorLocal:  # Implementa la optimización local sobre patrones contiguos de triplos.
    def optimizar(self, original: ResultadoIntermedio) -> ResultadoOptimizacion:  # Recibe la representación original y devuelve otra con su trazabilidad.
        triplos = original.triplos  # Obtiene la secuencia original que se recorrerá sin modificarla.
        nuevo = ResultadoIntermedio()  # Crea una colección independiente con numeración consecutiva.
        correspondencia: dict[int, int] = {}  # Inicializa el mapa de índices antiguos a índices nuevos.
        cambios: list[CambioOptimizacion] = []  # Inicializa la lista de transformaciones detectadas.

        # Contar las referencias a cada triplo.
        usos = Counter(  # Construye el contador de usos para evitar eliminar resultados aún necesarios.
            argumento.indice  # Usa como clave el índice referenciado por cada operando.
            for triplo in triplos  # Recorre todas las instrucciones, no solo las candidatas al plegado.
            for argumento in (triplo.argumento1, triplo.argumento2)  # Examina ambos operandos de cada triplo.
            if isinstance(argumento, ReferenciaTriplo)  # Cuenta únicamente referencias, no números o cadenas literales.
        )  # Termina el conteo global de dependencias.

        i = 0  # Inicializa la posición de lectura de la secuencia original.

        while i < len(triplos):  # Recorre el código hasta consumir todos sus triplos.
            secuencia = triplos[i:i + 5]  # Examina como máximo cinco instrucciones consecutivas desde la posición actual.

            if self._es_optimizable(secuencia, usos):  # Verifica el patrón, las referencias, el origen y los usos antes de plegar.
                solicitud = secuencia[-1]  # Recupera la solicitud que consume el resultado de la cadena aritmética.
                hosts = solicitud.argumento1  # Extrae el número constante de hosts de la solicitud.
                tamano = 2 ** ceil(log2(hosts + 2))  # Calcula la menor potencia de dos suficiente para hosts, red y broadcast.

                # Generar el triplo optimizado.
                optimizado = nuevo.agregar(  # Inserta una nueva solicitud con su tamaño ya calculado.
                    "SOLICITUD",  # Conserva el operador que prepara la solicitud VLSM.
                    hosts,  # Mantiene la cantidad original de hosts.
                    tamano,  # Sustituye la referencia aritmética por el tamaño constante obtenido.
                    origen=solicitud.origen  # Preserva la procedencia de la solicitud para el visor y la equivalencia.
                )  # Termina la creación de la solicitud optimizada.

                # Registrar el nuevo indice.
                correspondencia[solicitud.indice] = optimizado.indice  # Relaciona la solicitud original con la única instrucción que la reemplaza.

                # Registrar la optimizacion realizada.
                cambios.append(CambioOptimizacion(  # Añade la evidencia de una transformación para las estadísticas y el visor.
                    "OPT001",  # Identifica el plegado y la propagación de constantes con OPT001.
                    tuple(t.indice for t in secuencia),  # Registra en orden los cinco índices que forman la secuencia original.
                    optimizado.indice,  # Registra el índice que recibió la solicitud optimizada.
                    hosts,  # Conserva los hosts involucrados en esta transformación.
                    tamano,  # Conserva el tamaño de bloque precalculado.
                ))  # Finaliza el registro de la transformación aplicada.

                i += 5  # Avanza cinco posiciones porque toda la secuencia fue consumida.
                continue  # Reinicia el recorrido sin copiar las instrucciones ya plegadas.

            # Conservar las instrucciones no optimizables.
            triplo = triplos[i]  # Recupera la instrucción actual cuando el patrón no puede reemplazarse.

            conservado = nuevo.agregar(  # Inserta una copia lógica de la instrucción en la nueva colección.
                triplo.operador,  # Mantiene el operador de la instrucción original.
                self._remapear(triplo.argumento1, correspondencia),  # Traduce las referencias del primer operando a la nueva numeración.
                self._remapear(triplo.argumento2, correspondencia),  # Traduce las referencias del segundo operando y conserva los literales.
                origen=triplo.origen,  # Mantiene el origen asociado a la instrucción original.
            )  # Finaliza la copia de la instrucción no transformada.

            correspondencia[triplo.indice] = conservado.indice  # Registra el nuevo índice de la instrucción que se conservó.

            i += 1  # Avanza una posición cuando no se aplicó un plegado.

        return ResultadoOptimizacion(  # Construye el resultado final con el código y los datos de comparación.
            nuevo,  # Entrega la representación optimizada creada durante el recorrido.
            tuple(cambios),  # Convierte la lista de cambios en una tupla ordenada.
            correspondencia,  # Entrega la correspondencia necesaria para comprobar valores y procedencias.
            len(triplos)  # Conserva el número total de triplos originales para calcular la reducción.
        )  # Termina la construcción del resultado de optimización.

    def _es_optimizable(  # Declara el método que decide si una ventana de cinco triplos puede plegarse.
        self, secuencia: tuple[Triplo, ...], usos: Counter  # Recibe la secuencia candidata y el contador global de dependencias.
    ) -> bool:  # Devuelve un booleano sin modificar las instrucciones examinadas.
        if len(secuencia) != 5:  # Rechaza ventanas incompletas próximas al final del programa.
            return False  # Indica que no existe una secuencia de cinco instrucciones.

        if tuple(t.operador for t in secuencia) != (  # Contrasta el orden de los operadores con el patrón exacto de OPT001.
            "+", "LOG2", "CEIL", "^", "SOLICITUD"  # Exige suma, logaritmo, techo, potencia y solicitud, en ese orden.
        ):  # Cierra la condición que compara ambas secuencias de operadores.
            return False  # Rechaza cualquier ventana con operadores diferentes.

        suma, logaritmo, redondeo, potencia, solicitud = secuencia  # Descompone la secuencia en sus cinco instrucciones para validar operandos.
        hosts = solicitud.argumento1  # Recupera los hosts cuyo tamaño deberá evaluarse como constante.

        if type(hosts) is not int or not 1 <= hosts <= 16777214:  # Exige un entero real, no bool, dentro del rango soportado por una red /8.
            return False  # Rechaza la solicitud cuando los hosts están fuera del dominio previsto.

        return (  # Evalúa conjuntamente todas las condiciones de seguridad del plegado.
            suma.argumento1 == hosts  # Comprueba que la suma usa la misma cantidad de hosts que la solicitud.
            and suma.argumento2 == 2  # Exige sumar exactamente las dos direcciones reservadas de IPv4.
            and logaritmo.argumento1 == ReferenciaTriplo(suma.indice)  # Verifica que LOG2 consume directamente el resultado de la suma.
            and redondeo.argumento1 == ReferenciaTriplo(logaritmo.indice)  # Verifica que CEIL redondea el resultado del logaritmo.
            and potencia.argumento1 == 2  # Exige que la potencia tenga base dos.
            and potencia.argumento2 == ReferenciaTriplo(redondeo.indice)  # Verifica que el exponente procede del redondeo anterior.
            and solicitud.argumento2 == ReferenciaTriplo(potencia.indice)  # Verifica que SOLICITUD utiliza el resultado de la potencia.
            and all(t.origen == solicitud.origen for t in secuencia)  # Exige que los cinco triplos correspondan a la misma solicitud de origen.
            and all(usos[t.indice] == 1 for t in secuencia[:-1])  # Exige que cada resultado aritmético tenga exactamente un uso, para no romper otras referencias.
        )  # Termina la evaluación conjunta de las condiciones de OPT001.

    def _remapear(self, argumento, correspondencia: dict[int, int]):  # Declara la conversión de un operando a los índices de la nueva colección.
        if isinstance(argumento, ReferenciaTriplo):  # Distingue las referencias a triplos de los operandos literales.
            return ReferenciaTriplo(correspondencia[argumento.indice])  # Busca el índice conservado y construye una nueva referencia válida.
        return argumento  # Devuelve intacto un argumento que no necesita renumerarse.