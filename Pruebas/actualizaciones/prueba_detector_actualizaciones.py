# ============================================================
# Archivo: prueba_detector_actualizaciones.py
# Proyecto: TecNet Finder
#
# Verifica el detector con respuestas simuladas, sin internet,
# sin escribir preferencias y sin descargar instaladores.
# ============================================================

import io
import json
import urllib.error
import http.client

import pytest

from Motor.actualizaciones.detector_actualizaciones import DetectorActualizaciones, LIMITE_RESPUESTA, URL_API
from Motor.actualizaciones.modelos import EstadoBusqueda, VersionEstable


def release(etiqueta="v1.3.1", **cambios):
    version = etiqueta.removeprefix("v")
    nombre = f"TecNet.Finder.{version}.Setup.exe"
    datos = {
        "tag_name": etiqueta, "draft": False, "prerelease": False,
        "name": "Actualización", "body": "Novedades de prueba",
        "assets": [{"name": nombre, "state": "uploaded", "size": 1000,
                    "digest": "sha256:" + "A" * 64,
                    "browser_download_url": f"https://github.com/RobDev512/TecNet-Finder/releases/download/{etiqueta}/{nombre}"}],
    }
    datos.update(cambios)
    return datos


def buscar(datos, instalada="1.3.0"):
    return DetectorActualizaciones(instalada, abrir=lambda *_a, **_k: io.BytesIO(json.dumps(datos).encode("utf-8"))).buscar()


@pytest.mark.parametrize("instalada,publicada,estado", [
    ("1.3.0", "v1.3.0", EstadoBusqueda.SIN_ACTUALIZACION),
    ("1.3.0", "v1.3.1", EstadoBusqueda.ACTUALIZACION_DISPONIBLE),
    ("1.3.1", "v1.3.0", EstadoBusqueda.SIN_ACTUALIZACION),
    ("1.3.1", "v1.4.0", EstadoBusqueda.ACTUALIZACION_DISPONIBLE),
    ("1.9.1", "v1.10.0", EstadoBusqueda.ACTUALIZACION_DISPONIBLE),
    ("v1.3.0", "2.0.0", EstadoBusqueda.ACTUALIZACION_DISPONIBLE),
])
def prueba_comparacion(instalada, publicada, estado):
    resultado = buscar(release(publicada), instalada)
    assert resultado.estado is estado
    assert resultado.release.etiqueta == publicada


@pytest.mark.parametrize("texto", ["1.3", "v1.4.0-beta", "1.03.0", "1.3.0+build", "", None, "1.3.0\n", "-1.3.0"])
def prueba_version_invalida(texto):
    with pytest.raises(ValueError):
        VersionEstable.desde_texto(texto)


@pytest.mark.parametrize("cambios", [{"prerelease": True}, {"draft": True}])
def prueba_publicaciones_no_estables(cambios):
    resultado = buscar(release("v1.4.0-beta", **cambios))
    assert resultado.estado is EstadoBusqueda.SIN_RELEASE_ESTABLE
    assert resultado.release is None


def prueba_etiqueta_preliminar_mal_clasificada():
    assert buscar(release("v1.4.0-beta")).estado is EstadoBusqueda.RESPUESTA_INVALIDA


def prueba_instalador_oficial():
    resultado = buscar(release())
    assert resultado.instalador_verificable
    assert resultado.release.instalador.sha256 == "a" * 64
    assert resultado.release.instalador.tamano == 1000
    assert resultado.release.novedades == "Novedades de prueba"


@pytest.mark.parametrize("digest", [None, "", "sha256:123", "md5:" + "a" * 32])
def prueba_hash_ausente_o_invalido(digest):
    datos = release()
    datos["assets"][0]["digest"] = digest
    resultado = buscar(datos)
    assert resultado.actualizacion_disponible
    assert not resultado.instalador_verificable
    assert resultado.release.instalador.sha256 is None


