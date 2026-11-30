# ============================================================
# Archivo: descargador_instalador.py
# Proyecto: TecNet Finder
# Materia: Lenguajes y Autómatas II
#
# Descarga el instalador oficial en un directorio privado y
# verifica su tamaño y SHA-256 antes de publicar el archivo.
# No ejecuta instaladores ni solicita permisos elevados.
# ============================================================

from enum import Enum
import hashlib
import hmac
import http.client
import os
from pathlib import Path
import re
import shutil
import tempfile
import urllib.error
import urllib.request
from urllib.parse import urlsplit

from Motor.actualizaciones.detector_actualizaciones import URL_REPOSITORIO
from Motor.actualizaciones.modelos import ResultadoBusqueda, VersionEstable

TAMANO_BLOQUE = 128 * 1024  # Limita el consumo de memoria durante la descarga.
TAMANO_MAXIMO = 2 * 1024 ** 3  # Límite preventivo de 2 GiB para un instalador.
TIEMPO_ESPERA = 15.0  # Tiempo de espera de cada operación de red.
HOSTS_PERMITIDOS = frozenset({"github.com", "release-assets.githubusercontent.com", "objects.githubusercontent.com", "github-releases.githubusercontent.com"})


class EstadoDescarga(str, Enum):
    METADATOS_INVALIDOS = "metadatos_invalidos"
    CANCELADA = "cancelada"
    ERROR_RED = "error_red"
    ERROR_ARCHIVO = "error_archivo"
    TAMANO_INCORRECTO = "tamano_incorrecto"
    HASH_INCORRECTO = "hash_incorrecto"
    ORIGEN_NO_PERMITIDO = "origen_no_permitido"


class ErrorDescarga(Exception):
    def __init__(self, estado: EstadoDescarga):
        self.estado = estado  # Permite traducir el error en la futura interfaz.
        super().__init__(estado.value)


def _url_permitida(url: str) -> bool:
    try:
        partes = urlsplit(url)
        return (partes.scheme == "https" and partes.hostname in HOSTS_PERMITIDOS
                and partes.username is None and partes.password is None
                and partes.port in (None, 443) and not partes.fragment)
    except (ValueError, TypeError):
        return False


