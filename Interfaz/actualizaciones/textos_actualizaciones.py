# ============================================================
# Proyecto: TecNet Finder
# Textos y datos de presentación de actualizaciones, sin Qt.
# ============================================================
from pathlib import Path
from urllib.parse import quote

from Motor.actualizaciones.modelos import ResultadoBusqueda, VersionEstable
from Motor.configuracion.version_aplicacion import URL_REPOSITORIO
from Motor.internacionalizacion.gestor_traducciones import GestorTraducciones

RUTA_CATALOGOS = Path(__file__).resolve().parents[2] / 'Recursos' / 'Idiomas' / 'actualizaciones'


def traducciones_actualizaciones(idioma: str) -> GestorTraducciones:
    # Reutiliza el gestor oficial sin reemplazar los catálogos generales.
    return GestorTraducciones(idioma, RUTA_CATALOGOS)


def url_publicacion_oficial(resultado: ResultadoBusqueda) -> str | None:
    # Nunca permite abrir una URL arbitraria procedente de las notas.
    release = resultado.release
    if not resultado.actualizacion_disponible or release is None:
        return None
    try:
        if VersionEstable.desde_texto(release.etiqueta) != release.version:
            return None
    except ValueError:
        return None
    esperada = f'{URL_REPOSITORIO}/releases/tag/{quote(release.etiqueta, safe="")}'
    return esperada if release.url == esperada else None


def tamano_instalador(resultado: ResultadoBusqueda, traducciones: GestorTraducciones) -> str:
    instalador = resultado.release.instalador if resultado.release else None
    if instalador is None or type(instalador.tamano) is not int or instalador.tamano <= 0:
        return traducciones.traducir('actualizaciones.tamano_desconocido')
    # MiB es una unidad binaria; no confundirla con MB decimales.
    valor = f'{instalador.tamano / 1048576:.2f}'
    if traducciones.idioma in ('es', 'pt', 'fr', 'de'):
        valor = valor.replace('.', ',')
    return f'{valor} MiB'
