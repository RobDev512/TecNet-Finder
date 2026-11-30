# ============================================================
# Archivo: prueba_preferencias_actualizaciones.py
# Proyecto: TecNet Finder
#
# Comprueba persistencia, recuperación y política de avisos sin
# utilizar la configuración real del usuario ni acceder a internet.
# ============================================================

from datetime import datetime, timedelta, timezone
import json

import pytest

from Motor.actualizaciones.modelos import EstadoBusqueda, ReleaseEstable, ResultadoBusqueda, VersionEstable
from Motor.actualizaciones.preferencias_actualizaciones import EstadoPreferenciasActualizaciones, PreferenciasActualizaciones, UltimaBusqueda


FECHA = datetime(2026, 11, 29, 18, 30, tzinfo=timezone(timedelta(hours=-7)))
INSTALADA = VersionEstable.desde_texto("1.3.0")


def resultado(estado=EstadoBusqueda.ACTUALIZACION_DISPONIBLE, version="1.3.1"):
    release = None
    if version is not None:
        release = ReleaseEstable(VersionEstable.desde_texto(version), f"v{version}", "Prueba", "", "https://github.com/RobDev512/TecNet-Finder", None)
    return ResultadoBusqueda(estado, INSTALADA, release)


def escribir(preferencias, datos):
    preferencias.ruta_directorio.mkdir(parents=True, exist_ok=True)
    preferencias.ruta_archivo.write_text(json.dumps(datos), encoding="utf-8")


def prueba_valores_predeterminados_sin_crear_archivo(tmp_path):
    preferencias = PreferenciasActualizaciones(tmp_path)
    assert preferencias.leer() == EstadoPreferenciasActualizaciones()
    assert preferencias.debe_buscar()
    assert not preferencias.ruta_archivo.exists()


