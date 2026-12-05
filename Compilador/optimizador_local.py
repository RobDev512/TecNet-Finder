# ============================================================
# Archivo: optimizador_local.py
# Proyecto: TecNet Finder
# Descripción: Optimización local del código intermedio VLSM.
# ============================================================

from collections import Counter
from dataclasses import dataclass
from math import ceil, log2

from Motor.compilacion.triplos import (
    ReferenciaTriplo,
    ResultadoIntermedio,
    Triplo,
)

@dataclass(frozen=True)
class CambioOptimizacion:
    codigo: str
    indices_originales: tuple[int, ...]
    indice_optimizado: int
    hosts: int
    tamano_bloque: int

@dataclass
class ResultadoOptimizacion:
    codigo: ResultadoIntermedio
    cambios: tuple[CambioOptimizacion, ...]
    correspondencia: dict[int, int]
    cantidad_original: int

    @property
    def cantidad_optimizada(self) -> int:
        return len(self.codigo.triplos)

    @property
    def instrucciones_eliminadas(self) -> int:
        return self.cantidad_original - self.cantidad_optimizada

class OptimizadorLocal:
    def optimizar(self, original: ResultadoIntermedio) -> ResultadoOptimizacion:
        triplos = original.triplos
        nuevo = ResultadoIntermedio()
        correspondencia: dict[int, int] = {}
        cambios: list[CambioOptimizacion] = []

        # Contar las referencias a cada triplo.
        usos = Counter(
            argumento.indice
            for triplo in triplos
            for argumento in (triplo.argumento1, triplo.argumento2)
            if isinstance(argumento, ReferenciaTriplo)
        )

        i = 0

        while i < len(triplos):
            secuencia = triplos[i:i + 5]

            if self._es_optimizable(secuencia, usos):
                solicitud = secuencia[-1]
                hosts = solicitud.argumento1
                tamano = 2 ** ceil(log2(hosts + 2))

                # Generar el triplo optimizado.
                optimizado = nuevo.agregar(
                    "SOLICITUD",
                    hosts,
                    tamano,
                    origen=solicitud.origen
                )

                # Registrar el nuevo indice.
                correspondencia[solicitud.indice] = optimizado.indice

                # Registrar la optimizacion realizada.
                cambios.append(CambioOptimizacion(
                    "OPT001",
                    tuple(t.indice for t in secuencia),
                    optimizado.indice,
                    hosts,
                    tamano,
                ))

                i += 5
                continue

            # Conservar las instrucciones no optimizables.
            triplo = triplos[i]

            conservado = nuevo.agregar(
                triplo.operador,
                self._remapear(triplo.argumento1, correspondencia),
                self._remapear(triplo.argumento2, correspondencia),
                origen=triplo.origen,
            )

            correspondencia[triplo.indice] = conservado.indice

            i += 1

        return ResultadoOptimizacion(
            nuevo,
            tuple(cambios),
            correspondencia,
            len(triplos)
        )
    
    def _es_optimizable(
        self, secuencia: tuple[Triplo, ...], usos: Counter
    ) -> bool:
        if len(secuencia) != 5:
            return False

        if tuple(t.operador for t in secuencia) != (
            "+", "LOG2", "CEIL", "^", "SOLICITUD"
        ):
            return False

        suma, logaritmo, redondeo, potencia, solicitud = secuencia
        hosts = solicitud.argumento1

        if type(hosts) is not int or not 1 <= hosts <= 16777214:
            return False

        return (
            suma.argumento1 == hosts
            and suma.argumento2 == 2
            and logaritmo.argumento1 == ReferenciaTriplo(suma.indice)
            and redondeo.argumento1 == ReferenciaTriplo(logaritmo.indice)
            and potencia.argumento1 == 2
            and potencia.argumento2 == ReferenciaTriplo(redondeo.indice)
            and solicitud.argumento2 == ReferenciaTriplo(potencia.indice)
            and all(t.origen == solicitud.origen for t in secuencia)
            and all(usos[t.indice] == 1 for t in secuencia[:-1])
        )

    def _remapear(self, argumento, correspondencia: dict[int, int]):
        if isinstance(argumento, ReferenciaTriplo):
            return ReferenciaTriplo(correspondencia[argumento.indice])
        return argumento