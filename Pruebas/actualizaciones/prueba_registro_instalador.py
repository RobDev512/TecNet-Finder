# Pruebas del registro y recuperación sin conexiones ni ejecución real.
from dataclasses import replace
import json
from threading import Event, get_ident
from types import SimpleNamespace

import pytest

from Interfaz.actualizaciones.trabajadores_actualizaciones import (
    ErrorOperacion, FinDescarga, FinRecuperacion, crear_trabajador_descarga, crear_trabajador_recuperacion,
)
from Motor.actualizaciones.ejecutor_instalador import ErrorInstalacion
from Motor.actualizaciones.modelos import EstadoBusqueda, VersionEstable
from Motor.actualizaciones.registro_instalador import RegistroInstalador, InstaladorPendiente
from Pruebas.actualizaciones.prueba_descargador_instalador import _resultado, _descargador, DATOS
from Pruebas.actualizaciones.prueba_trabajadores_actualizaciones import _ejecutar


@pytest.fixture
def pendiente(tmp_path):
    registro = RegistroInstalador(tmp_path)
    resultado = _resultado()
    ruta = _descargador(tmp_path).descargar(resultado)
    registro.guardar(resultado, ruta)
    return registro, resultado, ruta


def prueba_registro_persiste_referencia_minima(pendiente):
    registro, resultado, ruta = pendiente
    nuevo = RegistroInstalador(registro.directorio)
    dato = nuevo.leer()
    assert dato.version == resultado.release.version
    assert nuevo.ruta(dato) == ruta
    assert json.loads(nuevo.ruta_archivo.read_text()) == {'version': str(dato.version), 'carpeta': ruta.parent.name}


@pytest.mark.parametrize('contenido', ['{', '[]', '{}', '{"version":"1.3.1","carpeta":"../descarga-abc"}',
    '{"version":"1.3.1","carpeta":"descarga-../otro"}', '{"version":"1.3.1","carpeta":"C:\\\\tmp"}',
    '{"version":"beta","carpeta":"descarga-abc"}', '{"version":1,"carpeta":"descarga-abc"}', ' ' * 4097])
def prueba_registro_invalido(tmp_path, contenido):
    registro = RegistroInstalador(tmp_path)
    registro.ruta_archivo.write_text(contenido)
    assert registro.leer() is None


def prueba_olvidar_no_elimina_archivo(pendiente):
    registro, _, ruta = pendiente
    registro.olvidar()
    registro.olvidar()
    assert registro.leer() is None and ruta.read_bytes() == DATOS


def prueba_no_registra_ruta_externa(pendiente, tmp_path):
    registro, resultado, ruta = pendiente
    carpeta = tmp_path / 'otro' / ruta.parent.name
    carpeta.mkdir(parents=True)
    externa = carpeta / ruta.name
    externa.write_bytes(DATOS)
    with pytest.raises(ErrorInstalacion):
        registro.guardar(resultado, externa)
    assert registro.ruta(registro.leer()) == ruta


def prueba_ruta_manipulada_rechazada(tmp_path):
    with pytest.raises(ValueError):
        RegistroInstalador(tmp_path).ruta(InstaladorPendiente(VersionEstable(1,3,1), '../otro'))


def prueba_descarga_registra_y_recupera_en_otro_hilo(tmp_path):
    registro = RegistroInstalador(tmp_path)
    resultado = _resultado()
    fin = _ejecutar(crear_trabajador_descarga(_descargador(tmp_path), resultado, registro))
    assert isinstance(fin, FinDescarga) and fin.advertencia is None
    hilos = []
    def buscar():
        hilos.append(get_ident())
        return resultado
    nuevo = RegistroInstalador(tmp_path)
    recuperado = _ejecutar(crear_trabajador_recuperacion(SimpleNamespace(buscar=buscar), nuevo))
    assert recuperado == FinRecuperacion(resultado, fin.ruta)
    assert hilos and hilos[0] != get_ident()


