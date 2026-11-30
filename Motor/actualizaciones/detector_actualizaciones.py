# ============================================================
# Archivo: detector_actualizaciones.py
# Proyecto: TecNet Finder
#
# Consulta GitHub Releases sin credenciales ni dependencias
# externas. No descarga ni ejecuta archivos. La interfaz deberá
# realizar esta consulta fuera del hilo gráfico.
# ============================================================

import http.client
import json
import re
import urllib.error
import urllib.request
from urllib.parse import quote

from Motor.actualizaciones.modelos import (
    EstadoBusqueda, InstaladorPublicado, ReleaseEstable,
    ResultadoBusqueda, VersionEstable,
)
from Motor.configuracion.version_aplicacion import VERSION_ACTUAL


URL_REPOSITORIO = "https://github.com/RobDev512/TecNet-Finder"
URL_API = "https://api.github.com/repos/RobDev512/TecNet-Finder/releases/latest"
TIEMPO_ESPERA = 5.0  # Tiempo de espera de las operaciones de red, no del hilo gráfico.
LIMITE_RESPUESTA = 2 * 1024 * 1024  # Limita los datos que se aceptan desde el servicio.


class _SinRedireccion(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None  # La consulta de metadatos se limita al endpoint oficial fijo.


def _abrir_api(solicitud, *, timeout):
    return urllib.request.build_opener(_SinRedireccion()).open(solicitud, timeout=timeout)


def _obtener_instalador(datos: dict, etiqueta: str, version: VersionEstable) -> InstaladorPublicado | None:
    nombre = f"TecNet.Finder.{version}.Setup.exe"
    url = f"{URL_REPOSITORIO}/releases/download/{quote(etiqueta, safe='')}/{quote(nombre, safe='')}"
    archivos = datos.get("assets")
    if not isinstance(archivos, list):
        raise ValueError("La colección de archivos no es válida.")
    candidatos = [archivo for archivo in archivos if isinstance(archivo, dict) and archivo.get("name") == nombre]
    if len(candidatos) != 1:
        return None  # No elegir automáticamente otro ejecutable ni un archivo ambiguo.
    archivo = candidatos[0]
    tamano = archivo.get("size")
    if archivo.get("state") != "uploaded" or archivo.get("browser_download_url") != url:
        return None
    if type(tamano) is not int or tamano <= 0:
        return None
    digest = archivo.get("digest")
    coincidencia = re.fullmatch(r"sha256:([0-9a-fA-F]{64})", digest) if isinstance(digest, str) else None
    sha256 = coincidencia.group(1).lower() if coincidencia else None
    return InstaladorPublicado(nombre, url, tamano, sha256)  # Sin hash válido solo será posible ofrecer la página oficial.


class DetectorActualizaciones:
    def __init__(self, version_instalada: str = VERSION_ACTUAL, *, abrir=None):
        self.version_instalada = VersionEstable.desde_texto(version_instalada)
        self._abrir = abrir if abrir is not None else _abrir_api  # Permite simular la red durante las pruebas.

    def buscar(self) -> ResultadoBusqueda:
        solicitud = urllib.request.Request(URL_API, headers={
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": f"TecNet-Finder/{self.version_instalada}",
        })
        try:
            with self._abrir(solicitud, timeout=TIEMPO_ESPERA) as respuesta:
                contenido = respuesta.read(LIMITE_RESPUESTA + 1)
        except urllib.error.HTTPError as error:
            codigo = error.code
            error.close()
            estado = EstadoBusqueda.SIN_RELEASE_ESTABLE if codigo == 404 else EstadoBusqueda.ERROR_SERVICIO
            return ResultadoBusqueda(estado, self.version_instalada, codigo_http=codigo)
        except (OSError, http.client.HTTPException):
            return ResultadoBusqueda(EstadoBusqueda.ERROR_CONEXION, self.version_instalada)

        try:
            if len(contenido) > LIMITE_RESPUESTA:
                raise ValueError("Respuesta demasiado grande.")
            datos = json.loads(contenido.decode("utf-8"))
            return self._interpretar(datos)
        except (ValueError, TypeError, RecursionError):
            return ResultadoBusqueda(EstadoBusqueda.RESPUESTA_INVALIDA, self.version_instalada)

    def _interpretar(self, datos: dict) -> ResultadoBusqueda:
        if not isinstance(datos, dict):
            raise ValueError("Se esperaba un objeto de release.")
        if type(datos.get("draft")) is not bool or type(datos.get("prerelease")) is not bool:
            raise ValueError("La publicación no declara su estado.")
        if datos["draft"] or datos["prerelease"]:
            return ResultadoBusqueda(EstadoBusqueda.SIN_RELEASE_ESTABLE, self.version_instalada)
        etiqueta = datos.get("tag_name")
        version = VersionEstable.desde_texto(etiqueta)  # Rechaza también etiquetas preliminares mal clasificadas.
        titulo = datos.get("name")
        novedades = datos.get("body")
        if titulo is not None and not isinstance(titulo, str):
            raise ValueError("Título inválido.")
        if novedades is not None and not isinstance(novedades, str):
            raise ValueError("Notas inválidas.")
        release = ReleaseEstable(
            version, etiqueta, titulo or etiqueta, novedades or "",
            f"{URL_REPOSITORIO}/releases/tag/{quote(etiqueta, safe='')}",
            _obtener_instalador(datos, etiqueta, version),
        )
        estado = EstadoBusqueda.ACTUALIZACION_DISPONIBLE if version > self.version_instalada else EstadoBusqueda.SIN_ACTUALIZACION
        return ResultadoBusqueda(estado, self.version_instalada, release)
