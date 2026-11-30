# Pruebas sin ejecutables reales; la creación del proceso siempre se simula.
from dataclasses import replace
import os
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from Motor.actualizaciones import ejecutor_instalador as modulo
from Motor.actualizaciones.ejecutor_instalador import EjecutorInstalador, ErrorInstalacion, EstadoInstalacion
from Pruebas.actualizaciones.prueba_descargador_instalador import DATOS, _resultado, _descargador


@pytest.fixture
def descargado(tmp_path, monkeypatch):
    resultado = _resultado()
    ruta = _descargador(tmp_path).descargar(resultado)
    llamadas = []
    proceso = SimpleNamespace(pid=123)
    monkeypatch.setattr(modulo, '_lanzar', lambda archivo: llamadas.append(archivo) or proceso)
    return EjecutorInstalador(tmp_path), resultado, ruta, llamadas, proceso


def _fallo(estado, funcion, llamadas):
    with pytest.raises(ErrorInstalacion) as error:
        funcion()
    assert error.value.estado is estado
    assert not llamadas


def prueba_verificar_no_ejecuta(descargado):
    ejecutor, resultado, ruta, llamadas, _ = descargado
    assert ejecutor.verificar(resultado, ruta) == ruta
    assert not llamadas
    assert ruta.read_bytes() == DATOS


@pytest.mark.parametrize('autorizado', [False, None, 1, 'sí'])
def prueba_requiere_autorizacion_explicita(descargado, autorizado):
    ejecutor, resultado, ruta, llamadas, _ = descargado
    _fallo(EstadoInstalacion.NO_AUTORIZADA, lambda: ejecutor.ejecutar(resultado, ruta, autorizado=autorizado), llamadas)


def prueba_ejecuta_solo_tras_verificar(descargado):
    ejecutor, resultado, ruta, llamadas, proceso = descargado
    assert ejecutor.ejecutar(resultado, ruta, autorizado=True) is proceso
    assert llamadas == [ruta]


@pytest.mark.parametrize('contenido,estado', [(DATOS[:-1], EstadoInstalacion.TAMANO_INCORRECTO), (DATOS+b'x', EstadoInstalacion.TAMANO_INCORRECTO), (b'x'+DATOS[1:], EstadoInstalacion.HASH_INCORRECTO)])
def prueba_revalida_antes_de_ejecutar(descargado, contenido, estado):
    ejecutor, resultado, ruta, llamadas, _ = descargado
    ejecutor.verificar(resultado, ruta)
    ruta.write_bytes(contenido)
    _fallo(estado, lambda: ejecutor.ejecutar(resultado, ruta, autorizado=True), llamadas)


@pytest.mark.parametrize('cambio', [{'sha256': None}, {'url': 'https://evil.test/archivo.exe'}, {'tamano': True}, {'nombre': 'otro.exe'}])
def prueba_metadatos_invalidos(descargado, cambio):
    ejecutor, resultado, ruta, llamadas, _ = descargado
    resultado = replace(resultado, release=replace(resultado.release, instalador=replace(resultado.release.instalador, **cambio)))
    _fallo(EstadoInstalacion.METADATOS_INVALIDOS, lambda: ejecutor.ejecutar(resultado, ruta, autorizado=True), llamadas)


@pytest.mark.parametrize('destino', ['nombre', 'carpeta', 'externa'])
def prueba_rechaza_ruta_ajena(descargado, tmp_path, destino):
    ejecutor, resultado, ruta, llamadas, _ = descargado
    if destino == 'nombre':
        destino = ruta.with_name('otro.exe')
    elif destino == 'carpeta':
        destino = tmp_path / 'no-descarga' / ruta.name
    else:
        destino = tmp_path.parent / ('fuera-' + tmp_path.name) / ruta.parent.name / ruta.name
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_bytes(DATOS)
    _fallo(EstadoInstalacion.RUTA_INVALIDA, lambda: ejecutor.ejecutar(resultado, destino, autorizado=True), llamadas)


def prueba_archivo_ausente(descargado):
    ejecutor, resultado, ruta, llamadas, _ = descargado
    ruta.unlink()
    _fallo(EstadoInstalacion.ERROR_ARCHIVO, lambda: ejecutor.ejecutar(resultado, ruta, autorizado=True), llamadas)


def prueba_archivo_no_regular(descargado):
    ejecutor, resultado, ruta, llamadas, _ = descargado
    ruta.unlink()
    ruta.mkdir()
    _fallo(EstadoInstalacion.RUTA_INVALIDA, lambda: ejecutor.ejecutar(resultado, ruta, autorizado=True), llamadas)


def prueba_error_lanzamiento_conserva_archivo(descargado, monkeypatch):
    ejecutor, resultado, ruta, llamadas, _ = descargado
    def fallo(ruta):
        raise OSError('Simulación')
    monkeypatch.setattr(modulo, '_lanzar', fallo)
    _fallo(EstadoInstalacion.ERROR_EJECUCION, lambda: ejecutor.ejecutar(resultado, ruta, autorizado=True), llamadas)
    assert ruta.read_bytes() == DATOS


def prueba_lanzamiento_sin_shell_ni_argumentos_silenciosos(monkeypatch, tmp_path):
    # Solo simula Popen, incluso en Windows.
    llamadas = []
    monkeypatch.setattr(modulo, 'sys', SimpleNamespace(platform='win32'))
    monkeypatch.setattr(modulo, 'subprocess', SimpleNamespace(Popen=lambda *a, **k: llamadas.append((a, k))))
    ruta = tmp_path / 'TecNet Finder.exe'
    modulo._lanzar(ruta)
    assert llamadas == [(([str(ruta)],), {'cwd': str(ruta.parent), 'shell': False, 'close_fds': True})]


def prueba_rechaza_plataforma_no_compatible(monkeypatch, tmp_path):
    monkeypatch.setattr(modulo, 'sys', SimpleNamespace(platform='linux'))
    with pytest.raises(ErrorInstalacion) as error:
        modulo._lanzar(tmp_path / 'setup.exe')
    assert error.value.estado is EstadoInstalacion.PLATAFORMA_NO_COMPATIBLE


def prueba_rechaza_punto_reanalisis_simulado():
    # No requiere privilegios para crear enlaces en Windows.
    import stat
    assert modulo._es_reparse(SimpleNamespace(st_mode=stat.S_IFREG, st_file_attributes=0x400))
    assert modulo._es_reparse(SimpleNamespace(st_mode=stat.S_IFLNK))
    assert not modulo._es_reparse(SimpleNamespace(st_mode=stat.S_IFREG))


def prueba_apertura_protege_archivo_en_windows(descargado):
    ejecutor, resultado, ruta, llamadas, _ = descargado
    with modulo._abrir_para_verificar(ruta) as archivo:
        assert archivo.read(2) == b'MZ'
        if sys.platform == 'win32':
            with pytest.raises(OSError):
                with ruta.open('ab'):
                    pass
            with pytest.raises(OSError):
                ruta.unlink()
    assert ruta.read_bytes() == DATOS
