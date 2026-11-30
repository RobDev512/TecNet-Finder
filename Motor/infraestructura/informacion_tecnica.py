# Información técnica mínima para compartir voluntariamente con soporte.
import platform
import struct
import sys

from Motor.configuracion.version_aplicacion import NOMBRE_APLICACION, VERSION_VISIBLE
from Motor.internacionalizacion.gestor_traducciones import GestorTraducciones


def crear_informacion_tecnica(idioma: str, tema: str, *, pyside: str, qt: str) -> str:
    """Construye un resumen local, sin rutas, registros ni identificadores personales."""
    gestor = GestorTraducciones(idioma)
    t = lambda clave: gestor.traducir("mantenimiento.tecnica." + clave)
    # Lista explícita de campos: no volcar entorno, preferencias completas ni logs.
    return "\n".join((
        f"{NOMBRE_APLICACION} {VERSION_VISIBLE}",
        f"{t('sistema')}: {platform.system()} {platform.release()}",
        f"{t('arquitectura')}: {platform.machine()} / Python {struct.calcsize('P') * 8} bit",
        f"Python: {platform.python_version()}",
        f"PySide6: {pyside}",
        f"Qt: {qt}",
        f"{t('modo')}: {t('empaquetado' if getattr(sys, 'frozen', False) else 'fuente')}",
        f"{t('idioma')}: {gestor.idioma}",
        f"{t('tema')}: {tema}",
    ))
