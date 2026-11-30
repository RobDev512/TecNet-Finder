# ============================================================
# Archivo: prueba_descargador_instalador.py
# Proyecto: TecNet Finder
#
# Pruebas de descarga con respuestas HTTP simuladas. No se
# descarga ni ejecuta ningún instalador real.
# ============================================================

from dataclasses import replace
import hashlib
import http.client
import io
import urllib.error
import urllib.request

import pytest

from Motor.actualizaciones.descargador_instalador import (
    DescargadorInstalador, ErrorDescarga, EstadoDescarga, TAMANO_BLOQUE,
    TAMANO_MAXIMO, _RedireccionSegura, _url_permitida,
)
from Motor.actualizaciones.modelos import (
    EstadoBusqueda, InstaladorPublicado, ReleaseEstable, ResultadoBusqueda, VersionEstable,
)

DATOS = b"MZ" + b"datos simulados" * 20000
NOMBRE = "TecNet.Finder.1.3.1.Setup.exe"
URL = f"https://github.com/RobDev512/TecNet-Finder/releases/download/v1.3.1/{NOMBRE}"
CDN = "https://release-assets.githubusercontent.com/archivo?firma=simulada"


def _resultado():
    instalador = InstaladorPublicado(NOMBRE, URL, len(DATOS), hashlib.sha256(DATOS).hexdigest())
    release = ReleaseEstable(VersionEstable(1, 3, 1), "v1.3.1", "Actualización", "Notas", "https://github.com/RobDev512/TecNet-Finder/releases/tag/v1.3.1", instalador)
    return ResultadoBusqueda(EstadoBusqueda.ACTUALIZACION_DISPONIBLE, VersionEstable(1, 3, 0), release)


class Respuesta(io.BytesIO):
    def __init__(self, datos=DATOS, *, url=CDN, longitud=None, codigo=200, error=None):
        super().__init__(datos)
        self.url = url
        self.headers = {} if longitud is None else {"Content-Length": longitud}
        self.codigo = codigo
        self.error = error
        self.lecturas = []

    def geturl(self):
        return self.url

    def getcode(self):
        return self.codigo

    def read(self, cantidad=-1):
        self.lecturas.append(cantidad)
        if self.error and len(self.lecturas) > 1:
            raise self.error
        return super().read(cantidad)


def _descargador(tmp_path, respuesta=None):
    return DescargadorInstalador(tmp_path, abrir=lambda solicitud, timeout: respuesta if respuesta is not None else Respuesta())


def _fallo(descargador, resultado, estado, tmp_path, **opciones):
    with pytest.raises(ErrorDescarga) as error:
        descargador.descargar(resultado, **opciones)
    assert error.value.estado is estado
    assert not list(tmp_path.iterdir())  # No deben quedar ejecutables ni archivos parciales.


def prueba_descarga_verificada(tmp_path):
    respuesta = Respuesta(longitud=str(len(DATOS)))
    progreso = []
    solicitudes = []
    def abrir(solicitud, timeout):
        solicitudes.append((solicitud.full_url, timeout))
        return respuesta
    ruta = DescargadorInstalador(tmp_path, abrir=abrir).descargar(_resultado(), progreso=lambda actual, total: progreso.append((actual, total)))
    assert ruta.name == NOMBRE and ruta.read_bytes() == DATOS
    assert solicitudes[0][0] == URL and solicitudes[0][1] > 0
    assert progreso[0] == (0, len(DATOS)) and progreso[-1] == (len(DATOS), len(DATOS))
    assert [p[0] for p in progreso] == sorted(p[0] for p in progreso)
    assert all(n == TAMANO_BLOQUE for n in respuesta.lecturas)
    assert list(ruta.parent.iterdir()) == [ruta]
    assert respuesta.closed


def prueba_no_sobrescribe_instalador_anterior(tmp_path):
    descargador = _descargador(tmp_path)
    anterior = descargador.descargar(_resultado())
    nueva = descargador.descargar(_resultado())
    assert anterior != nueva and anterior.read_bytes() == nueva.read_bytes() == DATOS


