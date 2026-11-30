# Pruebas de presentación independientes de Qt y de la conexión a GitHub.
from dataclasses import replace
import json
import pytest

from Interfaz.actualizaciones.textos_actualizaciones import (
    RUTA_CATALOGOS, tamano_instalador, traducciones_actualizaciones, url_publicacion_oficial,
)
from Motor.configuracion.catalogo_idiomas import ORDEN_IDIOMAS
from Motor.actualizaciones.modelos import EstadoBusqueda
from Pruebas.actualizaciones.prueba_descargador_instalador import _resultado


@pytest.mark.parametrize('idioma', ORDEN_IDIOMAS)
def prueba_catalogo_actualizaciones_completo(idioma):
    base = json.loads((RUTA_CATALOGOS / 'es.json').read_text(encoding='utf-8'))
    catalogo = json.loads((RUTA_CATALOGOS / f'{idioma}.json').read_text(encoding='utf-8'))
    assert set(catalogo) == set(base)
    gestor = traducciones_actualizaciones(idioma)
    assert all(gestor.traducir(k) == v and v.strip() for k, v in catalogo.items())


def prueba_url_oficial():
    resultado = _resultado()
    assert url_publicacion_oficial(resultado) == resultado.release.url


@pytest.mark.parametrize('url', ['http://github.com/RobDev512/TecNet-Finder/releases/tag/v1.3.1', 'https://evil.test', 'https://github.com/RobDev512/TecNet-Finder/releases/tag/v1.3.1?x=1', 'https://github.com/otro/repositorio/releases/tag/v1.3.1'])
def prueba_rechaza_enlace_ajeno(url):
    resultado = _resultado()
    assert url_publicacion_oficial(replace(resultado, release=replace(resultado.release, url=url))) is None


def prueba_rechaza_etiqueta_inconsistente():
    resultado = _resultado()
    assert url_publicacion_oficial(replace(resultado, release=replace(resultado.release, etiqueta='v9.0.0'))) is None


def prueba_no_ofrece_enlace_sin_actualizacion():
    assert url_publicacion_oficial(replace(_resultado(), estado=EstadoBusqueda.SIN_ACTUALIZACION)) is None


@pytest.mark.parametrize('idioma,esperado', [('es','1,50 MiB'), ('en','1.50 MiB')])
def prueba_tamano_binario(idioma, esperado):
    resultado = _resultado()
    resultado = replace(resultado, release=replace(resultado.release, instalador=replace(resultado.release.instalador, tamano=1572864)))
    assert tamano_instalador(resultado, traducciones_actualizaciones(idioma)) == esperado


def prueba_tamano_desconocido():
    resultado = _resultado()
    assert tamano_instalador(replace(resultado, release=replace(resultado.release, instalador=None)), traducciones_actualizaciones('es')) == 'No disponible'
