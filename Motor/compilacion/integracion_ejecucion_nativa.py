"""Ejecuta el objeto de una compilación y comprueba sus resultados y procedencia."""

from dataclasses import dataclass
from ipaddress import IPv4Network
from pathlib import Path

from Motor.compilacion.ejecucion_nativa import (
    ErrorEjecucionNativa, ServicioEjecucionNativa,
)
from Motor.compilacion.interprete_triplos import AsignacionVLSM
from Motor.compilacion.modelos import ResultadoCompilacion, SubredVLSM
from Motor.compilacion.modelos_ejecucion import (
    RegistroNativo, ResultadoEjecucionNativa,
)
from Motor.exportacion.exportador_resultados import ENCABEZADOS_VLSM


@dataclass(frozen=True)
class ReferenciaNativa:
    """Identifica una asignación esperada sin utilizarla como salida."""
    nombre_red: str
    ip_base: str
    linea_origen: int
    indice_bloque: int
    indice_host: int
    valores: tuple[int, int, int, int]


@dataclass(frozen=True)
class FilaEjecucionNativa:
    """Combina el registro real con sus metadatos de procedencia."""
    registro: RegistroNativo
    nombre_red: str
    ip_base: str
    linea_origen: int
    indice_bloque: int
    indice_host: int

    def como_subred(self) -> SubredVLSM:
        r = self.registro
        return SubredVLSM(
            hosts_solicitados=r.hosts,
            hosts_disponibles=r.hosts_disponibles,
            direccion_de_red=r.direccion_red,
            nueva_mascara=r.cidr,
            mascara_decimal=r.mascara,
            primera_ip_utilizable=r.primera_ip,
            ultima_ip_utilizable=r.ultima_ip,
            direccion_de_broadcast=r.direccion_broadcast,
            ip_base=self.ip_base,
            nombre_red=self.nombre_red,
        )

    def columnas(self) -> tuple[str, ...]:
        r = self.registro
        return (self.nombre_red, str(r.hosts), str(r.hosts_disponibles),
                r.direccion_red, r.cidr, r.mascara, r.primera_ip,
                r.ultima_ip, r.direccion_broadcast)


@dataclass(frozen=True)
class SalidaEjecucionNativa:
    """Salida publicada únicamente después de verificar la equivalencia."""
    resultado: ResultadoEjecucionNativa
    filas: tuple[FilaEjecucionNativa, ...]
    parcial: bool

    def __post_init__(self):
        if (not self.resultado.exitoso
                or tuple(f.registro for f in self.filas) != self.resultado.registros):
            raise ValueError("Salida nativa inconsistente.")

    @property
    def equivalente(self) -> bool:
        return True  # El servicio no construye esta salida si hay diferencias.