@pytest.mark.parametrize("cambios", [
    {"nombre": "../otro.exe"}, {"nombre": "otro.exe"},
    {"url": "http://github.com/RobDev512/TecNet-Finder/releases/download/v1.3.1/archivo.exe"},
    {"url": "https://github.com/otro/repo/releases/download/v1.3.1/archivo.exe"},
    {"sha256": None}, {"sha256": "g" * 64}, {"sha256": "abc"},
    {"tamano": 0}, {"tamano": -1}, {"tamano": True}, {"tamano": TAMANO_MAXIMO + 1},
])
def prueba_metadatos_invalidos(tmp_path, cambios):
    r = _resultado()
    r = replace(r, release=replace(r.release, instalador=replace(r.release.instalador, **cambios)))
    def abrir(*args, **kwargs):
        pytest.fail("No se debe abrir una conexión con metadatos inválidos.")
    _fallo(DescargadorInstalador(tmp_path, abrir=abrir), r, EstadoDescarga.METADATOS_INVALIDOS, tmp_path)


@pytest.mark.parametrize("cambios", [
    {"estado": EstadoBusqueda.SIN_ACTUALIZACION}, {"release": None}, {"version_instalada": VersionEstable(1, 3, 1)}, {"version_instalada": VersionEstable(2, 0, 0)},
])
def prueba_rechaza_actualizacion_no_disponible(tmp_path, cambios):
    _fallo(_descargador(tmp_path), replace(_resultado(), **cambios), EstadoDescarga.METADATOS_INVALIDOS, tmp_path)


@pytest.mark.parametrize("etiqueta", ["v1.3.2", "v1.3.1-beta", "../../v1.3.1"])
def prueba_etiqueta_invalida(tmp_path, etiqueta):
    r = _resultado()
    _fallo(_descargador(tmp_path), replace(r, release=replace(r.release, etiqueta=etiqueta)), EstadoDescarga.METADATOS_INVALIDOS, tmp_path)


def prueba_sin_instalador(tmp_path):
    r = _resultado()
    _fallo(_descargador(tmp_path), replace(r, release=replace(r.release, instalador=None)), EstadoDescarga.METADATOS_INVALIDOS, tmp_path)


@pytest.mark.parametrize("datos", [b"", DATOS[:-1], DATOS + b"x"])
def prueba_tamano_incorrecto(tmp_path, datos):
    _fallo(_descargador(tmp_path, Respuesta(datos)), _resultado(), EstadoDescarga.TAMANO_INCORRECTO, tmp_path)


@pytest.mark.parametrize("longitud", ["0", "-1", "no-valida", str(len(DATOS) + 1)])
def prueba_longitud_http_incorrecta(tmp_path, longitud):
    _fallo(_descargador(tmp_path, Respuesta(longitud=longitud)), _resultado(), EstadoDescarga.TAMANO_INCORRECTO, tmp_path)


def prueba_hash_incorrecto(tmp_path):
    _fallo(_descargador(tmp_path, Respuesta(b"X" + DATOS[1:])), _resultado(), EstadoDescarga.HASH_INCORRECTO, tmp_path)


def prueba_hash_mayusculas(tmp_path):
    r = _resultado()
    r = replace(r, release=replace(r.release, instalador=replace(r.release.instalador, sha256=r.release.instalador.sha256.upper())))
    assert _descargador(tmp_path).descargar(r).read_bytes() == DATOS


def prueba_cancelacion_previa(tmp_path):
    _fallo(_descargador(tmp_path), _resultado(), EstadoDescarga.CANCELADA, tmp_path, cancelar=lambda: True)


def prueba_cancelacion_durante_descarga(tmp_path):
    progreso = []
    _fallo(_descargador(tmp_path), _resultado(), EstadoDescarga.CANCELADA, tmp_path, progreso=lambda n, t: progreso.append(n), cancelar=lambda: any(n > 0 for n in progreso))
    assert max(progreso) < len(DATOS)


def prueba_cancelacion_al_final(tmp_path):
    progreso = []
    _fallo(_descargador(tmp_path), _resultado(), EstadoDescarga.CANCELADA, tmp_path, progreso=lambda n, t: progreso.append(n), cancelar=lambda: len(DATOS) in progreso)


@pytest.mark.parametrize("error", [TimeoutError(), urllib.error.URLError("sin internet"), http.client.HTTPException()])
def prueba_fallo_conexion(tmp_path, error):
    def abrir(*args, **kwargs):
        raise error
    _fallo(DescargadorInstalador(tmp_path, abrir=abrir), _resultado(), EstadoDescarga.ERROR_RED, tmp_path)


