# ============================================================
# Archivo: modelos.py
# Proyecto: TecNet Finder
#
# Representaciones independientes de la interfaz para consultar
# versiones publicadas y describir sus instaladores oficiales.
# ============================================================

from dataclasses import dataclass
from enum import Enum
import re


@dataclass(frozen=True, order=True)
class VersionEstable:
    mayor: int
    menor: int
    parche: int

    @classmethod
    def desde_texto(cls, texto: str) -> "VersionEstable":
        if not isinstance(texto, str):
            raise ValueError("La versión debe ser una cadena.")
        coincidencia = re.fullmatch(r"v?(0|[1-9][0-9]{0,8})\.(0|[1-9][0-9]{0,8})\.(0|[1-9][0-9]{0,8})", texto)
        if coincidencia is None:
            raise ValueError("Se requiere una versión estable con tres componentes numéricos.")
        return cls(*(int(valor) for valor in coincidencia.groups()))  # Compara componentes numéricos, nunca texto.

    def __str__(self) -> str:
        return f"{self.mayor}.{self.menor}.{self.parche}"


class EstadoBusqueda(str, Enum):
    ACTUALIZACION_DISPONIBLE = "actualizacion_disponible"
    SIN_ACTUALIZACION = "sin_actualizacion"
    SIN_RELEASE_ESTABLE = "sin_release_estable"
    ERROR_CONEXION = "error_conexion"
    ERROR_SERVICIO = "error_servicio"
    RESPUESTA_INVALIDA = "respuesta_invalida"


@dataclass(frozen=True)
class InstaladorPublicado:
    nombre: str
    url: str
    tamano: int
    sha256: str | None


@dataclass(frozen=True)
class ReleaseEstable:
    version: VersionEstable
    etiqueta: str
    titulo: str
    novedades: str
    url: str
    instalador: InstaladorPublicado | None


@dataclass(frozen=True)
class ResultadoBusqueda:
    estado: EstadoBusqueda
    version_instalada: VersionEstable
    release: ReleaseEstable | None = None
    codigo_http: int | None = None

    @property
    def actualizacion_disponible(self) -> bool:
        return self.estado is EstadoBusqueda.ACTUALIZACION_DISPONIBLE

    @property
    def instalador_verificable(self) -> bool:
        instalador = self.release.instalador if self.release else None
        return bool(self.actualizacion_disponible and instalador and instalador.sha256)