class _RedireccionSegura(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not _url_permitida(newurl):
            raise ErrorDescarga(EstadoDescarga.ORIGEN_NO_PERMITIDO)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _abrir_descarga(solicitud, *, timeout):
    return urllib.request.build_opener(_RedireccionSegura()).open(solicitud, timeout=timeout)


def _directorio_predeterminado() -> Path:
    base = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA")
    return (Path(base) if base else Path.home() / ".local" / "share") / "TecNetFinder" / "actualizaciones"


def _validar_instalador(resultado: ResultadoBusqueda):
    release = resultado.release
    if not resultado.actualizacion_disponible or release is None or release.version <= resultado.version_instalada:
        raise ErrorDescarga(EstadoDescarga.METADATOS_INVALIDOS)
    instalador = release.instalador
    try:
        etiqueta_valida = VersionEstable.desde_texto(release.etiqueta) == release.version
    except ValueError:
        etiqueta_valida = False
    nombre = f"TecNet.Finder.{release.version}.Setup.exe"
    url = f"{URL_REPOSITORIO}/releases/download/{release.etiqueta}/{nombre}"
    if (not etiqueta_valida or instalador is None or instalador.nombre != nombre
            or instalador.url != url or type(instalador.tamano) is not int
            or not 0 < instalador.tamano <= TAMANO_MAXIMO
            or not isinstance(instalador.sha256, str)
            or re.fullmatch(r"[a-fA-F0-9]{64}", instalador.sha256) is None):
        raise ErrorDescarga(EstadoDescarga.METADATOS_INVALIDOS)
    return instalador


class DescargadorInstalador:
    def __init__(self, directorio: str | Path | None = None, *, abrir=None):
        self.directorio = Path(directorio) if directorio is not None else _directorio_predeterminado()
        self._abrir = abrir if abrir is not None else _abrir_descarga

    def descargar(self, resultado: ResultadoBusqueda, *, progreso=None, cancelar=None) -> Path:
        """Devuelve la ruta verificada. Los callbacks reciben bytes o consultan cancelación."""
        instalador = _validar_instalador(resultado)  # Revalida todos los metadatos antes de tocar el disco.

        def comprobar_cancelacion():
            if cancelar is not None and cancelar():
                raise ErrorDescarga(EstadoDescarga.CANCELADA)

        comprobar_cancelacion()
        try:
            self.directorio.mkdir(parents=True, exist_ok=True)
            carpeta = Path(tempfile.mkdtemp(prefix="descarga-", dir=self.directorio))  # No sustituye descargas anteriores.
        except OSError as error:
            raise ErrorDescarga(EstadoDescarga.ERROR_ARCHIVO) from error

        parcial = carpeta / "instalador.part"
        destino = carpeta / instalador.nombre
        completada = False
        try:
            solicitud = urllib.request.Request(instalador.url, headers={"User-Agent": "TecNet-Finder", "Accept-Encoding": "identity"})
            total = 0
            digest = hashlib.sha256()
            if progreso is not None:
                progreso(0, instalador.tamano)
            comprobar_cancelacion()
            try:
                respuesta = self._abrir(solicitud, timeout=TIEMPO_ESPERA)
            except (OSError, http.client.HTTPException) as error:
                if isinstance(error, urllib.error.HTTPError):
                    error.close()
                raise ErrorDescarga(EstadoDescarga.ERROR_RED) from error

            with respuesta:
                if not _url_permitida(respuesta.geturl()):
                    raise ErrorDescarga(EstadoDescarga.ORIGEN_NO_PERMITIDO)
                if respuesta.getcode() != 200:
                    raise ErrorDescarga(EstadoDescarga.ERROR_RED)
                longitud = respuesta.headers.get("Content-Length")
                if longitud is not None and (not longitud.isascii() or not longitud.isdecimal() or longitud.lstrip("0") != str(instalador.tamano)):
                    raise ErrorDescarga(EstadoDescarga.TAMANO_INCORRECTO)
                try:
                    with parcial.open("xb") as archivo:
                        while True:
                            comprobar_cancelacion()
                            try:
                                bloque = respuesta.read(TAMANO_BLOQUE)
                            except (OSError, http.client.HTTPException) as error:
                                raise ErrorDescarga(EstadoDescarga.ERROR_RED) from error
                            if not bloque:
                                break
                            total += len(bloque)
                            if total > instalador.tamano:
                                raise ErrorDescarga(EstadoDescarga.TAMANO_INCORRECTO)
                            archivo.write(bloque)
                            digest.update(bloque)
                            if progreso is not None:
                                progreso(total, instalador.tamano)
                        archivo.flush()
                        os.fsync(archivo.fileno())
                except OSError as error:
                    raise ErrorDescarga(EstadoDescarga.ERROR_ARCHIVO) from error

            comprobar_cancelacion()
            if total != instalador.tamano:
                raise ErrorDescarga(EstadoDescarga.TAMANO_INCORRECTO)
            if not hmac.compare_digest(digest.hexdigest(), instalador.sha256.lower()):
                raise ErrorDescarga(EstadoDescarga.HASH_INCORRECTO)
            try:
                parcial.replace(destino)  # Solo presenta un EXE después de verificar la descarga completa.
            except OSError as error:
                raise ErrorDescarga(EstadoDescarga.ERROR_ARCHIVO) from error
            completada = True
            return destino
        finally:
            if not completada:
                try:
                    shutil.rmtree(carpeta)  # Elimina únicamente la carpeta creada para esta descarga.
                except OSError as error:
                    raise ErrorDescarga(EstadoDescarga.ERROR_ARCHIVO) from error  # No oculta los fallos de limpieza.
