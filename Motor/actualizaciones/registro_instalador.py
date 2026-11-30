# Registro de la última descarga completa. No guarda autorización ni metadatos de confianza.
from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import tempfile
from threading import RLock

from Motor.actualizaciones.descargador_instalador import _directorio_predeterminado, _validar_instalador
from Motor.actualizaciones.ejecutor_instalador import EjecutorInstalador
from Motor.actualizaciones.modelos import VersionEstable


@dataclass(frozen=True)
class InstaladorPendiente:
    version: VersionEstable
    carpeta: str

    @property
    def nombre(self):
        return f'TecNet.Finder.{self.version}.Setup.exe'


class RegistroInstalador:
    def __init__(self, directorio=None):
        self.directorio = Path(directorio) if directorio is not None else _directorio_predeterminado()
        self.ruta_archivo = self.directorio / 'instalador_pendiente.json'
        self._bloqueo = RLock()

    def leer(self):
        with self._bloqueo:
            try:
                with self.ruta_archivo.open('rb') as archivo:
                    contenido = archivo.read(4097)
                if len(contenido) > 4096:
                    return None
                datos = json.loads(contenido)
                if not isinstance(datos, dict):
                    return None
                version = VersionEstable.desde_texto(datos['version'])
                carpeta = datos['carpeta']
                if not isinstance(carpeta, str) or not re.fullmatch(r'descarga-[a-zA-Z0-9_-]{1,80}', carpeta):
                    return None
                return InstaladorPendiente(version, carpeta)
            except (OSError, ValueError, KeyError, TypeError, RecursionError):
                return None

    def guardar(self, resultado, ruta):
        # Solo se llama después de una descarga verificada. Validar ubicación sin volver a leer el archivo.
        _, ruta = EjecutorInstalador(self.directorio)._datos(resultado, ruta)
        registro = InstaladorPendiente(resultado.release.version, ruta.parent.name)
        if not re.fullmatch(r'descarga-[a-zA-Z0-9_-]{1,80}', registro.carpeta):
            raise ValueError('Directorio de descarga inválido.')
        with self._bloqueo:
            temporal = None
            try:
                with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=self.directorio,
                        prefix='.pendiente-', suffix='.tmp', delete=False) as archivo:
                    temporal = Path(archivo.name)
                    json.dump({'version': str(registro.version), 'carpeta': registro.carpeta}, archivo)
                    archivo.flush()
                    os.fsync(archivo.fileno())
                os.replace(temporal, self.ruta_archivo)
            finally:
                if temporal is not None:
                    temporal.unlink(missing_ok=True)
        return registro

    def ruta(self, registro):
        # Validar también los objetos creados por un consumidor de esta API.
        if not isinstance(registro, InstaladorPendiente) or not isinstance(registro.version, VersionEstable):
            raise ValueError('Registro inválido.')
        if not re.fullmatch(r'descarga-[a-zA-Z0-9_-]{1,80}', registro.carpeta):
            raise ValueError('Directorio de descarga inválido.')
        return self.directorio / registro.carpeta / registro.nombre

    def olvidar(self):
        # No elimina ejecutables ni otros archivos del usuario.
        with self._bloqueo:
            self.ruta_archivo.unlink(missing_ok=True)
