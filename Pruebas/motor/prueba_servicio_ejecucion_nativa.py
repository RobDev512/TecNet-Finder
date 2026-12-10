"""Pruebas del supervisor y del proceso auxiliar, sin iniciar la interfaz."""

import json
import subprocess
import sys
from pathlib import Path
from unittest.mock import Mock

import pytest

from Motor.compilacion.codigo_objeto import ResultadoCodigoObjeto
from Motor.compilacion.ejecucion_nativa import (
    ErrorEjecucionNativa, ServicioEjecucionNativa,
)
from Motor.compilacion.ejecutor_nativo import main, MAX_REGISTROS_NATIVOS


@pytest.fixture
def objeto():
    return ResultadoCodigoObjeto("asm", b"objeto", "", b"codigo")


@pytest.fixture
def servicio():
    enlazador = Mock()
    def enlazar(datos, carpeta):
        dll = carpeta / "programa.dll"
        dll.write_bytes(b"MZ")
        return dll
    enlazador.enlazar.side_effect = enlazar
    return ServicioEjecucionNativa(enlazador)


def respuesta(**cambios):
    datos = {"version": 1, "estado": "resultado", "retorno": 1,
             "capacidad": 1, "registros": [[0, 63, 26, 50]]}
    datos.update(cambios)
    return datos


def simular(monkeypatch, datos, retorno=0):
    carpetas = []
    def ejecutar(comando, **opciones):
        salida = Path(comando[-1])
        carpetas.append(salida.parent)
        if datos is not None:
            salida.write_text(json.dumps(datos), encoding="utf-8")
        assert opciones["timeout"] == 30
        return subprocess.CompletedProcess(comando, retorno, b"", b"")
    monkeypatch.setattr(subprocess, "run", ejecutar)
    return carpetas


def prueba_servicio_correcto(monkeypatch, servicio, objeto):
    carpetas = simular(monkeypatch, respuesta())
    resultado = servicio.ejecutar(objeto, 1)
    assert resultado.exitoso
    assert resultado.registros[0].como_tupla() == (0, 63, 26, 50)
    servicio.enlazador.enlazar.assert_called_once()
    assert servicio.enlazador.enlazar.call_args.args[0] == objeto.objeto
    assert carpetas and not carpetas[0].exists()


@pytest.mark.parametrize("datos", [
    None, [], respuesta(version=True), respuesta(version=2),
    respuesta(capacidad=2), respuesta(retorno=2),
    respuesta(retorno=True), respuesta(registros=[]),
    respuesta(registros=[[0, 62, 26, 50]]),
    respuesta(registros=[[0, 63, 26]]), respuesta(retorno=-3, registros=[]),
])
def prueba_respuesta_invalida(monkeypatch, servicio, objeto, datos):
    carpetas = simular(monkeypatch, datos)
    with pytest.raises(ErrorEjecucionNativa) as error:
        servicio.ejecutar(objeto, 1)
    assert error.value.codigo == "RESPUESTA_INVALIDA"
    assert not carpetas[0].exists()


@pytest.mark.parametrize("retorno", [-1, -2])
def prueba_retorno_nativo(monkeypatch, servicio, objeto, retorno):
    simular(monkeypatch, respuesta(retorno=retorno, registros=[]))
    resultado = servicio.ejecutar(objeto, 1)
    assert resultado.retorno == retorno
    assert not resultado.exitoso
    assert not resultado.registros


def prueba_error_controlado(monkeypatch, servicio, objeto):
    simular(monkeypatch, {"version": 1, "estado": "error", "detalle": "fallo"}, 1)
    with pytest.raises(ErrorEjecucionNativa) as error:
        servicio.ejecutar(objeto, 1)
    assert error.value.codigo == "ERROR_EJECUTOR"


def prueba_fallo_subproceso(monkeypatch, servicio, objeto):
    carpetas = simular(monkeypatch, respuesta(), 0xC0000005)
    with pytest.raises(ErrorEjecucionNativa) as error:
        servicio.ejecutar(objeto, 1)
    assert error.value.codigo == "FALLO_SUBPROCESO"
    assert "C0000005" in error.value.detalle
    assert not carpetas[0].exists()


def prueba_timeout(monkeypatch, servicio, objeto):
    carpetas = []
    def ejecutar(comando, **opciones):
        carpetas.append(Path(comando[-1]).parent)
        raise subprocess.TimeoutExpired(comando, 30)
    monkeypatch.setattr(subprocess, "run", ejecutar)
    with pytest.raises(ErrorEjecucionNativa) as error:
        servicio.ejecutar(objeto, 1)
    assert error.value.codigo == "TIEMPO_AGOTADO"
    assert not carpetas[0].exists()


@pytest.mark.parametrize("capacidad", [True, -1, MAX_REGISTROS_NATIVOS + 1])
def prueba_capacidad_invalida(servicio, objeto, capacidad):
    with pytest.raises(ErrorEjecucionNativa) as error:
        servicio.ejecutar(objeto, capacidad)
    assert error.value.codigo == "CAPACIDAD_INVALIDA"
    servicio.enlazador.enlazar.assert_not_called()


def prueba_comando_congelado(monkeypatch, servicio, tmp_path):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    comando, cwd = servicio._construir_comando(
        tmp_path / "programa.dll", 1, tmp_path / "resultado.json")
    assert comando[1] == "--ejecucion-nativa"
    assert cwd == tmp_path


def prueba_auxiliar_error(tmp_path):
    salida = tmp_path / "resultado.json"
    assert main([str(tmp_path / "ausente.dll"), "1", str(salida)]) == 1
    datos = json.loads(salida.read_text(encoding="utf-8"))
    assert datos["estado"] == "error"


def prueba_entrada_principal_sin_interfaz(tmp_path):
    raiz = Path(__file__).resolve().parents[2]
    salida = tmp_path / "resultado.json"
    proceso = subprocess.run(
        [sys.executable, str(raiz / "principal.py"), "--ejecucion-nativa",
         str(tmp_path / "ausente.dll"), "1", str(salida)],
        cwd=raiz, capture_output=True, timeout=15)
    assert proceso.returncode == 1
    assert json.loads(salida.read_text(encoding="utf-8"))["estado"] == "error"
