# ============================================================
# Archivo: preferencias_actualizaciones.py
# Proyecto: TecNet Finder
# Materia: Lenguajes y Autómatas II
#
# Conserva las decisiones de actualización y el último resultado
# de búsqueda en un archivo local independiente. No consulta
# GitHub, no descarga archivos ni autoriza instalaciones.
# ============================================================

from dataclasses import dataclass, replace
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import tempfile
from threading import RLock

from Motor.actualizaciones.modelos import EstadoBusqueda, ResultadoBusqueda, VersionEstable


@dataclass(frozen=True)
class UltimaBusqueda:
    fecha_utc: datetime
    estado: EstadoBusqueda
    version_publicada: VersionEstable | None = None


@dataclass(frozen=True)
class EstadoPreferenciasActualizaciones:
    buscar_al_iniciar: bool = True
    version_omitida: VersionEstable | None = None
    ultima_busqueda: UltimaBusqueda | None = None


def _ruta_datos_locales() -> Path:
    carpeta = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA")
    return Path(carpeta) if carpeta else Path.home() / ".local" / "share"


def _version_opcional(valor) -> VersionEstable | None:
    if valor is None:
        return None
    try:
        return VersionEstable.desde_texto(valor)
    except ValueError:
        return None  # Ignora una versión corrupta sin descartar otras preferencias válidas.


def _fecha_utc(fecha: datetime) -> datetime:
    if not isinstance(fecha, datetime) or fecha.tzinfo is None or fecha.utcoffset() is None:
        raise ValueError("La fecha debe incluir zona horaria.")
    return fecha.astimezone(timezone.utc)


def _leer_ultima_busqueda(datos) -> UltimaBusqueda | None:
    if not isinstance(datos, dict):
        return None
    try:
        fecha = _fecha_utc(datetime.fromisoformat(datos["fecha_utc"]))
        estado = EstadoBusqueda(datos["estado"])
        version = datos.get("version_publicada")
        publicada = VersionEstable.desde_texto(version) if version is not None else None
        return UltimaBusqueda(fecha, estado, publicada)
    except (KeyError, TypeError, ValueError, OverflowError):
        return None  # Un registro incompleto no se presenta como una búsqueda real.


class PreferenciasActualizaciones:
    def __init__(self, ruta_datos_locales: str | Path | None = None):
        base = Path(ruta_datos_locales) if ruta_datos_locales is not None else _ruta_datos_locales()
        self.ruta_directorio = base / "TecNetFinder"
        self.ruta_archivo = self.ruta_directorio / "preferencias_actualizaciones.json"
        self._bloqueo = RLock()  # Serializa lecturas y cambios realizados mediante esta instancia.

    def leer(self) -> EstadoPreferenciasActualizaciones:
        with self._bloqueo:
            try:
                return self._leer_archivo()
            except OSError:
                return EstadoPreferenciasActualizaciones()  # Un fallo de lectura no impide abrir la aplicación.

    def _leer_archivo(self) -> EstadoPreferenciasActualizaciones:
        try:
            datos = json.loads(self.ruta_archivo.read_text(encoding="utf-8"))
        except (FileNotFoundError, ValueError, RecursionError):
            return EstadoPreferenciasActualizaciones()
        if not isinstance(datos, dict):
            return EstadoPreferenciasActualizaciones()
        buscar = datos.get("buscar_al_iniciar", True)
        return EstadoPreferenciasActualizaciones(
            buscar if type(buscar) is bool else True,
            _version_opcional(datos.get("version_omitida")),
            _leer_ultima_busqueda(datos.get("ultima_busqueda")),
        )

    def establecer_busqueda_automatica(self, activada: bool) -> None:
        if type(activada) is not bool:
            raise ValueError("Se requiere un valor booleano.")
        with self._bloqueo:
            self._guardar(replace(self._leer_archivo(), buscar_al_iniciar=activada))

    def omitir_version(self, version: VersionEstable | str) -> None:
        normalizada = VersionEstable.desde_texto(str(version))
        with self._bloqueo:
            self._guardar(replace(self._leer_archivo(), version_omitida=normalizada))

    def quitar_omision(self) -> None:
        with self._bloqueo:
            self._guardar(replace(self._leer_archivo(), version_omitida=None))

    def registrar_busqueda(self, resultado: ResultadoBusqueda, *, fecha: datetime | None = None) -> None:
        momento = _fecha_utc(fecha if fecha is not None else datetime.now(timezone.utc))
        publicada = resultado.release.version if resultado.release else None
        registro = UltimaBusqueda(momento, resultado.estado, publicada)
        with self._bloqueo:
            self._guardar(replace(self._leer_archivo(), ultima_busqueda=registro))

    def debe_buscar(self, *, manual: bool = False) -> bool:
        return manual or self.leer().buscar_al_iniciar  # Una búsqueda explícita no depende de la opción de inicio.

    def debe_notificar(self, resultado: ResultadoBusqueda, *, manual: bool = False) -> bool:
        if not resultado.actualizacion_disponible or resultado.release is None:
            return False
        return manual or resultado.release.version != self.leer().version_omitida  # Solo se omite la versión exacta.

    def _guardar(self, preferencias: EstadoPreferenciasActualizaciones) -> None:
        registro = preferencias.ultima_busqueda
        datos = {
            "buscar_al_iniciar": preferencias.buscar_al_iniciar,
            "version_omitida": str(preferencias.version_omitida) if preferencias.version_omitida else None,
            "ultima_busqueda": {
                "fecha_utc": registro.fecha_utc.isoformat(),
                "estado": registro.estado.value,
                "version_publicada": str(registro.version_publicada) if registro.version_publicada else None,
            } if registro else None,
        }
        self.ruta_directorio.mkdir(parents=True, exist_ok=True)
        temporal = None
        try:
            # Escribe en el mismo directorio y cierra el archivo antes de reemplazarlo en Windows.
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n", dir=self.ruta_directorio, prefix=".actualizaciones-", suffix=".tmp", delete=False) as archivo:
                temporal = Path(archivo.name)
                json.dump(datos, archivo, ensure_ascii=False, indent=2)
                archivo.write("\n")
                archivo.flush()
                os.fsync(archivo.fileno())
            os.replace(temporal, self.ruta_archivo)  # Conserva el archivo previo si falla la escritura temporal.
        finally:
            if temporal is not None:
                temporal.unlink(missing_ok=True)