def prueba_ruta_local(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    assert PreferenciasActualizaciones().ruta_archivo == tmp_path / "TecNetFinder" / "preferencias_actualizaciones.json"


def prueba_busqueda_manual_aunque_automatica_desactivada(tmp_path):
    preferencias = PreferenciasActualizaciones(tmp_path)
    preferencias.establecer_busqueda_automatica(False)
    nueva = PreferenciasActualizaciones(tmp_path)
    assert not nueva.debe_buscar()
    assert nueva.debe_buscar(manual=True)
    nueva.establecer_busqueda_automatica(True)
    assert preferencias.debe_buscar()


@pytest.mark.parametrize("valor", [None, 0, 1, "false", [], {}])
def prueba_rechaza_booleanos_invalidos(tmp_path, valor):
    preferencias = PreferenciasActualizaciones(tmp_path)
    with pytest.raises(ValueError):
        preferencias.establecer_busqueda_automatica(valor)
    assert not preferencias.ruta_archivo.exists()


def prueba_omite_solo_version_exacta_y_manual_la_muestra(tmp_path):
    preferencias = PreferenciasActualizaciones(tmp_path)
    preferencias.omitir_version("v1.3.1")
    nueva = PreferenciasActualizaciones(tmp_path)
    assert str(nueva.leer().version_omitida) == "1.3.1"
    assert not nueva.debe_notificar(resultado())
    assert nueva.debe_notificar(resultado(), manual=True)
    assert nueva.debe_notificar(resultado(version="1.4.0"))
    assert str(nueva.leer().version_omitida) == "1.3.1"
    nueva.quitar_omision()
    assert preferencias.debe_notificar(resultado())


def prueba_omitir_objeto_version(tmp_path):
    preferencias = PreferenciasActualizaciones(tmp_path)
    version = VersionEstable.desde_texto("1.3.1")
    preferencias.omitir_version(version)
    assert preferencias.leer().version_omitida == version


@pytest.mark.parametrize("valor", [None, "1.3", "1.3.1-beta", "01.3.1"])
def prueba_omision_invalida_no_sustituye_valor(tmp_path, valor):
    preferencias = PreferenciasActualizaciones(tmp_path)
    preferencias.omitir_version("1.3.1")
    with pytest.raises(ValueError):
        preferencias.omitir_version(valor)
    assert str(preferencias.leer().version_omitida) == "1.3.1"


@pytest.mark.parametrize("estado", [e for e in EstadoBusqueda if e != EstadoBusqueda.ACTUALIZACION_DISPONIBLE])
def prueba_no_notifica_actualizacion_en_otros_estados(tmp_path, estado):
    preferencias = PreferenciasActualizaciones(tmp_path)
    dato = resultado(estado, None)
    assert not preferencias.debe_notificar(dato)
    assert not preferencias.debe_notificar(dato, manual=True)


def prueba_no_notifica_release_ausente(tmp_path):
    assert not PreferenciasActualizaciones(tmp_path).debe_notificar(resultado(version=None))


def prueba_persistencia_conjunta_y_fecha_utc(tmp_path):
    preferencias = PreferenciasActualizaciones(tmp_path)
    preferencias.establecer_busqueda_automatica(False)
    preferencias.omitir_version("1.3.1")
    preferencias.registrar_busqueda(resultado(), fecha=FECHA)
    nueva = PreferenciasActualizaciones(tmp_path).leer()
    assert not nueva.buscar_al_iniciar
    assert str(nueva.version_omitida) == "1.3.1"
    assert nueva.ultima_busqueda == UltimaBusqueda(FECHA.astimezone(timezone.utc), EstadoBusqueda.ACTUALIZACION_DISPONIBLE, VersionEstable.desde_texto("1.3.1"))
    datos = json.loads(preferencias.ruta_archivo.read_text(encoding="utf-8"))
    assert datos["ultima_busqueda"]["fecha_utc"] == "2026-11-30T01:30:00+00:00"
    assert set(datos) == {"buscar_al_iniciar", "version_omitida", "ultima_busqueda"}


def prueba_registra_fallo_sin_version_obsoleta(tmp_path):
    preferencias = PreferenciasActualizaciones(tmp_path)
    preferencias.registrar_busqueda(resultado(), fecha=FECHA)
    preferencias.registrar_busqueda(resultado(EstadoBusqueda.ERROR_CONEXION, None), fecha=FECHA + timedelta(minutes=1))
    ultima = preferencias.leer().ultima_busqueda
    assert ultima.estado is EstadoBusqueda.ERROR_CONEXION
    assert ultima.version_publicada is None
    assert ultima.fecha_utc == FECHA + timedelta(minutes=1)


def prueba_fecha_automatica_en_utc(tmp_path):
    preferencias = PreferenciasActualizaciones(tmp_path)
    anterior = datetime.now(timezone.utc)
    preferencias.registrar_busqueda(resultado())
    assert anterior <= preferencias.leer().ultima_busqueda.fecha_utc <= datetime.now(timezone.utc)


def prueba_rechaza_fecha_sin_zona(tmp_path):
    preferencias = PreferenciasActualizaciones(tmp_path)
    with pytest.raises(ValueError):
        preferencias.registrar_busqueda(resultado(), fecha=FECHA.replace(tzinfo=None))
    assert not preferencias.ruta_archivo.exists()


@pytest.mark.parametrize("contenido", [b"{", b"[]", b"null", b"42", b"\xff\xfe"])
def prueba_recupera_archivo_corrupto(tmp_path, contenido):
    preferencias = PreferenciasActualizaciones(tmp_path)
    preferencias.ruta_directorio.mkdir()
    preferencias.ruta_archivo.write_bytes(contenido)
    assert preferencias.leer() == EstadoPreferenciasActualizaciones()
    assert preferencias.ruta_archivo.read_bytes() == contenido  # Consultar no sobrescribe el archivo dañado.
    preferencias.establecer_busqueda_automatica(False)
    assert not preferencias.leer().buscar_al_iniciar


@pytest.mark.parametrize("registro", [None, [], {}, {"fecha_utc": "2026-11-29T18:30:00", "estado": "sin_actualizacion"}, {"fecha_utc": FECHA.isoformat(), "estado": "inventado"}, {"fecha_utc": FECHA.isoformat(), "estado": "sin_actualizacion", "version_publicada": "1.3.1-beta"}])
def prueba_registro_invalido_preserva_otras_preferencias(tmp_path, registro):
    preferencias = PreferenciasActualizaciones(tmp_path)
    escribir(preferencias, {"buscar_al_iniciar": False, "version_omitida": "1.3.1", "ultima_busqueda": registro})
    leidas = preferencias.leer()
    assert not leidas.buscar_al_iniciar
    assert str(leidas.version_omitida) == "1.3.1"
    assert leidas.ultima_busqueda is None


def prueba_campo_corrupto_no_invalida_otro(tmp_path):
    preferencias = PreferenciasActualizaciones(tmp_path)
    escribir(preferencias, {"buscar_al_iniciar": False, "version_omitida": "incorrecta"})
    assert preferencias.leer() == EstadoPreferenciasActualizaciones(False)
    escribir(preferencias, {"buscar_al_iniciar": "false", "version_omitida": "v1.3.1"})
    assert preferencias.leer() == EstadoPreferenciasActualizaciones(True, VersionEstable.desde_texto("1.3.1"))


def prueba_fallo_reemplazo_conserva_archivo_y_limpia_temporal(tmp_path, monkeypatch):
    preferencias = PreferenciasActualizaciones(tmp_path)
    preferencias.establecer_busqueda_automatica(False)
    original = preferencias.ruta_archivo.read_bytes()
    def fallar(*args):
        raise PermissionError("Prueba de bloqueo")
    monkeypatch.setattr("Motor.actualizaciones.preferencias_actualizaciones.os.replace", fallar)
    with pytest.raises(PermissionError):
        preferencias.omitir_version("1.3.1")
    assert preferencias.ruta_archivo.read_bytes() == original
    assert list(preferencias.ruta_directorio.iterdir()) == [preferencias.ruta_archivo]


def prueba_error_lectura_controlado_y_no_sobrescribe(tmp_path):
    preferencias = PreferenciasActualizaciones(tmp_path)
    preferencias.ruta_archivo.mkdir(parents=True)
    assert preferencias.leer() == EstadoPreferenciasActualizaciones()
    with pytest.raises(OSError):
        preferencias.establecer_busqueda_automatica(False)
    assert preferencias.ruta_archivo.is_dir()
