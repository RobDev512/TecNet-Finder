# ============================================================
# Proyecto: TecNet Finder
# Revalida y ejecuta el instalador tras autorización explícita.
# No administra ventanas ni decide cuándo cerrar la aplicación.
# ============================================================
from enum import Enum
import hashlib
import hmac
import os
from pathlib import Path
import stat
import subprocess
import sys

from Motor.actualizaciones.descargador_instalador import (
    ErrorDescarga, TAMANO_BLOQUE, _directorio_predeterminado, _validar_instalador,
)


class EstadoInstalacion(str, Enum):
    NO_AUTORIZADA = 'no_autorizada'
    METADATOS_INVALIDOS = 'metadatos_invalidos'
    RUTA_INVALIDA = 'ruta_invalida'
    ERROR_ARCHIVO = 'error_archivo'
    TAMANO_INCORRECTO = 'tamano_incorrecto'
    HASH_INCORRECTO = 'hash_incorrecto'
    PLATAFORMA_NO_COMPATIBLE = 'plataforma_no_compatible'
    ERROR_EJECUCION = 'error_ejecucion'


class ErrorInstalacion(Exception):
    def __init__(self, estado):
        self.estado = estado
        super().__init__(estado.value)


def _es_reparse(info):
    return stat.S_ISLNK(info.st_mode) or bool(getattr(info, 'st_file_attributes', 0) & 0x400)


def _abrir_para_verificar(ruta):
    # En Windows impide escrituras y eliminación del archivo mientras se verifica
    # y se solicita su ejecución. No es una defensa contra un administrador.
    if sys.platform != 'win32':
        return ruta.open('rb')
    import ctypes
    from ctypes import wintypes
    import msvcrt
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    abrir = kernel.CreateFileW
    abrir.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                      ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    abrir.restype = wintypes.HANDLE
    cerrar = kernel.CloseHandle
    cerrar.argtypes = [wintypes.HANDLE]
    cerrar.restype = wintypes.BOOL
    # GENERIC_READ, FILE_SHARE_READ, OPEN_EXISTING, FILE_FLAG_OPEN_REPARSE_POINT.
    manejador = abrir(str(ruta), 0x80000000, 1, None, 3, 0x00200000, None)
    if manejador == ctypes.c_void_p(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        descriptor = msvcrt.open_osfhandle(manejador, os.O_RDONLY | os.O_BINARY)
    except BaseException:
        cerrar(manejador)
        raise
    try:
        return os.fdopen(descriptor, 'rb')
    except BaseException:
        os.close(descriptor)
        raise


def _lanzar(ruta):
    if sys.platform != 'win32':
        raise ErrorInstalacion(EstadoInstalacion.PLATAFORMA_NO_COMPATIBLE)
    # Instalación interactiva normal: sin shell, elevación ni argumentos silenciosos.
    return subprocess.Popen([str(ruta)], cwd=str(ruta.parent), shell=False, close_fds=True)


class EjecutorInstalador:
    def __init__(self, directorio=None):
        self.directorio = Path(directorio) if directorio is not None else _directorio_predeterminado()

    def _datos(self, resultado, ruta):
        try:
            instalador = _validar_instalador(resultado)
        except ErrorDescarga as error:
            raise ErrorInstalacion(EstadoInstalacion.METADATOS_INVALIDOS) from error
        try:
            ruta = Path(ruta).absolute()
            raiz = self.directorio.resolve(strict=True)
            if (ruta.name != instalador.nombre or not ruta.parent.name.startswith('descarga-')
                    or ruta.parent.parent.resolve(strict=True) != raiz):
                raise ErrorInstalacion(EstadoInstalacion.RUTA_INVALIDA)
            # No aceptar enlaces ni puntos de reanálisis en el directorio de descarga o archivo.
            carpeta = ruta.parent.lstat()
            info = ruta.lstat()
            if (_es_reparse(carpeta) or not stat.S_ISDIR(carpeta.st_mode)
                    or _es_reparse(info) or not stat.S_ISREG(info.st_mode)
                    or ruta.resolve(strict=True) != raiz / ruta.parent.name / instalador.nombre):
                raise ErrorInstalacion(EstadoInstalacion.RUTA_INVALIDA)
        except (OSError, ValueError, TypeError, RuntimeError) as error:
            raise ErrorInstalacion(EstadoInstalacion.ERROR_ARCHIVO) from error
        return instalador, ruta

    def _comprobar(self, archivo, ruta, instalador):
        info = os.fstat(archivo.fileno())
        if not stat.S_ISREG(info.st_mode) or _es_reparse(info):
            raise ErrorInstalacion(EstadoInstalacion.RUTA_INVALIDA)
        if info.st_size != instalador.tamano:
            raise ErrorInstalacion(EstadoInstalacion.TAMANO_INCORRECTO)
        digest = hashlib.sha256()
        total = 0
        while bloque := archivo.read(TAMANO_BLOQUE):
            total += len(bloque)
            if total > instalador.tamano:
                raise ErrorInstalacion(EstadoInstalacion.TAMANO_INCORRECTO)
            digest.update(bloque)
        if total != instalador.tamano:
            raise ErrorInstalacion(EstadoInstalacion.TAMANO_INCORRECTO)
        if not hmac.compare_digest(digest.hexdigest(), instalador.sha256.lower()):
            raise ErrorInstalacion(EstadoInstalacion.HASH_INCORRECTO)
        # Comprueba que la ruta siga apuntando al archivo abierto.
        actual = ruta.lstat()
        if _es_reparse(actual) or not os.path.samestat(info, actual):
            raise ErrorInstalacion(EstadoInstalacion.RUTA_INVALIDA)

    def verificar(self, resultado, ruta):
        """Revalidación sin ejecutar; puede realizarse en un hilo de Python."""
        instalador, ruta = self._datos(resultado, ruta)
        try:
            with _abrir_para_verificar(ruta) as archivo:
                self._comprobar(archivo, ruta, instalador)
        except OSError as error:
            raise ErrorInstalacion(EstadoInstalacion.ERROR_ARCHIVO) from error
        return ruta

    def ejecutar(self, resultado, ruta, *, autorizado=False):
        """El propietario debe haber obtenido consentimiento y preparado el cierre.

        Devuelve el proceso iniciado; no espera a que termine la instalación.
        Se repite la verificación aunque se haya verificado antes de confirmar.
        """
        if autorizado is not True:
            raise ErrorInstalacion(EstadoInstalacion.NO_AUTORIZADA)
        instalador, ruta = self._datos(resultado, ruta)
        try:
            with _abrir_para_verificar(ruta) as archivo:
                self._comprobar(archivo, ruta, instalador)
                try:
                    return _lanzar(ruta)
                except OSError as error:
                    raise ErrorInstalacion(EstadoInstalacion.ERROR_EJECUCION) from error
        except OSError as error:
            raise ErrorInstalacion(EstadoInstalacion.ERROR_ARCHIVO) from error
