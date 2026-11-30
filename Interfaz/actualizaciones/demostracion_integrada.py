# Demostración de la aplicación completa: sin GitHub, sin descarga ni ejecución real.
import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
from time import sleep
from types import SimpleNamespace

from Interfaz.actualizaciones.control_actualizaciones import ControlActualizaciones
from Interfaz.actualizaciones.coordinador_actualizaciones import CoordinadorActualizaciones
from Motor.actualizaciones.descargador_instalador import ErrorDescarga, EstadoDescarga
from Motor.actualizaciones.modelos import EstadoBusqueda, InstaladorPublicado, ReleaseEstable, ResultadoBusqueda, VersionEstable
from Motor.actualizaciones.preferencias_actualizaciones import PreferenciasActualizaciones
from Motor.configuracion.version_aplicacion import URL_REPOSITORIO


def main():
    from principal import iniciar_aplicacion
    version = VersionEstable(1, 3, 1)
    nombre = f'TecNet.Finder.{version}.Setup.exe'
    tamano = 56015714
    release = ReleaseEstable(version, f'v{version}', 'Update & Maintenance (demostración)',
        'Demostración integrada. No se consulta GitHub ni se descarga o ejecuta ningún instalador.',
        f'{URL_REPOSITORIO}/releases/tag/v{version}',
        InstaladorPublicado(nombre, f'{URL_REPOSITORIO}/releases/download/v{version}/{nombre}', tamano, hashlib.sha256(b'demo').hexdigest()))
    resultado = ResultadoBusqueda(EstadoBusqueda.ACTUALIZACION_DISPONIBLE, VersionEstable(1, 3, 0), release)

    with TemporaryDirectory(prefix='TNF-demo-') as directorio:
        def descargar(_resultado, *, progreso, cancelar):
            for paso in range(1, 41):
                sleep(.12)
                if cancelar():
                    raise ErrorDescarga(EstadoDescarga.CANCELADA)
                progreso(tamano * paso // 40, tamano)
            sleep(.4)
            if cancelar():
                raise ErrorDescarga(EstadoDescarga.CANCELADA)
            return Path(directorio) / nombre  # No se crea ningún ejecutable.

        def ejecutar(_resultado, _ruta, *, autorizado):
            assert autorizado is True
            print('INSTALACIÓN SIMULADA después del cierre. No se ejecutó ningún archivo.', flush=True)

        def fabrica(ventana):
            control = ControlActualizaciones(detector=SimpleNamespace(buscar=lambda: resultado),
                preferencias=PreferenciasActualizaciones(directorio), descargador=SimpleNamespace(descargar=descargar))
            return CoordinadorActualizaciones(ventana, control=control, ejecutor=SimpleNamespace(ejecutar=ejecutar))

        return iniciar_aplicacion(fabrica_actualizaciones=fabrica)


if __name__ == '__main__':
    raise SystemExit(main())