def obtener_referencias(compilacion: ResultadoCompilacion) -> tuple[ReferenciaNativa, ...]:
    """Recupera las asignaciones originales en orden y verifica su origen."""
    if (not isinstance(compilacion, ResultadoCompilacion)
            or compilacion.codigo_objeto is None
            or compilacion.ensamblado_pendiente
            or compilacion.fallo_etapa_posterior is not None
            or compilacion.diagnosticos_generales
            or compilacion.resultado_semantico is None
            or compilacion.codigo_intermedio is None
            or compilacion.ejecucion_intermedia is None
            or compilacion.optimizacion is None
            or compilacion.codigo_objeto.ensamblador != compilacion.ensamblador):
        raise ErrorEjecucionNativa("OBJETO_NO_DISPONIBLE",
                                   "Se necesita una compilación con objeto completo.")

    bloques = compilacion.bloques_validos
    referencias = []
    vistos = set()
    try:
        for triplo in compilacion.codigo_intermedio.triplos:
            if triplo.operador != "ASIGNAR_VLSM":
                continue
            origen = triplo.origen
            asignacion = compilacion.ejecucion_intermedia.valores[triplo.indice]
            if (origen is None or origen.indice_host is None
                    or not isinstance(asignacion, AsignacionVLSM)
                    or not 0 <= origen.indice_bloque < len(bloques)):
                raise ValueError("Asignación sin origen válido.")
            bloque = bloques[origen.indice_bloque]
            clave = (origen.indice_bloque, origen.indice_host)
            if (clave in vistos
                    or not 0 <= origen.indice_host < len(bloque.cantidades_hosts)
                    or origen.linea_origen != bloque.linea_origen
                    or asignacion.hosts != bloque.cantidades_hosts[origen.indice_host]
                    or asignacion.cursor_siguiente.red_base != IPv4Network(
                        f"{bloque.direccion_ip}{bloque.mascara_subred}", strict=True)):
                raise ValueError("Procedencia de asignación inconsistente.")
            vistos.add(clave)
            subred = asignacion.subred
            referencias.append(ReferenciaNativa(
                bloque.nombre or bloque.direccion_ip, bloque.direccion_ip,
                origen.linea_origen, origen.indice_bloque, origen.indice_host,
                (int(subred.network_address), int(subred.broadcast_address),
                 subred.prefixlen, asignacion.hosts),
            ))
        # Verificar que la optimización conserva el orden de las asignaciones.
        origenes_opt = [
            (t.origen.indice_bloque, t.origen.indice_host)
            for t in compilacion.optimizacion.codigo.triplos
            if t.operador == "ASIGNAR_VLSM"
        ]
        if (not referencias
                or len(vistos) != sum(len(b.cantidades_hosts) for b in bloques)
                or origenes_opt != [(r.indice_bloque, r.indice_host)
                                   for r in referencias]):
            raise ValueError("Correspondencia de asignaciones incompleta.")
    except (ValueError, AttributeError, KeyError, IndexError, TypeError) as exc:
        raise ErrorEjecucionNativa("PROCEDENCIA_INVALIDA", str(exc)) from exc
    return tuple(referencias)


def ejecutar_compilacion(
    compilacion: ResultadoCompilacion,
    servicio: ServicioEjecucionNativa | None = None,
) -> SalidaEjecucionNativa:
    """Ejecuta el objeto ya ensamblado, nunca recompila ni reensambla."""
    referencias = obtener_referencias(compilacion)
    servicio = servicio if servicio is not None else ServicioEjecucionNativa()
    resultado = servicio.ejecutar(compilacion.codigo_objeto, len(referencias))
    if not resultado.exitoso:
        raise ErrorEjecucionNativa(
            resultado.error_nativo or "ERROR_NATIVO", f"Retorno: {resultado.retorno}")
    if (resultado.capacidad != len(referencias)
            or resultado.retorno != len(referencias)
            or len(resultado.registros) != len(referencias)):
        raise ErrorEjecucionNativa("DIFERENCIA_VLSM", "Cantidad de asignaciones distinta.")
    filas = []
    for indice, (registro, referencia) in enumerate(zip(resultado.registros, referencias), 1):
        if registro.como_tupla() != referencia.valores:
            raise ErrorEjecucionNativa("DIFERENCIA_VLSM",
                                       f"El registro nativo {indice} no coincide con los triplos.")
        # Los cuatro valores numéricos proceden exclusivamente del registro nativo.
        filas.append(FilaEjecucionNativa(
            registro, referencia.nombre_red, referencia.ip_base,
            referencia.linea_origen, referencia.indice_bloque, referencia.indice_host))
    return SalidaEjecucionNativa(resultado, tuple(filas), compilacion.tiene_errores)


def generar_texto_ejecucion(salida: SalidaEjecucionNativa) -> str:
    """Genera únicamente el reporte de ejecución, sin repetir los análisis."""
    lineas = [
        "TECNET FINDER - EJECUCIÓN NATIVA VLSM",
        f"Subredes generadas: {len(salida.filas)}",
        f"Retorno: {salida.resultado.retorno}",
        f"Bytes de resultados: {salida.resultado.bytes_resultados}",
        "Equivalencia con triplos: correcta",
        "Alcance: bloques válidos (entrada parcial)" if salida.parcial
        else "Alcance: compilación completa",
        "",
        " | ".join(ENCABEZADOS_VLSM),
    ]
    lineas.extend(" | ".join(fila.columnas()) for fila in salida.filas)
    return "\n".join(lineas) + "\n"


def exportar_ejecucion_txt(salida: SalidaEjecucionNativa, ruta: str | Path) -> Path:
    """Guarda exclusivamente los resultados de ejecución verificados."""
    ruta = Path(ruta)
    ruta.write_text(generar_texto_ejecucion(salida), encoding="utf-8")
    return ruta