@pytest.mark.parametrize("cambios", [
    {"name": "otro.exe"}, {"browser_download_url": "https://ejemplo.invalid/setup.exe"},
    {"size": 0}, {"size": True}, {"state": "new"},
    {"browser_download_url": "http://github.com/RobDev512/TecNet-Finder/releases/download/v1.3.1/TecNet.Finder.1.3.1.Setup.exe"},
])
def prueba_instalador_no_admitido(cambios):
    datos = release()
    datos["assets"][0].update(cambios)
    resultado = buscar(datos)
    assert resultado.actualizacion_disponible
    assert resultado.release.instalador is None
    assert not resultado.instalador_verificable


def prueba_sin_instalador():
    resultado = buscar(release(assets=[]))
    assert resultado.actualizacion_disponible
    assert not resultado.instalador_verificable


def prueba_instalador_duplicado():
    datos = release()
    datos["assets"] *= 2
    assert buscar(datos).release.instalador is None


def prueba_no_descargar_version_actual():
    assert not buscar(release("v1.3.0")).instalador_verificable


@pytest.mark.parametrize("datos", [[], {}, {"draft": False}, release(assets=None), release(name=7), release(body=[]), release(draft="false")])
def prueba_respuesta_invalida(datos):
    assert buscar(datos).estado is EstadoBusqueda.RESPUESTA_INVALIDA


@pytest.mark.parametrize("contenido", [b"<html>error</html>", b"\xff", b" " * (LIMITE_RESPUESTA + 1)])
def prueba_cuerpo_invalido(contenido):
    detector = DetectorActualizaciones(abrir=lambda *_a, **_k: io.BytesIO(contenido))
    assert detector.buscar().estado is EstadoBusqueda.RESPUESTA_INVALIDA


@pytest.mark.parametrize("codigo", [403, 429, 500, 503, 301])
def prueba_fallo_http(codigo):
    def abrir(*_a, **_k):
        raise urllib.error.HTTPError(URL_API, codigo, "Error", {}, None)
    resultado = DetectorActualizaciones(abrir=abrir).buscar()
    assert resultado.estado is EstadoBusqueda.ERROR_SERVICIO
    assert resultado.codigo_http == codigo


def prueba_sin_release():
    def abrir(*_a, **_k):
        raise urllib.error.HTTPError(URL_API, 404, "No encontrado", {}, None)
    resultado = DetectorActualizaciones(abrir=abrir).buscar()
    assert resultado.estado is EstadoBusqueda.SIN_RELEASE_ESTABLE
    assert resultado.codigo_http == 404


@pytest.mark.parametrize("error", [TimeoutError(), urllib.error.URLError("sin conexión"), http.client.IncompleteRead(b"")])
def prueba_fallo_conexion(error):
    def abrir(*_a, **_k):
        raise error
    assert DetectorActualizaciones(abrir=abrir).buscar().estado is EstadoBusqueda.ERROR_CONEXION


def prueba_solicitud_oficial():
    def abrir(solicitud, *, timeout):
        assert solicitud.full_url == URL_API
        assert solicitud.get_method() == "GET"
        assert solicitud.get_header("Accept") == "application/vnd.github+json"
        assert solicitud.get_header("Authorization") is None
        assert timeout > 0
        return io.BytesIO(json.dumps(release()).encode())
    assert DetectorActualizaciones("1.3.0", abrir=abrir).buscar().actualizacion_disponible


@pytest.mark.parametrize("publicada,estado", [
    ("v1.3.1", EstadoBusqueda.SIN_ACTUALIZACION),
    ("v1.4.0", EstadoBusqueda.SIN_ACTUALIZACION),
    ("v1.4.1", EstadoBusqueda.SIN_ACTUALIZACION),
    ("v1.4.2", EstadoBusqueda.ACTUALIZACION_DISPONIBLE),
])
def prueba_detector_usa_version_de_la_compilacion(publicada, estado):
    # Una candidata no debe ofrecer una actualización a su propia versión ni a una anterior.
    detector = DetectorActualizaciones(abrir=lambda *_a, **_k: io.BytesIO(json.dumps(release(publicada)).encode("utf-8")))
    resultado = detector.buscar()
    assert resultado.version_instalada == VersionEstable(1, 4, 1)
    assert resultado.estado is estado
    assert resultado.instalador_verificable == (estado is EstadoBusqueda.ACTUALIZACION_DISPONIBLE)