def prueba_fallo_registro_no_invalida_descarga(tmp_path, monkeypatch):
    registro = RegistroInstalador(tmp_path)
    def fallar(*_):
        raise PermissionError('simulado')
    monkeypatch.setattr(registro, 'guardar', fallar)
    fin = _ejecutar(crear_trabajador_descarga(_descargador(tmp_path), _resultado(), registro))
    assert fin.ruta.read_bytes() == DATOS
    assert fin.advertencia == ErrorOperacion('registro', 'error_archivo')


@pytest.mark.parametrize('estado,codigo', [(EstadoBusqueda.ERROR_CONEXION, 'error_conexion'),
    (EstadoBusqueda.ERROR_SERVICIO, 'error_servicio'), (EstadoBusqueda.RESPUESTA_INVALIDA, 'respuesta_invalida'),
    (EstadoBusqueda.SIN_ACTUALIZACION, 'version_no_vigente'), (EstadoBusqueda.SIN_RELEASE_ESTABLE, 'version_no_vigente')])
def prueba_recuperacion_requiere_publicacion_actual(pendiente, estado, codigo):
    registro, resultado, _ = pendiente
    respuesta = replace(resultado, estado=estado, release=None)
    fin = _ejecutar(crear_trabajador_recuperacion(SimpleNamespace(buscar=lambda: respuesta), registro))
    assert fin == ErrorOperacion('recuperacion', codigo)
    assert registro.leer() is not None


def prueba_version_diferente(pendiente):
    registro, resultado, _ = pendiente
    respuesta = replace(resultado, release=replace(resultado.release, version=VersionEstable(99,0,0)))
    assert _ejecutar(crear_trabajador_recuperacion(SimpleNamespace(buscar=lambda: respuesta), registro)) == ErrorOperacion('recuperacion', 'version_no_vigente')


@pytest.mark.parametrize('modificacion,codigo', [('hash','hash_incorrecto'), ('tamano','tamano_incorrecto'), ('ausente','error_archivo')])
def prueba_recuperacion_revalida_archivo(pendiente, modificacion, codigo):
    registro, resultado, ruta = pendiente
    if modificacion == 'hash':
        ruta.write_bytes(bytes([DATOS[0] ^ 1]) + DATOS[1:])
    elif modificacion == 'tamano':
        ruta.write_bytes(DATOS + b'!')
    else:
        ruta.unlink()
    assert _ejecutar(crear_trabajador_recuperacion(SimpleNamespace(buscar=lambda: resultado), registro)) == ErrorOperacion('recuperacion', codigo)


def prueba_recuperacion_sin_hash(pendiente):
    registro, resultado, _ = pendiente
    respuesta = replace(resultado, release=replace(resultado.release, instalador=replace(resultado.release.instalador, sha256=None)))
    assert _ejecutar(crear_trabajador_recuperacion(SimpleNamespace(buscar=lambda: respuesta), registro)) == ErrorOperacion('recuperacion', 'metadatos_invalidos')


def prueba_sin_pendiente_no_consulta(tmp_path):
    registro = RegistroInstalador(tmp_path)
    llamadas = []
    assert _ejecutar(crear_trabajador_recuperacion(SimpleNamespace(buscar=lambda: llamadas.append(True)), registro)) == ErrorOperacion('recuperacion', 'sin_pendiente')
    assert not llamadas


def prueba_cierre_durante_recuperacion(pendiente):
    registro, resultado, _ = pendiente
    entrada, salida = Event(), Event()
    def buscar():
        entrada.set()
        assert salida.wait(5)
        return resultado
    trabajador = crear_trabajador_recuperacion(SimpleNamespace(buscar=buscar), registro)
    trabajador.iniciar()
    try:
        assert entrada.wait(5)
        trabajador.cancelar()
    finally:
        salida.set()
        assert trabajador.esperar(5)
    assert trabajador.resultado() == ErrorOperacion('recuperacion', 'cancelada')