@pytest.mark.parametrize("error", [TimeoutError(), http.client.IncompleteRead(b"parcial")])
def prueba_fallo_lectura(tmp_path, error):
    respuesta = Respuesta(error=error)
    _fallo(_descargador(tmp_path, respuesta), _resultado(), EstadoDescarga.ERROR_RED, tmp_path)
    assert respuesta.closed


@pytest.mark.parametrize("codigo", [206, 403, 404, 500])
def prueba_respuesta_http_no_exitosa(tmp_path, codigo):
    _fallo(_descargador(tmp_path, Respuesta(codigo=codigo)), _resultado(), EstadoDescarga.ERROR_RED, tmp_path)


def prueba_error_http_real(tmp_path):
    def abrir(*args, **kwargs):
        raise urllib.error.HTTPError(URL, 403, "Forbidden", {}, io.BytesIO())
    _fallo(DescargadorInstalador(tmp_path, abrir=abrir), _resultado(), EstadoDescarga.ERROR_RED, tmp_path)


@pytest.mark.parametrize("url", ["http://github.com/a", "https://github.com.ejemplo.net/a", "https://evil.test/a", "https://github.com:444/a", "https://usuario@github.com/a", "file:///tmp/archivo.exe", "https://github.com/a#fragmento"])
def prueba_origen_no_permitido(tmp_path, url):
    assert not _url_permitida(url)
    _fallo(_descargador(tmp_path, Respuesta(url=url)), _resultado(), EstadoDescarga.ORIGEN_NO_PERMITIDO, tmp_path)
    with pytest.raises(ErrorDescarga) as error:
        _RedireccionSegura().redirect_request(urllib.request.Request(URL), None, 302, "Found", {}, url)
    assert error.value.estado is EstadoDescarga.ORIGEN_NO_PERMITIDO


@pytest.mark.parametrize("url", [CDN, URL, "https://objects.githubusercontent.com/a", "https://github-releases.githubusercontent.com/a"])
def prueba_redireccion_https_permitida(url):
    assert _url_permitida(url)
    solicitud = _RedireccionSegura().redirect_request(urllib.request.Request(URL), None, 302, "Found", {}, url)
    assert solicitud.full_url == url


def prueba_directorio_no_disponible(tmp_path):
    archivo = tmp_path / "ocupado"
    archivo.write_text("archivo")
    with pytest.raises(ErrorDescarga) as error:
        _descargador(archivo).descargar(_resultado())
    assert error.value.estado is EstadoDescarga.ERROR_ARCHIVO
    assert archivo.read_text() == "archivo"


def prueba_error_escritura_limpia_parcial(tmp_path, monkeypatch):
    def error_sync(*args):
        raise OSError("disco lleno")
    monkeypatch.setattr("Motor.actualizaciones.descargador_instalador.os.fsync", error_sync)
    _fallo(_descargador(tmp_path), _resultado(), EstadoDescarga.ERROR_ARCHIVO, tmp_path)


def prueba_error_renombrado_limpia_parcial(tmp_path, monkeypatch):
    def error_replace(*args):
        raise OSError("sin permisos")
    monkeypatch.setattr("pathlib.Path.replace", error_replace)
    _fallo(_descargador(tmp_path), _resultado(), EstadoDescarga.ERROR_ARCHIVO, tmp_path)


def prueba_error_callback_limpia_parcial(tmp_path):
    def progreso(actual, total):
        if actual:
            raise RuntimeError("callback")
    with pytest.raises(RuntimeError):
        _descargador(tmp_path).descargar(_resultado(), progreso=progreso)
    assert not list(tmp_path.iterdir())


def prueba_error_limpieza_no_se_oculta(tmp_path, monkeypatch):
    def error_limpieza(*args):
        raise OSError("archivo bloqueado")
    monkeypatch.setattr("Motor.actualizaciones.descargador_instalador.shutil.rmtree", error_limpieza)
    with pytest.raises(ErrorDescarga) as error:
        _descargador(tmp_path, Respuesta(b"X" + DATOS[1:])).descargar(_resultado())
    assert error.value.estado is EstadoDescarga.ERROR_ARCHIVO
    assert not list(tmp_path.rglob("*.exe"))
    assert list(tmp_path.rglob("*.part"))  # Un bloqueo de disco no convierte el parcial en un ejecutable.
